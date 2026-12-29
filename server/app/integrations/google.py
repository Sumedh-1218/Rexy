"""One desktop OAuth grant per capability. Authorization codes and provider bodies stay out of logs."""
import base64
import hashlib
import http.client
import json
import os
import secrets
import threading
import time
from urllib.parse import urlencode

from fastapi import HTTPException
from ..security.vault import Vault

SCOPES = {k:"https://www.googleapis.com/auth/"+v for k,v in
          dict(read="gmail.readonly", send="gmail.send", calendar_read="calendar.readonly",
               calendar_write="calendar.events").items()}
REDIRECT = "http://127.0.0.1:8765/oauth/callback"


def http(host, path, method="GET", *, token=None, form=None, data=None, etag=None):
    headers = {"Accept":"application/json"}
    if token:
        headers["Authorization"] = "Bearer "+token
    if etag:
        headers["If-Match"] = etag
    body = None
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form).encode()
    elif data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    conn = http.client.HTTPSConnection(host, timeout=6)
    try:
        conn.request(method, path, body, headers)
        res = conn.getresponse()
        if res.status == 412:
            raise HTTPException(409,"Event changed. Refresh Daily Ops before requesting another change.")
        if res.status not in (200,201,204):
            raise ValueError
        raw = res.read(2097153)
        if len(raw)>2097152:
            raise ValueError
        return json.loads(raw) if raw else {}
    except (OSError, http.client.HTTPException, ValueError):
        raise HTTPException(502,"Google did not confirm the request. Check the account before retrying.") from None
    finally:
        conn.close()


class Google:
    def __init__(self, blocked, vault=None):
        self.client = os.getenv("GOOGLE_CLIENT_ID","").strip()
        self.secret = os.getenv("GOOGLE_CLIENT_SECRET","").strip()
        self.configured = bool(self.client and self.secret)
        self.redirect = os.getenv("GOOGLE_REDIRECT_URI") or REDIRECT
        self.blocked = blocked
        self.lock = threading.RLock()
        self.vault = vault or Vault()
        self.states = {}
        self.grants = {}
        self.locked = False
        if self.configured:
            try:
                saved = self.vault.read()
                self.grants = {k:v for k,v in saved.items() if k in SCOPES and v["client"] == self.client}
            except (OSError,ValueError,KeyError,AttributeError,TypeError):
                self.locked = True

    def guard(self):
        if self.blocked():
            raise HTTPException(403,"Google is paused in local-only or offline mode.")
        if self.locked:
            raise HTTPException(503,"Vault unavailable. Use the original account and key or clear the vault.")

    def mode(self, scope):
        return "connected" if scope in self.grants else "mock"

    def binding(self, scope):
        return self.grants.get(scope,{}).get("binding","mock")

    def start(self, scope):
        if scope not in SCOPES:
            raise HTTPException(422,"Choose a single Gmail or Calendar permission.")
        if not self.configured:
            return None
        self.guard()
        if isinstance(self.vault,Vault):
            try:
                self.vault.prepare()
            except OSError:
                raise HTTPException(503,"Unlock the system credential store or configure the vault key.") from None
        if self.redirect not in (REDIRECT, REDIRECT.replace("127.0.0.1","localhost")):
            raise HTTPException(400,"Use the Rexy loopback redirect URI.")
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        with self.lock:
            self.states = {k:v for k,v in self.states.items() if v[0]>time.monotonic()}
            if len(self.states)>=12:
                raise HTTPException(429,"Finish the previous connection first.")
            self.states[state] = (time.monotonic()+300,scope,verifier)
        # openid provides only an opaque subject to avoid mixing two Google accounts.
        return "https://accounts.google.com/o/oauth2/v2/auth?"+urlencode(dict(
            client_id=self.client,redirect_uri=self.redirect,scope="openid "+SCOPES[scope],
            response_type="code",access_type="offline",prompt="consent select_account",
            state=state,code_challenge=challenge,code_challenge_method="S256"))

    def exchange(self, **fields):
        return http("oauth2.googleapis.com","/token","POST",
                    form=dict(client_id=self.client,client_secret=self.secret,**fields))

    def commit(self, grants):
        try:
            self.vault.write(grants)
        except (OSError,ValueError):
            raise HTTPException(503,"Could not save the encrypted vault.") from None
        self.grants = grants
        self.locked = False

    def callback(self, state, code):
        with self.lock:
            self.guard()
            expiry,scope,verifier = self.states.pop(state,(0,None,None))
            if expiry<=time.monotonic() or not code or len(code)>4096:
                raise HTTPException(400,"Consent declined or expired.")
            data = self.exchange(grant_type="authorization_code",code=code,
                                 redirect_uri=self.redirect,code_verifier=verifier)
            if SCOPES[scope] not in data.get("scope","").split() or not data.get("refresh_token"):
                raise HTTPException(403,"Scope or offline access missing.")
            sub = http("openidconnect.googleapis.com","/v1/userinfo",token=data["access_token"]).get("sub")
            if not sub or any(g["sub"]!=sub for g in self.grants.values()):
                raise HTTPException(403,"Use the same Google account for every permission.")
            grant = dict(client=self.client,sub=sub,access=data["access_token"],refresh=data["refresh_token"],
                         until=time.time()+int(data["expires_in"]),binding=secrets.token_urlsafe(16))
            self.commit({**self.grants,scope:grant})
            return scope

    def revoke(self):
        # Google revokes the project grant, so clear every capability together.
        with self.lock:
            self.states.clear()
            old = list(self.grants.values())
            remote = "not_connected" if not old and not self.locked else "unconfirmed"
            self.commit({})
            if not self.blocked():
                for g in old:
                    try:
                        http("oauth2.googleapis.com","/revoke","POST",form={"token":g["refresh"]})
                        remote = "revoked"
                        break
                    except HTTPException:
                        continue
            return dict(cleared=True,remote=remote)

    def call(self,scope,host,path,method="GET",*,binding=None,**kwargs):
        with self.lock:
            self.guard()
            g=self.grants.get(scope)
            if not g or (binding is not None and binding!=g["binding"]):
                raise HTTPException(409,"Google access changed. Start again.")
            if time.time()+60>=g["until"]:
                token=self.exchange(grant_type="refresh_token",refresh_token=g["refresh"])
                g=dict(g,access=token["access_token"],until=time.time()+int(token["expires_in"]),
                       refresh=token.get("refresh_token",g["refresh"]))
                self.commit({**self.grants,scope:g})
            return http(host,path,method,token=g["access"],**kwargs)
