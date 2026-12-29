"""Specialist registry. Cross-domain work belongs to the orchestrator."""
import re
from .base import AgentResult as Result, BaseAgent
from . import finance_agent, personal, coding, comms, research, health, vision
from ..memory.facts import extract


def meta(q,c):
    note=re.match(r"^(?:please )?(?:write|add|save|create) (?:a )?(?:note|journal entry)[: ]+(.{1,300})$",q,re.I)
    if note:
        from ..tools.registry import REGISTRY
        action=REGISTRY["journal_write"].call(c,text=note[1])
        return Result("Review this note before I add it to your journal.",actions_proposed=[action])
    if re.search(r"open.*vault|show.*vault",q,re.I):
        return Result("The Data Vault contains six sample tables. Use the tabs to switch between them.")
    if re.search(r"\b(hello|hi|hey|morning|evening|thank\w*)\b",q,re.I):
        return Result("I’m here. What would you like to work on?")
    return Result("What goal or preference would you like me to remember?")


class MemoryAgent(BaseAgent):
    def candidate(self,query):
        return extract(query)


AGENTS={a.name:a for a in [
    finance_agent.agent, health.agent, personal.agent, comms.agent,
    research.agent, coding.agent, vision.agent,
    MemoryAgent("meta","goals journal reflection memory personal profile preferences name habits",
                r"meta|life|note|journal\w*|habit\w*|goals?|remember|recall|profile|name|prefer\w*|memory|mood|diary|mindful\w*|meditat\w*|data vault|system status|hello|hi|hey|thanks?|good morning|good evening",meta)
]}

