"""Rexy's single-owner async turn graph. All specialist handoffs occur here."""
import asyncio
import re
from .read_gate import Guard
from .loop import plan_reads
from ..tools.public import safe_link
from ..integrations.hub import Hub
from ..models.router import ModelRouter
from ..agents.health import URGENT
import time
from fastapi import HTTPException
from ..agents.registry import AGENTS, Result
from ..memory.facts import SECRET, sensitive, subject
from ..tools.registry import REGISTRY
from .embedding import Encoder, cosine

import os
from .. import metrics
from ..decide.heuristics import Heuristics, THRESHOLD, FOLLOW, QUESTION, lexical
from ..decide.model_decider import FastModel
from ..decide.partials import identity
from .gate import digest
from .planner import build,execute,split

HISTORY = re.compile(r"\b(?:last time|discuss(?:ed)?|talk(?:ed)? about|previously|earlier|last chat|last conversation)\b",re.I)


def classify(text, encoder):
    vector = encoder.encode(text, True)
    semantic = {}
    if encoder.model is not None:
        semantic = {a.name:cosine(vector, encoder.description(a.domain)) for a in AGENTS.values()}
        if encoder.model is None:
            return classify(text,encoder)
    return vector, dict(text=text,similarity=semantic)


def memory_answer(text,ctx,key,candidate,secret):
    profile,used=ctx["profile"],ctx["used"]
    if secret:
        return Result("Please keep credentials out of chat. I won’t save this message.")
    if candidate:
        previous=profile.get(candidate.key)
        if previous is not None and str(previous)==candidate.value:
            used.add("profile")
            return Result("That matches your confirmed profile.",trace=["profile_read"])
        action=REGISTRY["profile_write"].call(ctx,key=candidate.key,value=candidate.value,sensitive=candidate.sensitive)
        action["version"]=ctx["profile_versions"].get(candidate.key,digest(None))
        if candidate.key in ctx["profile_versions"]:
            question="Your profile already contains this fact. Should I replace it with the proposed value?"
        else:
            question="Please review this fact before I save it."
        return Result(question,actions_proposed=[action])
    if re.search(r"what (?:do you )?(?:know|remember) about me",text,re.I):
        if not profile:
            return Result("I don’t have any active profile facts yet.")
        used.add("profile")
        return Result("Here’s what I remember. "+" · ".join(f"{k.replace('_',' ')} — {v}" for k,v in profile.items()),trace=["profile_read"])
    if HISTORY.search(text):
        previous=ctx["working"] if FOLLOW.search(text) else next(iter(ctx["episodes"]),{})
        if previous and previous.get("summary") and not previous.get("fact_key") and not previous.get("key"):
            used.add("working" if previous is ctx["working"] else "episodes")
            return Result("Last time, "+previous["summary"],trace=["recall"])
    if key in profile:
        used.add("profile")
        lead="Last time, we set your dining cap to" if key=="dining_cap" else f"Your {key.replace('_',' ')} is"
        return Result(f"{lead} {profile[key]}.",trace=["profile_read"])
    if key=="name":
        return Result("I know you as "+ctx["owner"]+".",trace=["owner profile"])
    if key in ctx["private_keys"] or key in {"dining_cap","goal","preference","recurring_topic","salary","address","phone","income","blood_group"} or (key or "").startswith("favorite_"):
        return Result("I don’t have an active "+key.replace("_"," ")+" for you. You can check Settings → Memory.")
    if HISTORY.search(text):
        return Result("I couldn’t find a related earlier turn. Which topic should I look for?")


async def transaction(fn,*args):
    # An interrupt must not release the owner lock in the middle of a write.
    future=asyncio.create_task(asyncio.to_thread(fn,*args))
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        await future
        raise


class Core:
    def __init__(self,store):
        self.store=store
        self.encoder=Encoder()
        self.router=ModelRouter()
        self.local=Heuristics()
        self.fast=FastModel(self.router)
        self.lock=asyncio.Lock()
        self.hub=Hub(store,self.router)
        self.gate=Guard(self.hub)
        self.vision_jobs=set()
        self.outputs=set()

    async def turn(self,text,cid,manual,emit,local_only=False,*,mode=None,draft=None,wake_state="text"):
        decider=self.fast if (mode or os.getenv("DECIDER_MODE"))=="fast_model" else self.local
        clock=metrics.CURRENT.get() or metrics.Clock()
        if not decider.is_addressed(text,wake_state).addressed:
            clock.update(error="unaddressed")
            return ""
        from ..instant import WAKE
        text=WAKE.sub("",text).strip()
        complete=decider.is_complete(text,{"final":True})
        clock.mark("decide")
        async with self.lock:
            start=time.perf_counter()
            epoch=self.gate.epoch
            text=" ".join(text.split())
            stages=["ingest","decide","classify_intent"]
            await emit(type="state",orb="routing")
            secret=bool(SECRET.search(text))
            urgent=bool(URGENT.search(text))
            candidate=None if urgent or "meta" in self.router.disabled else AGENTS["meta"].candidate(text)
            key=candidate.key if candidate else subject(text)
            private=secret or sensitive(text) or urgent or bool(candidate and candidate.sensitive)
            if manual=="vision" or AGENTS["vision"].pattern.search(text):
                private=True
            safe="" if private else text
            vector,intent=await asyncio.to_thread(classify,safe,self.encoder)
            ctx=await asyncio.to_thread(self.store.context,cid,safe,vector,self.encoder.version)
            if ctx["cid"]!=cid:
                await emit(type="conversation_created",conversation_id=ctx["cid"])
            ctx.update(used=set(),store=self.store,hub=self.hub,preferences={})
            if not key and not candidate and not private and ctx["episodes"] and HISTORY.search(text):
                recent=ctx["episodes"][0]
                if recent.get("fact_key") in ctx["profile"]:
                    key=recent["fact_key"]
                    ctx["used"].add("episodes")
            if candidate and key in ctx["private_keys"]:
                candidate.sensitive=True
            if not key and not candidate and not private and FOLLOW.search(text) and ctx["working"] and (HISTORY.search(text) or not any(a.pattern.search(text) for a in AGENTS.values())):
                key=ctx["working"].get("key")
                ctx["used"].add("working")
            private=private or key in ctx["private_keys"] or "name" in ctx["private_keys"]
            intent["text"]=text
            scores={a.name:await a.can_handle(intent) for a in AGENTS.values()}
            if secret or candidate or key in ctx["profile"] or key in ctx["private_keys"] or HISTORY.search(text):
                scores["finance" if key=="dining_cap" else "meta"]=1.
            elif re.fullmatch(r"[\d+*/(). -]+",text) and re.search(r"\d\s*[+*/-]\s*\d",text):
                scores["finance"]=1.
            elif "working" in ctx["used"] and max(scores.values())<THRESHOLD:
                scores[ctx["working"]["agent"]]=.8
            if not re.search(r"\w",text):
                scores=dict.fromkeys(AGENTS,0.)
            if candidate:
                private=True
            direct=memory_answer(text,ctx,key,candidate,secret)
            if direct and max(scores.values())<THRESHOLD:
                scores["meta"]=.95
            if urgent:
                direct=Result("This may be an emergency. Contact local emergency services now. Do not wait for a chat response.")
                scores["health"]=1.
            elif not manual and not direct:
                for pattern,slug in [
                    (r"^(?:please )?(?:write|add|save|create) (?:a )?(?:note|journal entry)\b","meta"),
                    (r"^(?:please )?(?:research|search|look up|find sources|fetch|(?:read|summarize) (?:page )?https)\b","research"),
                    (r"\b(?:look at my screen|on my screen|screen capture|screenshot|spreadsheet|analy[sz]e my screen)\b","vision"),
                    (r"^(?:please )?(?:send|draft|reply|write (?:an? )?email)\b","comms"),
                    (r"^remind me.*\b(water|health|exercise|hydrate|sleep)\b","health"),
                    (r"^(?:please )?(?:schedule|book|add a task|remind me)\b","personal")]:
                    if re.search(pattern,text,re.I):
                        scores[slug]=1.
                        break
            previous=ctx["working"].get("agent") if ctx["working"] else None
            raw=lexical(text)
            for n,value in raw.items():
                if value and scores[n]<1:
                    scores[n]=round(.72*scores[n]+.28*value,3)
            intent=await decider.classify_intent(text,dict(scores=scores,manual=manual,previous=previous,private=private))
            if intent.is_followup and previous and not direct and intent.reason=="memory":
                ctx["used"].add("working")
            if intent.reason in ("model","memory"):
                scores[intent.agent]=max(scores[intent.agent],intent.confidence)
            clock.mark("route")
            jobs=split(text,scores,manual)
            if intent.reason=="model":
                jobs=[(intent.agent,text)]
            uncertain=complete.needs_clarification or intent.needs_clarification
            if not manual and not direct and re.search(r"\b(?:spreadsheet|look at my screen|analy[sz]e my screen)\b",text,re.I):
                jobs=[("vision",text)]
            if uncertain and not direct:
                jobs=[]
            if direct:
                jobs=[(manual or max(scores,key=scores.get),text)]
            selected=[name for name,_ in jobs] or ["meta"]
            if selected[0] in self.router.disabled and not urgent and not secret:
                candidate=None
                direct=Result("This specialist is disabled. Enable it in Settings → Models.")
                jobs=[(selected[0],text)]
                selected=selected[:1]
            if any(agent in ("health","comms","vision","personal") for agent in selected) or re.search(r"\b(note|journal entry)\b",text,re.I):
                private=True
            ctx.update(private=private,local_only=local_only,models=[],gate=self.gate,epoch=epoch,
                       original=text,tool_cache={},sources={},tainted=set(),read_log=[],
                       loop={"mode":"legacy","steps":[]})
            current=identity(text,selected[0],cid,manual,epoch)
            stale=bool(draft and decider.is_plan_stale(draft,current))
            if stale:
                stages.append("discard_stale")
            proposed=draft.get("plan") if draft and not stale else None
            plan=build(jobs,proposed.model_dump() if proposed else None)
            if proposed and plan==proposed:
                stages.append("early_plan")
            clock.mark("plan")
            confidence=1. if manual else scores[selected[0]] if jobs else intent.confidence
            clock.update(route_agent=selected[0],route_confidence=confidence)
            grounded=True
            ranked=sorted(scores,key=lambda n:(n==selected[0],scores[n]),reverse=True)
            await emit(type="routing",agents=[dict(name=n,confidence=scores[n]) for n in ranked],selected=selected,manual=bool(manual))
            await emit(type="state",orb="thinking")
            if not jobs:
                stages.append("clarify")
                results=[("meta",Result(plan.clarifying_question if plan else QUESTION))]
            else:
                stages+=["plan","dispatch"]
                results=[]
                if not direct:
                    try:
                        await plan_reads(self.router,jobs,ctx,emit)
                    except HTTPException as exc:
                        grounded=False
                        clock.update(error="unavailable")
                        results=[(selected[0],Result(str(exc.detail),trace=["read_blocked"]))]
                for name,part in (() if results else execute(plan,jobs)):
                    ctx["acting"]=name
                    await emit(type="step",step="dispatch",agent=name)
                    if not direct and name in self.router.disabled:
                        results.append((name,Result("This specialist is disabled. Enable it in Settings → Models.")))
                        continue
                    try:
                        if not direct and name=="coding":
                            self.hub.check("files")
                            self.hub.used("files")
                        for attempt in range(2):
                            ctx["evidence"]={}
                            if attempt:
                                ctx["tool_cache"].clear()
                            if direct:
                                result=direct
                            elif attempt or plan is None:
                                result=await AGENTS[name].run(part,ctx)
                            else:
                                result=await self.router.dispatch(AGENTS[name],part,ctx)
                            evidence=dict(agent="meta" if direct else name,tools=ctx["evidence"],profile=ctx["profile"],
                                          citations=result.citations,cards=result.cards)
                            check=decider.is_grounded(result.answer,evidence)
                            if check.grounded:
                                break
                            if result.actions_proposed or name not in ("finance","health","research"):
                                break
                            if not attempt:
                                stages.append("retry_read")
                                ctx.pop("highlight",None)
                        if not check.grounded:
                            grounded=False
                            clock.update(error="verification")
                            advice={"finance":"Import a transaction CSV or connect the ledger.",
                                    "health":"Import your measurements or connect a health source.",
                                    "research":"Try a narrower search with verifiable sources."}.get(name,"Try again.")
                            result=Result("I could not verify that answer. "+advice,trace=["verification_failed"])
                    except HTTPException as exc:
                        grounded=False
                        result=Result(str(exc.detail))
                        clock.update(error="unavailable")
                    except Exception:
                        grounded=False
                        clock.update(error="unavailable")
                        result=Result("I could not complete that tool request. Please retry.",trace=["tool_failed"])
                    results.append((name,result))
            if self.gate.epoch!=epoch:
                raise asyncio.CancelledError
            if ctx["tainted"]:
                stages.append("untrusted_data")
                private=True
            clock.update(grounded=grounded)
            stages+=["verify","permission_gate","compose","remember","respond"]
            proposals=[]
            for name,result in results:
                for action in result.actions_proposed:
                    gate=await AGENTS[name].act(action)
                    if decider.is_risky(action).requires_confirmation and gate["status"]=="approval_required":
                        proposals.append(("meta" if action["kind"]=="profile_write" else name,gate["action"]))
            await emit(type="step",step="compose")
            body="\n\n".join(r.answer for _,r in results)
            if body.startswith(("Cash flow","Last time","What ","Your ","The ","This ","Please ","Here","Start ")):
                body=body[:1].lower()+body[1:]
            answer=ctx["name"]+", "+body
            if ctx["storage"]=="temporary":
                answer+="\nStorage is offline. This session is temporary."
            if "profile" in ctx["used"]:
                if any(card["type"]=="cashflow" for _,r in results for card in r.cards):
                    key="dining_cap"
                if not key or key in ctx["private_keys"]:
                    private=True
            clock.mark("compose")
            cards=[card for _,r in results for card in r.cards]
            citations=[s for _,r in results for s in r.citations if isinstance(s,str) or safe_link(s.get("url"))]
            parts=re.findall(r"\S+\s*",answer)
            trace=dict(grounded=grounded,plan=plan.model_dump() if plan else None,agents=selected,scores=scores,manual=bool(manual),steps=stages,mode="local" if local_only else self.router.mode,model=", ".join(ctx["models"]) or "rules",
                       preferences=ctx["preferences"],
                       tools=list(dict.fromkeys(ctx["read_log"]+[t for _,r in results for t in r.trace]+[a["kind"] for _,a in proposals])),
                       tainted=sorted(ctx["tainted"]),sources=ctx["sources"],loop=ctx["loop"],
                       memory=sorted(ctx["used"]),encoder=self.encoder.version,tokens=len(parts),
                       latency_ms=round((time.perf_counter()-start)*1000))
            summary=None
            if not private:
                if key and (candidate or "profile" in ctx["used"]):
                    summary="we discussed your "+key.replace("_"," ")+"."
                elif "episodes" not in ctx["used"]:
                    summary="you asked “"+text[:125]+"”. "+results[0][1].answer.split("\n")[0][:175]
            embedding=await asyncio.to_thread(self.encoder.encode,summary) if summary else None
            hidden="[Private turn]"
            await emit(type="step",step="remember")
            linked=key if not private and "profile" in ctx["used"] else None
            tid,chat,storage=await transaction(self.store.record,ctx["cid"],hidden if private else text,
                hidden if private else answer,trace,summary,embedding,self.encoder.version,linked)
            if storage!=ctx["storage"] and storage=="temporary":
                answer+="\nOnly a temporary copy is available."
                parts=re.findall(r"\S+\s*",answer)
            if chat!=ctx["cid"]:
                await emit(type="conversation_created",conversation_id=chat)
            if not summary and jobs and not secret and not candidate:
                self.store.session_data(chat,dict(agent=selected[0],summary="",key=None))
            ids=[]
            if proposals:
                await emit(type="state",orb="permission_gate")
                for name,action in proposals:
                    task=asyncio.create_task(self.gate.propose(name,action,epoch,local_only))
                    try:
                        request=await asyncio.shield(task)
                    except asyncio.CancelledError:
                        await task
                        raise
                    uid=request["approval_id"]
                    ids.append(uid)
                    if action["kind"]=="send_email":
                        card=next(c for c in cards if c["type"]=="email" and "approval" not in c)
                        card.update(approval=uid,provider=request["action"]["provider"])
                    elif action["kind"]!="profile_write":
                        cards.append(dict(type="review",approval=uid,kind=action["kind"],preview=action["preview"]))
                    await emit(**request)
            clock.mark("first_token")
            for part in parts:
                await emit(type="token",text=part)
                await asyncio.sleep(0)
            await emit(type="message",final=True,text=answer,agent=selected[0],agents=selected,cards=cards,
                       citations=citations,trace_id=tid,memory=trace["memory"],storage=storage,conversation_id=chat,
                       clarify=not jobs,grounded=grounded,retry=not grounded,approval_ids=ids,
                       sources=ctx["sources"],tainted=bool(ctx["tainted"]),loop=ctx["loop"])
            return answer
