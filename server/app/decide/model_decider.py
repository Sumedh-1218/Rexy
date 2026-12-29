"""An optional, local-only tiebreaker. It cannot authorize a tool."""
import asyncio
import os
import json
from .heuristics import Heuristics, THRESHOLD
from .base import Intent


def timeout_ms():
    try:
        return min(1500,max(1,int(os.getenv("DECIDER_TIMEOUT_MS","1500"))))
    except ValueError:
        return 1500


class FastModel(Heuristics):
    def __init__(self,router):
        self.router=router

    async def classify_intent(self,text,context):
        baseline=await super().classify_intent(text,context)
        if baseline.reason in ("manual","memory") or baseline.confidence>=.86 or context.get("private"):
            return baseline
        try:
            if not self.router.installed(self.router.models["ollama"]):
                return baseline
            hint="Classify only. reason must be model. Return a single JSON object matching "+json.dumps(Intent.model_json_schema(),separators=(",",":"))
            raw=await asyncio.wait_for(self.router.complete("decider",hint,text[:400],remote=False),timeout_ms()/1000)
            answer=Intent.model_validate_json(raw)
            score=context["scores"].get(answer.agent,0.)
            if answer.reason=="model" and score>=.34 and answer.confidence>=.8:
                joint=round(.5*score+.5*answer.confidence,3)
                if joint>=THRESHOLD and not answer.needs_clarification:
                    return answer.model_copy(update={"confidence":joint})
        except Exception:
            pass
        return baseline
