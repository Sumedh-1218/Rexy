import asyncio
import time
import re
from dataclasses import dataclass,field
from .prompts import PERSONA,DOMAIN,POLICY
from ..tools.registry import tools_for
from ..orchestrator.embedding import terms


@dataclass
class AgentResult:
    answer: str
    cards: list = field(default_factory=list)
    citations: list = field(default_factory=list)
    actions_proposed: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    tokens: int = 0
    latency_ms: int = 0
    prompt: str = ""
    slot: str = ""
    local: bool = False


class BaseAgent:
    def __init__(self,name,domain,pattern,handler,preference="fast"):
        self.name=name
        self.domain=domain
        self.pattern=re.compile(r"\b(?:"+pattern+r")\b",re.I)
        self.system_prompt="\n\n".join([PERSONA,DOMAIN[name],POLICY])
        self.tools=tools_for(name)
        self.model_preference=preference
        self.handler=handler

    async def can_handle(self,intent):
        hits=len(self.pattern.findall(intent["text"]))
        overlap=len(set(terms(intent["text"])).intersection(terms(self.domain)))
        score=min(.99,.86+.045*hits+.015*overlap) if hits else min(.72,.34*overlap)
        similarity=intent["similarity"].get(self.name)
        if similarity is not None:
            semantic=max(0,min(.96,(similarity-.26)*1.75))
            score=max(score,semantic) if not hits else .9*score+.1*semantic
        return round(score,3)

    async def run(self,query,context):
        start=time.perf_counter()
        result=await asyncio.to_thread(self.handler,query,context)
        if result.prompt:
            from ..metrics import mark
            mark("inference")
        result.latency_ms=round((time.perf_counter()-start)*1000)
        result.tokens=len(result.answer.split())
        return result

    async def act(self,action):
        # Agents can only request a gate. Decisions belong to the orchestrator.
        return {"status":"approval_required","action":action,"executed":False}

