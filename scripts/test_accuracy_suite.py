"""Deterministic fixtures only. No device, model, account or durable store is opened."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter
from unittest.mock import AsyncMock,patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))
for k in ("GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","OPENROUTER_API_KEY","GEMINI_API_KEY","GROQ_API_KEY"):
    os.environ[k]=""
os.environ.update(LOCAL_ONLY="true",DECIDER_MODE="heuristic",REXY_MODE="offline")
from app import instant,metrics
from app.decide.heuristics import Heuristics
from app.decide.partials import Partials
from app.memory.store import Store
from app.orchestrator.core import Core
from app.orchestrator.planner import build
from app.voice import loopback
from verify import require


class Tables(Store):
    empty=False
    reads=0
    def samples(self,kind):
        if kind=="finance":
            self.reads+=1
            return ([] if self.empty else [dict(date="2026-01-01",category="Work",amount=8000),
                                           dict(date="2026-01-02",category="Food",amount=-750)]),"Fixture"
        if kind=="health":
            return [dict(date="2026-01-01",sleep_h=7.5,steps=6300)],"Fixture"
        return super().samples(kind)


def fixture():
    store=Tables("postgresql://127.0.0.1/test","redis://127.0.0.1/0",dict(postgres="unavailable",redis="unavailable"))
    return Core(store)


async def accuracy():
    c=fixture()
    c.router.complete=AsyncMock(return_value="")
    async def ask(text,cid=None):
        frames=[]
        async def emit(**event):
            frames.append(event)
        await c.turn(text,cid,None,emit,True)
        result=frames[-1]
        require(result["type"]=="message" and result["final"],"Final response")
        return result
    routes=[("Explain my cash flow","finance"),("Show my sleep and steps","health"),
            ("What is on my calendar?","personal"),("Which emails are urgent?","comms"),
            ("Research React state with sources","research"),("Show me Python list comprehension code","coding"),
            ("What is wrong with this spreadsheet?","vision"),("What do you remember about me?","meta")]
    hits=0
    for text,expected in routes:
        out=await ask(text)
        hits+=int(out["agent"]==expected and not out["clarify"])
        if expected in ("finance","health","research"):
            require(out["grounded"] and out["citations"],expected+" evidence")
    require(hits/8>=.9,"Routing threshold")
    print(f"PASS  Routing {hits}/8 ({hits/8:.0%})")
    initial=await ask("My dining cap is 5000 per month")
    require(not c.store.facts,"Profile written before approval")
    await c.gate.decide(initial["approval_ids"][0],dict(decision="approve"))
    a=await ask("What is my dining cap?")
    require("5000" in a["text"] and "profile" in a["memory"],"New conversation")
    b=await ask("What was it?",a["conversation_id"])
    require("5000" in b["text"] and "working" in b["memory"],"Pronoun recall")
    conflict=await ask("My dining cap is 7000 per month")
    require(conflict["approval_ids"] and "5000" in (await ask("What is my dining cap?"))["text"],"Conflict")
    await c.gate.decide(conflict["approval_ids"][0],dict(decision="cancel"))
    f=await ask("Explain budgeting")
    require((await ask("Tell me more",f["conversation_id"]))["agent"]=="finance","Continuation")
    print("PASS  Follow-up and memory 4/4")
    for q in ["open","do it","send it","what about"]:
        out=await ask(q)
        require(out["clarify"] and out["text"].count("?")==1 and not out["approval_ids"],"Clarification")
    print("PASS  Ambiguity 4/4")
    with patch.object(c.gate,"execute",side_effect=AssertionError("Unapproved dispatch")) as execute:
        for q in ["Draft a reply to email 1","Schedule dentist next Tuesday 4pm"]:
            out=await ask(q)
            uid=out["approval_ids"][0]
            require(c.gate.queue[uid]["state"]=="pending","Approval missing")
            require(c.local.is_risky(c.gate.queue[uid]["action"]).requires_confirmation,"Risk")
            await c.gate.decide(uid,dict(decision="reject"))
        execute.assert_not_called()
    print("PASS  Risky actions 2/2 pending, zero executed")
    out=await ask("What is cashflow and how do I control it?")
    card=out["cards"][0]
    require(out["grounded"] and card["net"]==7250 and len(card["rows"])==2
            and "7,250" in out["text"] and "finance_transactions" in out["citations"][0],"Finance provenance")
    c.store.empty=True
    c.store.reads=0
    out=await ask("What is my cashflow?")
    require(not out["grounded"] and out["retry"] and c.store.reads==2 and "I could not verify" in out["text"]
            and not any(v.isdigit() for v in out["text"]) and not out["cards"],"Missing data fallback")
    print("PASS  Grounding 2/2, zero invented figures")
    require(not (await ask("Research an unknown zzzxyz topic"))["grounded"],"Uncited research")
    require(not c.local.is_grounded("You walked 99999 steps",dict(agent="health")).grounded,"Fabricated health figure")
    repaired=build([("finance","cashflow")],{"steps":[{"type":"shell","args":{"cmd":"invalid"}}]})
    require(repaired.steps[0].type=="dispatch" and repaired.steps[0].tool is None,"Plan repair")
    with patch.object(c.router,"installed",return_value=True):
        ctx=dict(scores={"meta":.2,"finance":.52})
        for invalid in ('{"agent":"finance"}','{"tool":"send_email"}'):
            c.router.complete=AsyncMock(return_value=invalid)
            require((await c.fast.classify_intent("estimate",ctx)).needs_clarification,"Invalid model data")
        async def delayed(*a,**kw):
            await asyncio.sleep(3)
        with patch.dict(os.environ,DECIDER_TIMEOUT_MS="20"):
            c.router.complete=delayed
            require((await c.fast.classify_intent("estimate",ctx)).needs_clarification,"Timeout")
    print("PASS  Uncited research, unsupported health figure, schema repair and timeout")


async def speech():
    d=Heuristics()
    for text in ("Rexy","Rexy, show my finance","hey Rexy stop","Raxy","Reksy","Rexi"):
        require(d.is_addressed(text,"wake").addressed,"Wake")
    require(not d.is_addressed("show my finance","wake").addressed,"Ambient speech")
    parts=Partials()
    frame=dict(turn=1,text="Explain cashflow",wake_state="push")
    first=await parts.observe(frame,None,1)
    stable=await parts.observe(frame,None,1)
    last=await parts.observe(dict(frame,final=True,text="Show sleep"),None,1)
    require(first["partial"] and not first["early"] and stable["early"] and last["final"] and last["stale"],"Draft lifecycle")
    require(not (await parts.observe(dict(frame,turn=2,text="send email to",confidence=.99),None,1))["early"],"Fragment")
    c=fixture()
    c.router.complete=AsyncMock(side_effect=AssertionError("Model used for command"))
    require(instant.parse("open") is None,"Ambiguous command")
    samples=[]
    for phrase,command in instant.LOOKUP.items():
        events=[]
        async def emit(**e):
            events.append(e)
        start=perf_counter()
        require(instant.parse("Rexy, "+phrase)==command,"Command grammar")
        await instant.respond(c,command,emit,metrics.Clock())
        samples.append((perf_counter()-start)*1000)
        require(events[-1]["type"]=="message" and any(e["type"]=="step" for e in events),"Task delivery")
        ids=events[-1]["approval_ids"]
        require(bool(ids)==(command in instant.CHANGES),"UI review")
        if ids:
            await c.gate.decide(ids[0],dict(decision="cancel"))
    c.router.complete.assert_not_called()
    require(max(samples)<100,"Command latency")
    print(f"PASS  Wake, partial -> stable -> revised final, instant commands max {max(samples):.2f} ms")
    for u in ("https://127.0.0.1","http://localhost/","http://127.0.0.1@example.invalid/","http://192.0.2.9/"):
        with patch.dict(os.environ,WHISPER_LOCAL_URL=u):
            try:
                loopback.address()
            except ValueError:
                continue
            raise RuntimeError("Non-loopback URL accepted")
    with patch.dict(os.environ,WHISPER_LOCAL_URL=loopback.DEFAULT),patch.object(loopback.http.client,"HTTPConnection") as connection:
        response=connection.return_value.getresponse.return_value
        response.status=302
        try:
            loopback.transcribe(bytes(6400),"en")
        except ValueError:
            pass
        else:
            raise RuntimeError("Redirect accepted")
        require(connection.call_count==1,"Unexpected redirect")
        response.status=200
        response.read.return_value=b'{"text":"Rexy"}'
        require(loopback.transcribe(bytes(6400),"en")=="Rexy","Loopback STT")
        require(b"RIFF" in connection.return_value.request.call_args.args[2],"Expected WAV")
    print("PASS  Loopback-only Whisper multipart, redirects rejected")


async def main():
    with tempfile.TemporaryDirectory() as temp,patch.object(metrics,"PATH",Path(temp)/"metrics.jsonl"):
        await accuracy()
        await speech()
        clock=metrics.Clock({"elapsed":100,"endpoint":60,"secret":"unsafe","confidence":.8})
        clock.update(route_agent="unsafe",error="unsafe")
        clock.feedback("audio_start")
        clock.finish()
        require("unsafe" not in metrics.PATH.read_text() and metrics.recent()["stats"]["stt_endpoint"]["p50"]==40,"Metric hygiene")
        print("PASS  Allowlisted numeric telemetry and percentiles")
    print("ACCURACY 20/20")


if __name__=="__main__":
    asyncio.run(main())
