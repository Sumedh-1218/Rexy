"""Owner-only loopback REST transport and review queue."""
import asyncio
import csv
import json
import base64
from fastapi.responses import RedirectResponse, PlainTextResponse
from ..integrations.hub import PERMISSIONS
from .core import transaction, AGENTS
from ..models.router import MODES
from ..agents.finance_agent import statement
from ..agents.personal import agenda
from ..agents.vision import vision_describe
from ..tools.registry import REGISTRY
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from ..memory.facts import Fact, SECRET, sensitive
from ..memory.store import rows, one


async def access(core,fn,*args):
    def run():
        with core.store.session() as conn:
            return fn(conn,*args)
    async with core.lock:
        return await transaction(run)


async def configure(core,k,v):
    if not (k in ("use_sensitive","pii_redaction","local_only","blur_screen") and type(v) is bool or
            k=="ollama_model" and isinstance(v,str) and (not v or v in core.router.ready) or
            k=="approval_timeout" and type(v) is int and 15<=v<=300 or
            k=="theme" and v in ("light","dark","auto") or k=="mode" and v in MODES or
            k=="disabled_agents" and isinstance(v,list) and len(v)<=8 and all(isinstance(a,str) and a in AGENTS for a in v) or
            k=="free_accounts" and isinstance(v,list) and len(v)<=2 and all(a in ("gemini","groq") for a in v)):
        raise HTTPException(422,"Unsupported setting.")
    key="router_mode" if k=="mode" else k
    async with core.lock:
        def save():
            with core.store.session() as c:
                core.store.option(c,key,v)
                if k=="mode":
                    core.store.option(c,k,v)
        await transaction(save)
        router=core.router
        if k=="approval_timeout":
            core.hub.timeout=v
        elif k=="blur_screen":
            core.hub.blur=v
        elif k=="ollama_model":
            router.preference=v
        elif k=="mode":
            router.policy=v
        elif k=="local_only":
            router.private=v
        elif k=="disabled_agents":
            router.disabled=v
        elif k=="free_accounts":
            router.free=v
    if k in ("mode","local_only","free_accounts"):
        await router.check()
    elif k=="ollama_model":
        await router.check(local_only=True)
    return dict(key=k,value=v)


async def payload(request,size):
    data=bytearray()
    async for block in request.stream():
        if len(data)+len(block)>size:
            raise HTTPException(413,"Select a smaller input.")
        data.extend(block)
    return bytes(data)


def routes(app,origins):
    async def guard(request:Request,response:Response):
        if request.headers.get("origin") not in [None,*origins]:
            raise HTTPException(403,"Local clients only.")
        if request.method!="GET" and request.headers.get("x-rexy")!="core":
            raise HTTPException(403,"Use X-Rexy: core for updates.")
        response.headers["Cache-Control"]="no-store"

    router=APIRouter(prefix="/api",dependencies=[Depends(guard)])

    async def db(fn,*args):
        return await access(app.state.core,fn,*args)

    def store():
        return app.state.core.store

    from ..release import install
    install(router,app,db)

    @router.get("/settings")
    async def settings():
        values=await db(store().options)
        return [dict(key=k,value=v) for k,v in values.items()]

    @router.put("/settings")
    async def setting(body:dict):
        return await configure(app.state.core,body.get("key"),body.get("value"))

    def enabled(name):
        if name in app.state.core.router.disabled:
            raise HTTPException(403,"Enable this specialist in Settings → Models.")

    @router.post("/models/refresh")
    async def refresh_models():
        await app.state.core.router.check()
        return {"ok":True}

    @router.post("/models/test-local")
    async def test_local():
        return await app.state.core.router.test_local()

    @router.get("/daily")
    async def daily():
        enabled("personal")
        return await asyncio.to_thread(agenda,dict(store=store(),hub=app.state.core.hub))

    @router.post("/finance/preview")
    async def preview(request:Request):
        enabled("finance")
        hub().check("files")
        hub().used("files")
        try:
            text=(await payload(request,131072)).decode("utf-8-sig")
            data=REGISTRY["csv_parse"].call({},text=text)
            return statement(data,"CSV preview · unsaved")
        except (ValueError,csv.Error,OverflowError):
            raise HTTPException(422,"Use up to 500 UTF-8 rows with date (YYYY-MM-DD), category and signed amount.") from None

    def hub():
        return app.state.core.hub

    @router.get("/permissions")
    async def permissions():
        return hub().status()

    @router.post("/permissions/{name}/used")
    async def device_used(name:str):
        if name not in ("microphone","screen","files","notifications"):
            raise HTTPException(422,"Invalid device.")
        hub().check(name)
        hub().used(name)
        return {"ok":True}

    @router.put("/permissions/{name}")
    async def change(name:str,body:dict):
        if name not in PERMISSIONS or type(body.get("enabled")) is not bool:
            raise HTTPException(422,"Choose a permission.")
        def save(c):
            revoked=set(hub().revoked)
            (revoked.discard if body["enabled"] else revoked.add)(name)
            store().option(c,"revoked_permissions",sorted(revoked))
            store().log(c,"meta","permission_enable" if body["enabled"] else "permission_pause","approved",name)
            hub().revoked=revoked
            return hub().status()
        return await db(save)

    @router.get("/oauth/google/start")
    async def connect(scope:str):
        hub().check(scope)
        url=await asyncio.to_thread(hub().google.start,scope)
        if not url:
            return dict(mode="mock",scope=scope,connected=False)
        return RedirectResponse(url,303,headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})

    @app.get("/oauth/callback")
    async def callback(request:Request):
        args=request.query_params
        headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'none'"}
        try:
            await asyncio.to_thread(hub().google.callback,args.get("state",""),args.get("code",""))
        except Exception:
            return PlainTextResponse("Connection failed. Check consent, account and vault. Close this tab and retry in Rexy.",400,headers)
        return RedirectResponse("/oauth/complete",303,headers=headers)

    @app.get("/oauth/complete")
    async def done():
        return PlainTextResponse("Connection complete. Close this tab and return to Rexy Settings.")

    @router.post("/oauth/google/revoke")
    async def revoke():
        return await asyncio.to_thread(hub().google.revoke)

    @router.post("/vision")
    async def vision(request:Request):
        enabled("vision")
        hub().check("screen")
        core=app.state.core
        mime=request.headers.get("content-type","").split(";")[0]
        try:
            question="Describe this window."
            grid=None
            sample=False
            remote=request.query_params.get("remote")=="yes"
            if mime=="application/json":
                data=json.loads(await payload(request,8_000_000))
                if not isinstance(data,dict) or not isinstance(data.get("image"),str):
                    raise ValueError
                prefix="data:image/png;base64,"
                if not data["image"].startswith(prefix):
                    raise ValueError
                frame=base64.b64decode(data.pop("image")[len(prefix):],validate=True)
                question=data.get("question",question)
                grid=data.get("grid")
                sample=data.get("sample") is True
                remote=data.get("remote") is True and not sample and data.get("consent")=="once"
            elif mime in ("image/png","image/jpeg"):
                frame=await payload(request,5_900_000)
            else:
                raise ValueError
            if not isinstance(question,str) or len(question)>1000:
                raise ValueError
            hub().used("screen")
            job=asyncio.create_task(vision_describe(frame,core.router,remote,question,grid,sample))
            core.vision_jobs.add(job)
            try:
                while not job.done():
                    await asyncio.wait({job},timeout=.15)
                    if await request.is_disconnected():
                        job.cancel()
                if job.cancelled():
                    raise HTTPException(409,"Screen review stopped.")
                return await job
            finally:
                job.cancel()
                core.vision_jobs.discard(job)
        except (ValueError,TypeError,RecursionError,OverflowError):
            raise HTTPException(422,"Choose one valid PNG or JPEG up to 1600 pixels per side.") from None

    @router.get("/memory")
    async def viewer():
        def read(c):
            return dict(facts=store().profile(c),pending=app.state.core.gate.pending(),
                        use_sensitive=store().options(c).get("use_sensitive",False),
                        storage="postgres" if c is not None else "temporary",encoder=app.state.core.encoder.version)
        return await db(read)

    @router.get("/memory/export")
    async def export():
        return await db(store().export)

    @router.delete("/memory")
    async def clear(body:dict):
        if body.get("confirm")!="CLEAR":
            raise HTTPException(422,"Confirm before clearing memory.")
        def wipe(c):
            if c is None:
                raise HTTPException(503,"Reconnect PostgreSQL before clearing saved memory.")
            store().clear(c)

            store().log(c,"meta","clear_memory","approved")
            return {"cleared":True}
        await app.state.core.gate.expire(True)
        return await db(wipe)

    def find(c,uid):
        fact=next((f for f in store().profile(c) if f["id"]==uid),None)
        if not fact:
            raise HTTPException(404,"Fact unavailable. Refresh Memory.")
        return fact

    @router.patch("/memory/{uid}")
    async def edit(uid:int,body:dict):
        def change(c):
            fact=find(c,uid)
            value=body.get("value")
            if not isinstance(value,str) or not 1<=len(value.strip())<=300 or SECRET.search(value):
                raise HTTPException(422,"Enter a short value without credentials.")
            private=fact["sensitive"] or sensitive(value) or body.get("sensitive") is True
            if private and body.get("confirm") is not True:
                raise HTTPException(409,"Confirm this private edit first.")
            if private and c is None:
                raise HTTPException(503,"Reconnect PostgreSQL before saving private facts.")
            store().put(c,Fact(fact["key"],value.strip(),private))
            store().log(c,"meta","edit_fact","approved",uid)
            return dict(id=uid)
        return await db(change)

    @router.delete("/memory/{uid}")
    async def remove(uid:int):
        def delete(c):
            store().remove(c,find(c,uid))
            store().log(c,"meta","delete_fact","approved",uid)
            return dict(id=uid)
        return await db(delete)

    @router.get("/approvals")
    async def approvals(status:str="pending"):
        return app.state.core.gate.pending() if status=="pending" else []

    @router.post("/approvals/{uid}/decide")
    async def decide(uid:int,body:dict):
        return await asyncio.shield(app.state.core.gate.decide(uid,body))

    @router.get("/conversations")
    async def chats():
        return await db(lambda c:rows(c,"SELECT id,started_at FROM conversations WHERE user_id=1 ORDER BY id DESC")
                        if c is not None else list(store().chats))

    @router.post("/conversations")
    async def new():
        return {"id":await db(store().conversation)}

    @router.get("/conversations/{uid}/messages")
    async def messages(uid:int):
        return await db(lambda c:rows(c,"""SELECT m.* FROM messages m JOIN conversations s ON m.conversation_id=s.id
                    WHERE s.user_id=1 AND s.id=%s ORDER BY m.id""",uid) if c is not None else
                    [m for m in store().messages if m["conversation_id"]==uid])

    @router.get("/agent_runs")
    async def runs(limit:int=Query(50,ge=1,le=500)):
        return await db(lambda c:rows(c,"SELECT id,ts,agent,tokens,latency_ms FROM agent_runs ORDER BY id DESC LIMIT %s",limit)
                        if c is not None else store().runs[:limit])

    @router.get("/agent_runs/{uid}")
    async def trace(uid:int):
        result=await db(lambda c:one(c,"SELECT * FROM agent_runs WHERE id=%s",uid) if c is not None else
                        next((r for r in store().runs if r["id"]==uid),None))
        if not result:
            raise HTTPException(404,"Trace unavailable.")
        return result

    @router.get("/audit_log")
    async def audit(limit:int=Query(50,ge=1,le=500)):
        return await db(lambda c:rows(c,"SELECT id,ts,agent,action,approval_status,payload_hash,provider,approval_id FROM audit_log ORDER BY id DESC LIMIT %s",limit)
                        if c is not None else store().audit[:limit])

    app.include_router(router)
