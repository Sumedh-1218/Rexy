import re
from decimal import Decimal
from .base import Address, Completion, Intent, Risk, Grounding
from ..instant import WAKE
from ..agents.registry import AGENTS

THRESHOLD=.60
FOLLOW=re.compile(r"^(?:and\b|what about\b|what was (?:it|that)|how about\b|tell me more|continue|more detail|how do i control it|what did we discuss|what is it|explain that|again\b)",re.I)
UNCLEAR=re.compile(r"(?:open|show|show me|that|do it|send it|send|go|help|uh+|um+|it|what|something|check|change it|delete it|book it|cancel it|please|fix it|schedule)",re.I)
DANGLING=re.compile(r"\b(?:and|or|but|to|with|about|my|the|a|an|for|then|because|please|from|at|is|of|how do i)$",re.I)
NUMBER=re.compile(r"(?<![\w])[-+]?\d[\d,]*(?:\.\d+)?")
QUESTION="What would you like me to help with?"


def numbers(value):
    return {Decimal(s.replace(",","")) for s in NUMBER.findall(str(value))}


def lexical(text):
    return {n:min(.98,.84+.05*len(a.pattern.findall(text))) if a.pattern.search(text) else 0.
            for n,a in AGENTS.items()}


class Heuristics:
    def is_addressed(self,text,wake_state):
        explicit=wake_state in ("text","push","active")
        wake=bool(WAKE.match(text))
        return Address(addressed=explicit or wake,confidence=1. if explicit else .97 if wake else 0.,
                       reason="explicit" if explicit else "wake" if wake else "ambient")

    def is_complete(self,partial_text,context):
        phrase=WAKE.sub("",partial_text).strip(" ,!.?।")
        stable=context.get("final") or context.get("stable") or (context.get("confidence") or 0)>=.92
        unclear=not re.search(r"\w",phrase) or bool(UNCLEAR.fullmatch(phrase) or DANGLING.search(phrase))
        return Completion(complete=bool(stable and not unclear),confidence=.96 if stable else .32,
                          needs_clarification=unclear,clarifying_question=QUESTION if unclear else None)

    async def classify_intent(self,text,context):
        manual=context.get("manual")
        scores=context.get("scores") or lexical(text)
        prev=context.get("previous")
        follow=bool(FOLLOW.search(text))
        leader=max(scores,key=scores.get)
        best=scores[leader]
        reason="keyword" if AGENTS[leader].pattern.search(text) else "semantic"
        if manual in AGENTS:
            leader,best,reason=manual,1.,"manual"
        elif follow and prev in AGENTS and best<THRESHOLD:
            leader,best,reason=prev,.85,"memory"
        alternatives=bool(re.search(r"\bor\b",text,re.I) and sum(v>=.8 for v in scores.values())>1)
        ambiguous=best<THRESHOLD or alternatives or bool(UNCLEAR.fullmatch(text.strip(" .!?")))
        return Intent(agent=leader if not ambiguous else "meta",confidence=round(min(best,1.),3),
                      is_followup=follow,needs_clarification=ambiguous,reason="ambiguous" if ambiguous else reason)

    def is_risky(self,action):
        kind=action.get("kind","").removeprefix("propose_")
        if kind in {"finance_query","health_query","calendar_query","profile_read","calculator",
                    "thread_summarize","draft_reply","gmail_read","gmail_list","web_search","food_lookup"}:
            return Risk(risk="low",requires_confirmation=False,reason="read")
        medium=kind in {"ui_change","todo_create","reminder_create","journal_write","profile_write"}
        return Risk(risk="medium" if medium else "high",requires_confirmation=True,reason="review required")

    def is_plan_stale(self,plan,new_context):
        return any(plan.get(k)!=new_context.get(k) for k in ("text","agent","cid","epoch","manual"))

    def is_grounded(self,answer,evidence):
        issues=[]
        agent=evidence["agent"]
        tools=evidence.get("tools",{})
        sources=evidence.get("citations",[])
        if agent=="research":
            urls={r["url"] for r in tools.get("web_search",[]) if r.get("url","").startswith("https://")}
            content=" ".join(r["text"] for r in tools.get("web_search",[]))
            pages=tools.get("fetch_page")
            if pages and pages[0]:
                content+=" "+pages[0]
                if tools.get("page_url"):
                    urls.add(tools["page_url"])
            tokens=lambda t:set(re.findall(r"[a-z]{4,}",t.lower()))
            words=tokens(answer)
            if not words.intersection(tokens(content)) or numbers(answer)-numbers(content):
                issues.append("unverified summary")
            if not sources or not all(isinstance(c,dict) and c.get("url") in urls for c in sources):
                issues.append("missing citation")
        if agent in ("finance","health"):
            text=re.sub(r"(?m)^[123]\. ","",answer)
            expected=set()
            if "calculator" in tools:
                expected=numbers(tools["calculator"].get("result",""))
            if "food_lookup" in tools:
                expected|=numbers(tools["food_lookup"])
            key=agent+"_query"
            if key in tools:
                rows,src=tools[key]
                if not rows or not any(isinstance(s,str) and s.startswith(src+" · ") for s in sources):
                    issues.append("missing rows or provenance")
                for row in rows:
                    expected|=numbers(row["date"])
                if rows and agent=="finance":
                    from ..agents.finance_agent import statement, money
                    card=statement(rows,src,evidence.get("profile",{}).get("dining_cap"))
                    if not evidence.get("cards") or evidence["cards"][0]!=card:
                        issues.append("ledger mismatch")
                    if "₹" in answer:
                        required=f'{money(card["income"])} in and {money(card["expenses"])} out, for a net change of {money(card["net"])}'
                        if required not in answer:
                            issues.append("currency fields do not agree")
                    for field in ("income","expenses","net"):
                        expected|=numbers(f"{card[field]:.2f}")
                    for row in rows:
                        expected|=numbers(row["category"])
                    expected|=numbers(evidence.get("profile",{}).get("dining_cap",""))
                if rows and agent=="health":
                    actual=[dict(date=str(r["date"]),sleep=float(r["sleep_h"]) if r["sleep_h"] is not None else None,
                                 steps=int(r["steps"]) if r["steps"] is not None else None) for r in rows]
                    if not evidence.get("cards") or evidence["cards"][0].get("items")!=actual:
                        issues.append("metrics mismatch")
                    first=actual[0]
                    hours="unrecorded" if first["sleep"] is None else str(first["sleep"])+" hours"
                    steps="unrecorded" if first["steps"] is None else str(first["steps"])
                    if f"Sleep was {hours} and steps were {steps}." not in answer:
                        issues.append("metric fields do not agree")
                    for field in ("sleep","steps"):
                        expected|=numbers(actual[0][field])
            if numbers(text)-expected:
                issues.append("unsupported figure")
        return Grounding(grounded=not issues,issues=issues)
