"""Only an ordered set of specialist dispatches can cross the planning boundary."""
import re
from typing import Literal
from pydantic import Field, ValidationError, model_validator
from ..decide.base import Record, Agent
from ..decide.heuristics import THRESHOLD, QUESTION
from ..agents.registry import AGENTS


class Step(Record):
    id:int=Field(ge=1,le=8)
    type:Literal["dispatch"]
    description:Agent
    tool:None=None
    args:None=None


class Plan(Record):
    intent:Literal["single","multi","clarify"]
    agent:Agent
    needs_clarification:bool
    clarifying_question:Literal["What would you like me to help with?"]|None
    steps:list[Step]=Field(max_length=8)
    answer_outline:list[Literal["evidence","summary","review"]]=Field(min_length=1,max_length=3)
    citations_required:bool

    @model_validator(mode="after")
    def valid(self):
        if self.needs_clarification!=bool(self.clarifying_question) or bool(self.steps)==self.needs_clarification:
            raise ValueError("Inconsistent clarification")
        expected="clarify" if not self.steps else "single" if len(self.steps)==1 else "multi"
        if self.intent!=expected or self.steps and self.steps[0].description!=self.agent:
            raise ValueError("Inconsistent steps")
        if [s.id for s in self.steps]!=list(range(1,len(self.steps)+1)):
            raise ValueError("Invalid order")
        if self.citations_required!=any(s.description=="research" for s in self.steps):
            raise ValueError("Invalid evidence policy")
        return self


def split(text,scores,manual):
    if manual:
        return [(manual,text)]
    if max(scores.values())<THRESHOLD:
        return []
    if re.search(r"\b(?:vacation|travel|trip) budget\b",text,re.I) and re.search("book|flight",text,re.I):
        return [(name,text) for name in ("finance","personal","research")]
    jobs=[]
    for part in re.split(r"\s*(?:;|\band then\b|\bthen\b|\band\b|\balso\b)\s*",text,flags=re.I):
        hits=[a.name for a in AGENTS.values() if a.pattern.search(part) and scores[a.name]>=THRESHOLD]
        if hits:
            name=max(hits,key=scores.get)
            if not any(a==name for a,_ in jobs):
                jobs.append((name,part))
    return jobs[:8] if len(jobs)>1 else [(max(scores,key=scores.get),text)]


def document(jobs):
    return dict(intent="clarify" if not jobs else "single" if len(jobs)==1 else "multi",
                agent=jobs[0][0] if jobs else "meta",needs_clarification=not jobs,
                clarifying_question=QUESTION if not jobs else None,
                steps=[dict(id=i,type="dispatch",description=name) for i,(name,_) in enumerate(jobs,1)],
                answer_outline=["evidence","summary","review"],
                citations_required=any(name=="research" for name,_ in jobs))


def build(jobs,draft=None):
    # Never accept a replacement agent, extra dispatch, or arguments from a draft.
    expected=document(jobs)
    for data in (draft if draft is not None else expected,expected):
        try:
            plan=Plan.model_validate_json(data) if isinstance(data,(str,bytes)) else Plan.model_validate(data)
            if [s.description for s in plan.steps]==[n for n,_ in jobs]:
                return plan
        except ValidationError:
            pass
    return None


def execute(plan,jobs):
    if plan is None:
        yield from jobs
    else:
        for step in plan.steps:
            yield step.description,jobs[step.id-1][1]
