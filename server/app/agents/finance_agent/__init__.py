"""All currency arithmetic stays on the device."""
from collections import defaultdict
from decimal import Decimal
import re
from ..base import AgentResult as Result, BaseAgent
from ..pack import lookup, cite
from ...tools.registry import REGISTRY as tools


def money(value):
    return f"₹{value:,.2f}".removesuffix(".00")


def statement(rows,source,cap=None):
    income=expenses=Decimal(0)
    by_category=defaultdict(Decimal)
    points=[]
    for row in sorted(rows,key=lambda r:str(r["date"])):
        value=Decimal(str(row["amount"]))
        category=(row["category"] or "Other")[:48]
        if value>=0:
            income+=value
        else:
            expenses-=value
            by_category[category]-=value
        points.append(dict(date=str(row["date"]),category=category,amount=float(value),balance=float(income-expenses)))
    if not points:
        raise ValueError("No rows")
    groups=[dict(name=k,amount=float(n)) for k,n in sorted(by_category.items(),key=lambda pair:-pair[1])]
    period=points[0]["date"]+" – "+points[-1]["date"]
    first=f"Check dining against your cap of {cap} each week." if cap else "Set a weekly limit for flexible expenses."
    second=f"Review the largest outflow category, {groups[0]['name']}, before your next payday." if groups else "List the next bills due before allocating a surplus."
    controls=[first,second,"Compare actual inflows and outflows every Sunday and revise next week's plan."]
    return dict(type="cashflow",source=source,period=period,income=float(income),expenses=float(expenses),
                net=float(income-expenses),currency="INR",rows=points,controls=controls,categories=groups)


def finance(q,c):
    expression=re.sub(r"^(?:calculate|compute|what is)\s+","",q.lower()).rstrip("?")
    if re.fullmatch(r"[\d+*/(). -]+",expression) and re.search(r"\d",expression):
        value=tools["calculator"].call(c,expression=expression)
        return Result(value.get("result") or value["error"],trace=["calculator"])
    doc=lookup("finance",q)[0]
    if doc["title"] in ("Investing basics","Tax basics","Saving") and not re.search(r"cash\s?flow",q,re.I):
        return Result(doc["text"],citations=[cite(doc)],trace=["finance pack"])
    rows,source=tools["finance_query"].call(c)
    if not rows:
        return Result("I could not verify your cash flow. Import a transaction CSV or connect your ledger.",trace=["finance_query"])
    cap=c["profile"].get("dining_cap")
    if cap:
        c["used"].add("profile")
    card=statement(rows,source,cap)
    if "csv" in q.lower():
        return Result("Select a transaction CSV in Full Chat to preview its totals. This leaves the ledger unchanged.",[card],[source+" · finance_transactions"],trace=["finance_query"])
    intro=doc["text"]
    title="Sample rows" if source.startswith("Sample") else "Your latest rows"
    answer=(f"{intro} {title} ({card['period']}) show {money(card['income'])} in and {money(card['expenses'])} out, "
            f"for a net change of {money(card['net'])}.\n"+"\n".join(f"{i}. {s}" for i,s in enumerate(card["controls"],1)))
    prompt=""
    if doc["title"]=="Cash flow":
        prompt="Return only the opening definition in one short sentence, without figures. Use this source. "+intro
    return Result(answer,[card],[source+" · finance_transactions",cite(doc)],
                  trace=["finance pack","finance_query","category totals"],prompt=prompt,slot="definition")


agent=BaseAgent("finance","cashflow budgeting money expense income spending dining savings tax investment arithmetic transactions",
    r"cash\s?flow|dining|restaurant\w*|finance\w*|financial|budget\w*|expenses?|income|salary|invest\w*|tax\w*|money|sav(?:e|ings?)|stocks?|spend\w*|rent|bills?|rupees?|payments?|loans?|balance|transactions?|meal limit|eating out|food budget|calculate|compute|csv|ledger",finance,"reasoning")
