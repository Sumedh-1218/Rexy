"""Run the action graph with a private in-memory owner. Never use real credentials or screenshots."""
import argparse
import asyncio
import base64
import json
import os
from pathlib import Path
import struct
import sys
import time
import zlib
from verify_core import get, change, require, socket, ask, transport, FINANCE

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))
for k in ("GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","OPENROUTER_API_KEY","GEMINI_API_KEY","GROQ_API_KEY"):
    os.environ[k]=""
os.environ["LOCAL_ONLY"]="true"
from app.orchestrator.core import Core
from app.memory.store import Store
from app.agents import vision
from app.integrations.google import SCOPES
from app.integrations import google
from app.security.vault import protect
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
from fastapi import HTTPException

MAIL="Check my email and draft replies to anything urgent"
SCREEN="Look at my screen and tell me what's wrong with this spreadsheet"
DENTIST="Schedule dentist next Tuesday 4pm"


def png():
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",100,54,8,2,0,0,0))+
            chunk(b"IDAT",zlib.compress((b"\0"+b"\xff"*300)*54))+chunk(b"IEND",b""))


def consent_checks():
    class TestVault:
        def read(self):
            return {}
        def write(self,data):
            self.data=data
    vault=TestVault()
    client=google.Google(lambda:False,vault)
    client.client,client.secret,client.configured="fixture","fixture",True
    client.redirect=google.REDIRECT
    for name,scope in SCOPES.items():
        params=parse_qs(urlsplit(client.start(name)).query)
        require(params["scope"][0].split()==["openid",scope] and params["code_challenge_method"]==["S256"],"OAuth separation")
        state=params["state"][0]
        token=dict(scope=scope,refresh_token="test-only",access_token="fixture",expires_in=3600)
        with patch.object(google,"http",side_effect=[token,{"sub":"same-user"}]):
            require(client.callback(state,"fake-code")==name and name in vault.data,"Callback")
            try:
                client.callback(state,"fake-code")
            except HTTPException:
                pass
            else:
                raise RuntimeError("OAuth state replay")
    with patch.object(google,"http",return_value={}):
        require(client.revoke()["remote"]=="revoked" and not vault.data,"Revocation")
    print("PASS  Simulated OAuth scopes, one-use state and revocation")
    if os.name=="nt":
        raw=os.urandom(48)
        cipher=protect(raw)
        require(raw not in cipher and protect(cipher,True)==raw,"Windows vault round trip")
        print("PASS  Windows DPAPI round trip")


async def offline():
    consent_checks()
    store=Store("postgresql://127.0.0.1/rexy","redis://127.0.0.1/0",dict(postgres="unavailable",redis="unavailable"))
    core=Core(store)
    gate=core.gate
    require(all(core.hub.google.start(k) is None for k in SCOPES),"Google mock selection")
    async def query(q,manual=None):
        frames=[]
        async def emit(**m):
            frames.append(m)
        await core.turn(q,None,manual,emit,True)
        requests=[m for m in frames if m["type"]=="approval_request"]
        last=frames[-1]
        require(last["type"]=="message" and last["final"],"Final reply")
        require([m["approval_id"] for m in requests]==last["approval_ids"],"Approval references")
        return last,requests

    async def blocked(uid,**kwargs):
        try:
            await gate.decide(uid,kwargs)
        except HTTPException:
            return
        raise RuntimeError("Unsafe decision accepted")

    mail,actions=await query(MAIL)
    require(len(actions)==2 and mail["agent"]=="comms" and actions[0]["timeout_sec"]==60,"Urgent drafts")
    require(len({m["approval"] for m in mail["cards"] if m["type"]=="email"})==2,"Draft IDs")
    uid=actions[0]["approval_id"]
    await blocked(uid,decision="approve",edited={"to":["test@example.test"]})
    await blocked(uid,decision="edit",edited={"subject":"Hello\nBcc: hidden@example.test"})
    edit=await gate.decide(uid,dict(decision="edit",edited={"body":"Test approval only."}))
    await blocked(uid,decision="approve",revision=1)
    require(not core.hub.mock.sent and edit["request"]["revision"]==2,"Edit must not execute")
    options=dict(decision="approve",revision=2,payload_hash=edit["payload_hash"])
    both=await asyncio.gather(gate.decide(uid,options),gate.decide(uid,options),return_exceptions=True)
    require(sum(isinstance(x,HTTPException) for x in both)==1 and len(core.hub.mock.sent)==1,"Double approval")
    await gate.decide(actions[1]["approval_id"],dict(decision="reject"))
    require(store.audit[0]["approval_status"]=="rejected" and all(len(e["payload_hash"])==64 for e in store.audit),"Audit hash")
    require("Test approval" not in json.dumps(store.audit),"Private audit content")
    print("PASS  Two urgent drafts, edit, stale review, approve once, reject and audit")

    async def calendar(q,kind):
        reply,items=await query(q)
        require(reply["agent"]=="personal" and items[0]["action"]["kind"]=="calendar_"+kind,"Calendar route")
        return items[0]
    created=await calendar(DENTIST,"create")
    require(created["preview"]["start_iso"][11:16]=="16:00","Quick-add time")
    await gate.decide(created["approval_id"],dict(decision="approve"))
    conflict=await calendar(DENTIST,"create")
    await blocked(conflict["approval_id"],decision="approve")
    await gate.decide(conflict["approval_id"],dict(decision="cancel"))
    for action,q in (("update","Move dentist next Tuesday 5pm"),("delete","Cancel dentist")):
        item=await calendar(q,action)
        entry=await gate.decide(item["approval_id"],dict(decision="approve"))
        require(entry["simulated"],"Calendar simulation")
    require(not any(e["title"]=="dentist" for e in core.hub.mock.events),"Delete")
    print("PASS  Calendar create, conflict, reschedule and delete")

    _,items=await query("Write a note: Sunday meeting")
    require(items and items[0]["action"]["kind"]=="journal_write","Notes must be gated")
    gate.queue[items[0]["approval_id"]]["deadline"]=time.monotonic()-1
    await gate.expire()
    await blocked(items[0]["approval_id"],decision="approve")
    await query(MAIL)
    await gate.expire(True)
    require(not gate.pending() and len(core.hub.mock.sent)==1 and store.audit[0]["approval_status"]=="cancelled","Stop")
    print("PASS  Expiry, gated note and cancel all")
    require((await query(SCREEN))[0]["agent"]=="vision","Screen route")
    require((await query("What's wrong with this spreadsheet?"))[0]["agent"]=="vision","Spreadsheet route")
    data=await vision.vision_describe(png(),core.router,sample=True)
    require(data["source"]=="mock" and data["regions"] and "D4" in data["text"],"Mock highlight")
    vision.binary=lambda:None
    grid=dict(x=.1,y=.1,w=.8,h=.8,rows=5,cols=4)
    result=await vision.vision_describe(png(),core.router,grid=grid)
    require(result["table"] and result["regions"] and "D4" not in result["text"],"Grid fallback")
    require("data:image" not in json.dumps(store.messages),"Image retained")
    print("PASS  Vision route, PNG, sample highlight and layout fallback")
    _,requests=await query("My dining cap is 5000 per month")
    require(requests[0]["action"]["kind"]=="profile_write","Memory approval")
    await gate.decide(requests[0]["approval_id"],dict(decision="approve"))
    require("5000" in (await query("What is my dining cap?"))[0]["text"],"Recall")
    # This fixture deliberately has no database. Supply a transaction only to the positive card check.
    with patch.object(store,"samples",return_value=([dict(date="2026-01-01",amount=100,category="Work")],"Test rows")):
        require((await query(FINANCE))[0]["cards"][0]["type"]=="cashflow","Finance")
    require((await query(FINANCE,"coding"))[0]["agent"]=="coding","Manual lock")
    print("PASS  Finance, manual lock and cross-session memory")


def live():
    require(get("/health")=={"status":"ok"},"Check Docker and wait for both services")
    get("/health/providers")
    get("/api/voice")
    transport()
    permissions=get("/api/permissions")
    get("/api/audit_log?limit=100")
    print("PASS  Health, providers, voice endpoint, WebSocket, permissions and audit")
    with socket() as ws:
        require(ask(ws,FINANCE,local_only=True)["agent"]=="finance","Finance route")
        require(ask(ws,SCREEN,local_only=True)["agent"]=="vision","Screen route")
        if all(x["mode"]=="mock" for x in (permissions["permissions"][k] for k in SCOPES)):
            reply=ask(ws,MAIL,local_only=True)
            ids=reply["approval_ids"]
            try:
                require(len(ids)==2,"Expected two pending mock emails")
                require(all(any(r["id"]==uid for r in get("/api/approvals")) for uid in ids),"Pending queue")
            finally:
                for uid in ids:
                    if any(r["id"]==uid for r in get("/api/approvals")):
                        change(f"approvals/{uid}/decide","POST",{"decision":"cancel"})
            print("PASS  Two mock requests cancelled via REST")
        else:
            print("SKIP  Google connected; no inbox or calendar access")
    print("LIVE CHECKS OK")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    try:
        if parser.parse_args().live:
            live()
        else:
            asyncio.run(offline())
            print("STEP 8 OK")
            print("STEP 9 OK")
    except Exception as exc:
        sys.exit("FAIL  "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__))
