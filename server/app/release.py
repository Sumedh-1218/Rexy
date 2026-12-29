"""Read-only local status and briefing, plus profile proposals for the existing gate."""
import asyncio
from datetime import datetime
from decimal import Decimal
from fastapi import HTTPException
from . import metrics, voice
from .integrations.gmail import gmail_list
from .integrations.mocks import IST
from .memory.facts import SECRET
from .memory.store import rows
from .orchestrator.gate import digest
from .tools.local import weather_get


def diagnostics(app):
    core=app.state.core
    model=core.router.status()
    local=model["ollama"]
    access=core.hub.status()
    info=voice.status()
    clocks=metrics.recent(50)
    return dict(version="1.0.0",services=app.state.stores.copy(),mode=model["active"],
        keys=model["keys"],available=model["available"],local_only=model["local_only"],
        ollama={key:local[key] for key in ("running","state","selected","recommended")},
        google=dict(configured=access["configured"],paused=access["paused"],locked=access["locked"],
                    scopes={k:("paused" if not v["enabled"] else v["mode"]) for k,v in access["permissions"].items()
                            if v["mode"]!="device"}),
        voice=dict(stt=info["stt"],wake=info["wake"],reference=info["reference"],
                   browser=info["browserInput"],providers=info["providers"]),
        stats=clocks["stats"],drops=clocks["audio_drops"])


def owner(store,c):
    record=next((r for r in store.profile(c) if r["key"]=="name"),None)
    value=str(record["value"]) if record else None
    return dict(name=value if record and record["confirmed"] and not record["sensitive"] else "",
                version=digest(value),private=bool(record and record["sensitive"]),durable=c is not None)


def snapshot(core,local=False):
    store=core.store
    off=core.router.disabled
    result=dict(date=datetime.now(IST).date().isoformat(),weather=None,tasks=[],task_source=None,
                cash=None,health=None,mail=None)
    if "personal" not in off:
        from .tools.public import enabled
        result["weather"]=weather_get("Pune",live=enabled(dict(hub=core.hub,local_only=local)))
        with store.session() as c:
            tasks=rows(c,"""SELECT title,due FROM tasks WHERE user_id=1
                AND lower(status) NOT IN ('completed','done','cancelled','closed')
                ORDER BY CASE lower(priority) WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                         due NULLS LAST,id DESC LIMIT 3""") if c is not None else []
        sample,source=store.samples("tasks")
        if tasks and not all(r["title"] in {s["title"] for s in sample} for r in tasks):
            source="PostgreSQL"
        if c is None:
            tasks=[r for r in sample if r["status"].lower() not in ("completed","done","cancelled","closed")][:3]
        elif not tasks:
            source="Local tasks"
        result.update(tasks=[dict(title=r["title"][:100],due=r.get("due")) for r in tasks],task_source=source)
    if "finance" not in off:
        records,src=store.samples("finance")
        if records:
            values=[Decimal(str(r["amount"])) for r in records]
            result["cash"]=dict(source=src,count=len(values),income=float(sum(n for n in values if n>0)),
                                expenses=float(-sum(n for n in values if n<0)),net=float(sum(values)))
    if "health" not in off:
        records,src=store.samples("health")
        if records:
            last=records[0]
            result["health"]=dict(source=src,date=str(last["date"]),sleep=last["sleep_h"],steps=last["steps"])
    return result


async def briefing(core,local):
    data=await asyncio.to_thread(snapshot,core,local)
    if "comms" not in core.router.disabled:
        try:
            mails,source=await asyncio.wait_for(asyncio.to_thread(gmail_list,core.hub,local),6)
            urgent=[m for m in mails if m["urgent"] and m["unread"]]
            data["mail"]=dict(source=source,urgent=len(urgent),checked=len(mails),
                              examples=[m["subject"] for m in urgent[:2]] if source=="mock" else [])
        except (HTTPException,TimeoutError,OSError,ValueError,KeyError,RuntimeError):
            pass
    return data


def install(router,app,db):
    @router.get("/diagnostics")
    async def status():
        return await asyncio.to_thread(diagnostics,app)

    @router.get("/briefing")
    async def daily_summary(local_only:bool=False):
        return await briefing(app.state.core,local_only)

    @router.get("/setup/profile")
    async def profile():
        return await db(lambda c:owner(app.state.core.store,c))

    @router.post("/setup/profile")
    async def propose_name(body:dict):
        core=app.state.core
        epoch=core.gate.epoch
        name=body.get("name")
        if not isinstance(name,str):
            raise HTTPException(422,"Enter your display name.")
        name=" ".join(name.split())
        if (not 1<=len(name)<=60 or not any(ch.isalpha() for ch in name) or SECRET.search(name)
                or any(not ch.isprintable() or ch in "<>@/\\:" for ch in name)):
            raise HTTPException(422,"Use a display name of at most 60 characters without contact details.")
        previous=await profile()
        if body.get("version")!=previous["version"] or previous["private"]:
            raise HTTPException(409,"Name changed or private. Review the current name in Memory.")
        preview=dict(key="name",value=name,sensitive=False)
        return await core.gate.propose("meta",dict(kind="profile_write",preview=preview,
                                      version=previous["version"]),epoch,True)
