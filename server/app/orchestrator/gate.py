"""Single-owner action ledger. Only this module dispatches approved mutations.
Private previews live in RAM. Durable records hold field names and a payload fingerprint.
"""
import asyncio
from copy import deepcopy
from datetime import datetime
import hashlib
import json
import time
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from ..integrations import calendar, gmail
from ..integrations.mocks import IST
from ..memory.facts import Fact, SECRET, sensitive
from ..instant import CHANGES
from ..memory.store import now
from ..tools.local import sandbox_exec

OWNERS={"ui_change":"meta","send_email":"comms","calendar_create":"personal","calendar_update":"personal",
        "calendar_delete":"personal","todo_create":"personal","reminder_create":"health",
        "sandbox_exec":"coding","profile_write":"meta","journal_write":"meta","daily_log_write":"meta"}
EDIT={"send_email":{"to","subject","body"},"calendar_create":{"title","start_iso","end_iso","location","attendees"},
      "profile_write":{"value"},"todo_create":{"title"},"reminder_create":{"title","when_iso"},
      "journal_write":{"text"},"daily_log_write":{"text"}}
EDIT["calendar_update"]=EDIT["calendar_create"]


def digest(action):
    return hashlib.sha256(json.dumps(action,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def validate(kind,p,live):
    for key,v in p.items():
        if key in ("to","attendees"):
            if not isinstance(v,list) or len(v)>20 or (key=="to" and not v):
                raise HTTPException(422,"Enter 1–20 valid recipients, separated by commas.")
            for address in v:
                if not isinstance(address,str) or not gmail.EMAIL.fullmatch(address) or (live and address.lower().endswith((".test",".invalid",".example"))):
                    raise HTTPException(422,"Check the addresses. Test domains cannot be used with live Google.")
        elif key in ("sensitive","timeout_s"):
            continue
        elif (not isinstance(v,str) or (not v.strip() and key!="location") or
              len(v)>(3000 if key=="body" else 300) or "\0" in v or SECRET.search(v) or
              (key!="body" and any(ord(ch)<32 for ch in v))):
            raise HTTPException(422,"Check the preview for missing fields, length or credentials.")
    if kind in ("calendar_create","calendar_update","reminder_create"):
        try:
            starts=datetime.fromisoformat(p.get("start_iso") or p.get("when_iso",""))
            if not starts.tzinfo or starts<=datetime.now(IST):
                raise ValueError
            if "end_iso" in p:
                ends=datetime.fromisoformat(p["end_iso"])
                if not ends.tzinfo or not 0<(ends-starts).total_seconds()<=43200:
                    raise ValueError
                p.update(start_iso=calendar.stamp(starts),end_iso=calendar.stamp(ends))
        except (ValueError,TypeError,OverflowError):
            raise HTTPException(422,"Choose a future time with a time zone and duration up to 12 hours.") from None


class Gate:
    def __init__(self,hub):
        self.hub=hub
        self.store=hub.store
        self.queue={}
        self.lock=asyncio.Lock()
        self.epoch=0
        self.listeners=set()
        self.recovered=False

    def pending(self):
        return [self.view(a) for a in self.queue.values() if a["state"]=="pending" and a["deadline"]>time.monotonic()]

    def view(self,a):
        remaining=max(0,a["deadline"]-time.monotonic())
        return dict(id=a["id"],approval_id=a["id"],agent=a["agent"],action_json=deepcopy(a["action"]),
                    ts=a["ts"],status="pending",timeout_sec=a["timeout"],remaining_ms=int(remaining*1000),
                    revision=a["rev"],payload_hash=a["hash"])

    def request(self,a):
        item=self.view(a)
        action=item.pop("action_json")
        return dict(type="approval_request",action=action,preview=action["preview"],**item)

    def notify(self,event,skip=None):
        for out in self.listeners.copy():
            if out!=skip and not out.full():
                out.put_nowait(event)

    def audit(self,c,a,status,output=""):
        item=a["action"]
        entry=dict(ts=now(),agent=a["agent"],action=item["kind"],approval_id=a["id"],
                   payload_hash=a["hash"],approval_status=status,provider=item["provider"])
        if c is None:
            self.store.audit.insert(0,dict(entry,id=next(self.store.seq)))
            del self.store.audit[500:]
        else:
            c.execute("""INSERT INTO audit_log(ts,agent,action,approval_id,payload_hash,approval_status,provider)
                         VALUES(%s,%s,%s,%s,%s,%s,%s)""",tuple(entry.values()))
        return dict(entry,executed=status=="approved" and item["provider"]!="mock",
                    simulated=status=="approved" and item["provider"]=="mock",output=output,revision=a["rev"])

    def journal(self,a,status,output="",create=False,c=None):
        if c is None and a["id"]>=0:
            with self.store.session() as conn:
                if conn is None:
                    raise HTTPException(503,"Reconnect PostgreSQL. Approval blocked.")
                return self.journal(a,status,output,create,conn)
        if c is not None:
            item=a["action"]
            meta=Jsonb(dict(kind=item["kind"],provider=item["provider"],agent=a["agent"],
                        payload_hash=a["hash"],revision=a["rev"],fields=sorted(item["preview"]),timeout_sec=a["timeout"]))
            if create:
                a["id"]=c.execute("INSERT INTO approvals(action_json) VALUES(%s) RETURNING id",(meta,)).fetchone()["id"]
            else:
                row=c.execute("""UPDATE approvals SET status=%s,action_json=%s,
                    resolved_at=CASE WHEN %s THEN NULL ELSE now() END
                    WHERE id=%s AND status=%s RETURNING id""",
                    (status,meta,status in ("pending","executing"),a["id"],a["state"])).fetchone()
                if not row:
                    raise HTTPException(409,"Already resolved.")
        return self.audit(c,a,status,output)

    def recover(self):
        if self.recovered:
            return
        with self.store.session() as c:
            if c is None:
                return
            c.execute("""WITH retired AS (
               UPDATE approvals SET status=CASE WHEN status='pending' THEN 'cancelled' ELSE 'unknown' END,
                 resolved_at=now() WHERE status IN ('pending','executing') RETURNING id,status,action_json)
               INSERT INTO audit_log(agent,action,approval_id,payload_hash,approval_status,provider)
                 SELECT action_json->>'agent',action_json->>'kind',id,action_json->>'payload_hash',status,
                        action_json->>'provider' FROM retired""")
        self.recovered=True

    async def propose(self,agent,action,epoch,offline):
        kind=action["kind"]
        if OWNERS.get(kind)!=agent:
            raise HTTPException(403,"No approved tool for this operation.")
        scope="send" if kind=="send_email" else "calendar_write" if kind.startswith("calendar_") else None
        hub=self.hub
        async with self.lock:
            if epoch!=self.epoch:
                raise asyncio.CancelledError()
            if len(self.queue)>=32:
                raise HTTPException(429,"Review earlier requests first.")
            provider="connected" if scope and hub.live(scope,offline) else "mock" if scope else "local"
            if provider=="connected" and action.get("source")!="connected":
                raise HTTPException(409,"A mock preview cannot use live credentials.")
            data=dict(kind=kind,provider=provider,preview=deepcopy(action["preview"]),
                      conflict=bool(action.get("conflict")),requires_approval=True,editable=sorted(EDIT.get(kind,())))
            a=dict(agent=agent,action=data,hash=digest(data),id=0,ts=now(),timeout=hub.timeout,rev=1,
                   scope=scope,thread=action.get("thread"),version=action.get("version"),state="pending",binding=hub.google.binding(scope))
            def create():
                self.recover()
                with self.store.session() as c:
                    if c is None:
                        if provider=="connected":
                            raise HTTPException(503,"Reconnect PostgreSQL for audited changes.")
                        a["id"]=next(self.store.seq)
                    return self.journal(a,"pending",create=True,c=c)
            entry=await asyncio.to_thread(create)
            a["deadline"]=time.monotonic()+a["timeout"]
            self.queue[a["id"]]=a
            self.notify(dict(type="audit",entry=entry))
            return self.request(a)

    def execute(self,a,epoch):
        item=a["action"]
        kind,p,mode=item["kind"],item["preview"],item["provider"]
        hub=self.hub
        def check():
            if self.epoch!=epoch or time.monotonic()>=a["deadline"]:
                raise HTTPException(409,"Cancelled before dispatch.")
            if a["agent"] in hub.router.disabled:
                raise HTTPException(403,"Agent is disabled.")
            if a["scope"]:
                hub.live(a["scope"])
                if hub.google.binding(a["scope"])!=a["binding"]:
                    raise HTTPException(409,"Connection changed. Request another preview.")
        check()
        with self.store.session() as c:
            if (c is None)!=(a["id"]<0):
                raise HTTPException(409,"Storage changed. Request another preview.")
            check()
            if kind=="send_email":
                output=gmail.send(hub.google,p,a["binding"],a["thread"]) if mode=="connected" else hub.mock.send(a["id"],a["hash"])
            elif kind.startswith("calendar_"):
                output=calendar.apply(hub,c,kind,p,mode,a["binding"],a["version"],check)
            elif kind=="sandbox_exec":
                hub.check("files")
                output=sandbox_exec(**p)
                hub.used("files")
            elif kind=="ui_change":
                if p.get("command") not in CHANGES:
                    raise HTTPException(422,"Unknown control.")
                output="Approved · "+CHANGES[p["command"]]
            elif kind=="profile_write":
                current=next((row for row in self.store.profile(c) if row["key"]==p["key"]),None)
                if a.get("version") and digest(str(current["value"]) if current else None)!=a["version"]:
                    raise HTTPException(409,"Profile changed. Request a fresh review.")
                hidden=p.get("sensitive",True) or sensitive(p["value"]) or bool(current and current["sensitive"])
                self.store.put(c,Fact(p["key"],p["value"],hidden))
                output="Private fact saved." if hidden else "Profile updated."
                if c is None:
                    output+=" Temporary session only."
            elif c is None:
                raise HTTPException(503,"Restore PostgreSQL for local changes.")
            elif kind in ("todo_create","reminder_create"):
                due=p.get("when_iso","")
                title=p["title"]+((" · "+due[11:16]+" IST") if due else "")
                c.execute("INSERT INTO tasks(user_id,title,due) VALUES(1,%s,%s)",(title,due[:10] or None))
                output="Saved to Daily Ops."
            elif kind in ("journal_write","daily_log_write"):
                c.execute("INSERT INTO journal_entries(user_id,date,summary) VALUES(1,%s,%s)",(datetime.now(IST).date(),p["text"]))
                output="Saved to the local journal."
            else:
                raise HTTPException(403,"Unsupported action.")
            if a["scope"]:
                hub.used(a["scope"])
            return self.journal(a,"approved",output,c=c)

    async def decide(self,uid,body,skip=None):
        epoch=self.epoch
        async with self.lock:
            a=self.queue.get(uid)
            if not a or a["state"]!="pending":
                raise HTTPException(409,"Review expired or already resolved.")
            decision=body.get("decision")
            if time.monotonic()>=a["deadline"] or self.epoch!=epoch:
                return await self.close(a,"cancelled","Request expired or stopped.",skip)
            if decision in ("reject","cancel"):
                return await self.close(a,"rejected" if decision=="reject" else "cancelled","Request declined." if decision=="reject" else "Request cancelled.",skip)
            if decision not in ("edit","approve"):
                raise HTTPException(422,"Choose approve, edit or cancel.")
            item=a["action"]
            if (body.get("revision",1)!=a["rev"] or
                body.get("expected",item["preview"])!=item["preview"] or
                body.get("payload_hash",a["hash"])!=a["hash"]):
                raise HTTPException(409,"Preview changed. Review the latest version first.")
            p=deepcopy(item["preview"])
            if decision=="edit":
                changes=body.get("edited")
                if not isinstance(changes,dict) or not changes or set(changes)-set(item["editable"]):
                    raise HTTPException(422,"Edit only the fields shown.")
                p.update(changes)
            elif body.get("edited") is not None:
                raise HTTPException(422,"Submit edits for review first.")
            validate(item["kind"],p,item["provider"]=="connected")
            if decision=="edit":
                if time.monotonic()>=a["deadline"]:
                    return await self.close(a,"cancelled","Review timed out.",skip)
                data=dict(item,preview=p,conflict=False)
                new=dict(a,action=data,hash=digest(data),rev=a["rev"]+1)
                entry=await asyncio.to_thread(self.journal,new,"pending")
                self.queue[uid]=new
                self.notify(dict(type="audit",entry=entry),skip)
                self.notify(self.request(new),skip)
                return dict(entry,request=self.request(new))
            if item["conflict"]:
                raise HTTPException(409,"This slot is occupied. Edit the preview first.")
            await asyncio.to_thread(self.journal,a,"executing")
            a["state"]="executing"
            try:
                entry=await asyncio.to_thread(self.execute,a,epoch)
            except Exception as exc:
                uncertain=item["provider"]=="connected" and (not isinstance(exc,HTTPException) or exc.status_code>=500)
                status="unknown" if uncertain else "failed"
                note="Check Google before retrying. Outcome unknown." if uncertain else exc.detail if isinstance(exc,HTTPException) else "Could not complete this action."
                return await self.close(a,status,note,skip)
            return self.finish(a,entry,skip)

    def finish(self,a,entry,skip):
        self.queue.pop(a["id"],None)
        self.notify(dict(type="audit",entry=entry),skip)
        return entry

    async def close(self,a,status,note,skip=None):
        entry=await asyncio.to_thread(self.journal,a,status,note)
        return self.finish(a,entry,skip)

    async def expire(self,stop=False):
        if stop:
            self.epoch+=1
        async with self.lock:
            if not self.recovered and self.store.status["postgres"]=="ok":
                await asyncio.to_thread(self.recover)
            if stop:
                for a in self.queue.values():
                    a["deadline"]=0
            for a in list(self.queue.values()):
                if a["state"]=="pending" and a["deadline"]<=time.monotonic():
                    await self.close(a,"cancelled","Stopped." if stop else "Review timed out.")
