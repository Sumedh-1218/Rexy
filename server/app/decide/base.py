from typing import Literal, Protocol
from pydantic import BaseModel, ConfigDict, Field

Agent = Literal["finance","health","personal","comms","research","coding","vision","meta"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Score(Record):
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)


class Address(Score):
    addressed: bool
    reason: str


class Completion(Score):
    complete: bool
    needs_clarification: bool
    clarifying_question: str | None = None


class Intent(Score):
    agent: Agent
    is_followup: bool
    needs_clarification: bool
    reason: Literal["keyword","manual","memory","ambiguous","model","semantic"]


class Risk(Record):
    risk: Literal["low","medium","high"]
    requires_confirmation: bool
    reason: str


class Grounding(Record):
    grounded: bool
    issues: list[str]


class DecisionBackend(Protocol):
    def is_addressed(self,text:str,wake_state:str)->Address: ...
    def is_complete(self,partial_text:str,context:dict)->Completion: ...
    async def classify_intent(self,text:str,context:dict)->Intent: ...
    def is_risky(self,action:dict)->Risk: ...
    def is_plan_stale(self,plan:dict,new_context:dict)->bool: ...
    def is_grounded(self,answer:str,evidence:dict)->Grounding: ...
