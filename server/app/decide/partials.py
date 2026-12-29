"""One disposable draft per socket. No user state, tool or model is touched."""
from ..instant import WAKE,parse
from ..orchestrator.planner import build,split
from .heuristics import Heuristics,lexical


def identity(text,agent,cid,manual,epoch):
    return dict(text=" ".join(text.lower().rstrip(" .!?").split()),agent=agent,cid=cid,manual=manual,epoch=epoch)


class Partials:
    def __init__(self):
        self.previous=""
        self.draft=None
        self.sequence=0

    async def observe(self,msg,cid,epoch):
        text=msg.get("text","")
        if not isinstance(text,str) or len(text)>1000:
            return
        turn=msg.get("turn")
        if type(turn)!=int or turn<self.sequence:
            return
        if turn!=self.sequence:
            self.draft=None
            self.previous=""
            self.sequence=turn
        d=Heuristics()
        addressed=d.is_addressed(text,msg.get("wake_state","push")).addressed
        clean=WAKE.sub("",text).strip()
        final=msg.get("final") is True
        conf=msg.get("confidence")
        complete=d.is_complete(clean,dict(stable=self.previous==clean,final=final,
                              confidence=conf if type(conf) in (int,float) and 0<=conf<=1 else 0))
        self.previous=clean
        scores=lexical(clean)
        manual=msg.get("agent")
        if not isinstance(manual,str) or manual not in scores:
            manual=None
        route=await d.classify_intent(clean,dict(scores=scores,manual=manual))
        key=identity(clean,route.agent,cid,manual,epoch)
        stale=bool(self.draft and d.is_plan_stale(self.draft,key))
        if stale or not addressed:
            self.draft=None
        if addressed and not final and complete.complete and not route.needs_clarification and route.confidence>=.85 and not parse(clean):
            self.draft=dict(**key,plan=build(split(clean,scores,manual)))
        return dict(type="transcript",turn=turn,partial=not final,final=final,addressed=addressed,
                    text=clean if addressed else "",early=bool(self.draft),stale=stale,complete=complete.complete)
