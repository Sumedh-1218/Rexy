import re
from .base import BaseAgent, AgentResult as Result
from .pack import cite, lookup
from .personal import quick_add
from ..tools.registry import REGISTRY as tools

URGENT=re.compile(r"chest (?:pain|pressure)|(?:can't|can’t|cannot|unable to) breathe|severe (?:breathlessness|shortness of breath)|unconscious|not breathing|stroke symptoms",re.I)


def run(q,c):
    evidence=cite(lookup("health",q)[0])
    if URGENT.search(q):
        return Result("This could be an emergency. Contact local emergency services now. Do not wait for a chat response.",
                      citations=[dict(title="NHS · urgent symptoms",url="https://www.nhs.uk/symptoms/shortness-of-breath/")])
    if re.search(r"diagnos|symptom|prescri|treat|dosage|medication|disease|pain|medicine|fever",q,re.I):
        return Result("I can summarize recorded metrics. Please ask a qualified clinician about symptoms or medication.")
    if re.search("remind",q,re.I):
        item=quick_add(q)
        if not item:
            return Result("What future day and time should I use for this reminder?")
        action=tools["reminder_create"].call(c,title=item["title"],when_iso=item["start_iso"])
        return Result("Please review the wellness reminder in Full Chat.",actions_proposed=[action])
    if re.search(r"nutrition|calories|food|protein|banana|milk|oats|egg|rice",q,re.I):
        value=tools["food_lookup"].call(c,query=q)
        sources=[dict(title="Open Food Facts",url="https://world.openfoodfacts.org/")] if value.startswith("Live") else []
        return Result(value,citations=sources,trace=["food_lookup"])
    rows,src=tools["health_query"].call(c)
    if not rows:
        return Result("I could not verify your metrics. Connect a health source or import recorded measurements.",trace=["health_query"])
    data=[dict(date=str(r["date"]),sleep=float(r["sleep_h"]) if r["sleep_h"] is not None else None,
               steps=int(r["steps"]) if r["steps"] is not None else None) for r in rows]
    row=data[0]
    hours="unrecorded" if row["sleep"] is None else str(row["sleep"])+" hours"
    steps="unrecorded" if row["steps"] is None else str(row["steps"])
    return Result(f"{src}, {row['date']}. Sleep was {hours} and steps were {steps}. "+lookup("health","sleep")[0]["text"],
                  [dict(type="metrics",source=src,items=data)],[src+" · health_metrics"],trace=["health_query"])


agent=BaseAgent("health","sleep exercise fitness nutrition steps hydration wellness medication",
    r"health\w*|sleep|steps|workouts?|exercise|heart|fitness|diet|nutrition|calories|doctor|medical|symptoms?|chest pain|cannot breathe|medicine|blood pressure|food|wellness|water|hydration|protein|diagnos\w*|medication|fever",run)
