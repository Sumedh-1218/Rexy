import re
from datetime import datetime, timedelta, timezone

from ..integrations import calendar
from .base import AgentResult as Result, BaseAgent
from .pack import lookup, cite
from ..tools.registry import REGISTRY as tools

IST=timezone(timedelta(hours=5,minutes=30))
WEEK="monday tuesday wednesday thursday friday saturday sunday".split()
DAY=r"(?:next\s+)?(?:"+"|".join(WEEK)+r")|tomorrow|today|\d{4}-\d{2}-\d{2}"


def quick_add(text,now=None):
    now=now or datetime.now(IST)
    text=re.sub(r"(?<=\d)\s*([ap])\.?\s*m\.?",r" \1m",text,flags=re.I)
    day=re.search(r"\b("+DAY+r")\b",text,re.I)
    clock=re.search(r"\b(\d{1,2})(?::([0-5]\d))?\s*(am|pm)\b|\b([01]?\d|2[0-3]):([0-5]\d)\b",text,re.I)
    if not day or not clock:
        return None
    d=day[0].lower().split()[-1]
    if d in WEEK:
        target=now.date()+timedelta(days=(WEEK.index(d)-now.weekday())%7 or 7)
    elif d in ("today","tomorrow"):
        target=now.date()+timedelta(days=int(d=="tomorrow"))
    else:
        try:
            target=datetime.fromisoformat(d).date()
        except ValueError:
            return None
    h=int(clock[1] or clock[4])
    if clock[3]:
        if not 1<=h<=12:
            return None
        h=h%12+(12 if clock[3].lower()=="pm" else 0)
    start=datetime(target.year,target.month,target.day,h,int(clock[2] or clock[5] or 0),tzinfo=IST)
    duration=re.search(r"\bfor (\d{1,3})\s*(minutes?|mins?|hours?|hrs?)\b",text,re.I)
    minutes=int(duration[1])*(60 if duration[2].lower().startswith("h") else 1) if duration else 30
    if start<=now or not 1<=minutes<=720:
        return None
    title=re.sub(r"^(?:please )?(?:schedule|book|add|create|remind me to|set a reminder to)\s+(?:a |an )?","",text,flags=re.I)
    for match in (day,clock,duration):
        if match:
            title=title.replace(match[0],"")
    title=re.sub(r"(?:\s+(?:on|at|for))+\s*$",""," ".join(title.split()),flags=re.I).strip(" ,.")
    return dict(title=title[:120] or "Appointment",start_iso=start.isoformat(),end_iso=(start+timedelta(minutes=minutes)).isoformat())


def agenda(c):
    rows,source=tools["calendar_query"].call(c)
    entries=[dict(title=r["title"],start=r["start_iso"],end=r["end_iso"]) for r in rows]
    c["events"],c["calendar_mode"]=rows,source
    source="Live · Google Calendar · next 60 days" if source=="connected" else "Mock calendar · upcoming"
    todos,label=c["store"].samples("tasks")
    return dict(type="calendar",items=entries,source=source,tasks=[dict(title=r["title"],status=r["status"]) for r in todos],
                taskSource=label)


def run(q,c):
    evidence=cite(lookup("personal",q)[0])
    if re.search(r"weather|forecast",q,re.I):
        loc=re.split(r"\s+(?:in|for)\s+",q,flags=re.I)
        return Result(tools["weather_get"].call(c,location=loc[-1] if len(loc)>1 else "Pune"),trace=["weather_get"])
    if re.search(r"\b(map|maps|directions|route)\b",q,re.I):
        loc=re.split(r"\s+(?:to|of|for)\s+",q,flags=re.I)[-1]
        return Result("Open the map link to look up this destination. No location was shared.",
                      citations=[dict(title="Open in Maps",url=tools["maps_lookup"].call(c,query=loc))],trace=["maps_lookup"])
    data=agenda(c)
    actions=[]
    trace=["calendar_query"]
    if re.search(r"\b(should i book|draft booking reminder)\b",q,re.I):
        actions=[tools["todo_create"].call(c,title="Compare fares with the trip budget")]
        answer="I drafted a booking task for review. Nothing has been booked."
    elif re.search(r"^(?:please )?(?:add|create)\s+(?:a )?(?:task|todo)",q,re.I):
        title=re.sub(r"^.*?\b(?:task|todo)\b\s*(?:to )?","",q,flags=re.I).strip(" :")
        if not title:
            return Result("What should the task say?")
        actions=[tools["todo_create"].call(c,title=title[:120])]
        answer="Review this task before adding it to Daily Ops."
    elif re.match(r"^(?:please )?(?:schedule|book|create|add|remind me|set a reminder|move|reschedule|update|cancel|delete|remove)\b",q,re.I) and not re.search(r"^schedule (?:for |today\b|tomorrow\b)",q,re.I):
        op="delete" if re.search(r"^(?:please )?(cancel|delete|remove)",q,re.I) else "update" if re.search(r"^(?:please )?(move|reschedule|update)",q,re.I) else "create"
        if c["hub"].live("calendar_write",c["local_only"])!=(c["calendar_mode"]=="connected"):
            return Result("Connect both Calendar Read and Write to change Google events. I won’t mix live and mock calendars.")
        current={}
        if op!="create":
            found=[e for e in c["events"] if e["title"].casefold() in q.casefold()]
            if len(found)!=1 or not found[0]["editable"]:
                return Result("I need one matching, editable event. Use the exact title from Daily Ops. Recurring, all-day and shared events are read-only here.",[data])
            current=found[0]
            entry={k:current[k] for k in ("id","title","start_iso","end_iso","attendees","location")}
        else:
            entry={"attendees":[],"location":""}
        if op!="delete":
            parsed=quick_add(q)
            if not parsed:
                return Result("Which future day and time should I use? Try “Schedule dentist next Tuesday 4pm”.")
            if current:
                parsed["title"]=current["title"]
                if not re.search(r"\bfor \d+",q):
                    delta=datetime.fromisoformat(current["end_iso"])-datetime.fromisoformat(current["start_iso"])
                    parsed["end_iso"]=(datetime.fromisoformat(parsed["start_iso"])+delta).isoformat()
            entry.update(parsed)
        overlap=op!="delete" and calendar.overlaps(c["events"],entry)
        action=tools["propose_calendar_"+op].call(c,**entry)
        action.update(version=current.get("version"),source=c["calendar_mode"],conflict=overlap)
        actions=[action]
        start=datetime.fromisoformat(entry["start_iso"]).strftime("%a %d %b, %I:%M %p")
        answer=f"Review the request to {op} {entry['title']} for {start} IST. "+("There’s a conflict. Edit the time first." if overlap else "Nothing has changed yet.")
        data["proposed"]=entry
    elif re.search(r"\btasks?|todo\b",q,re.I):
        answer=data["taskSource"]+". "+" · ".join(t["title"] for t in data["tasks"][:5])
    else:
        answer=data["source"]+". "+" · ".join(e["title"]+" on "+e["start"][:16].replace("T"," ")+" IST" for e in data["items"][:4])
    return Result(answer,[data],[evidence],actions,trace=trace)


agent=BaseAgent("personal","personal assistant meetings calendar agenda appointments tasks reminders schedule weather maps routes travel booking",
    r"personal assistant|remind\w*|schedules?|reschedule|move|cancel|delete|meetings?|calendar|agenda|tasks?|daily ops|appointments?|plan my day|alarms?|book|flights?|todo|maps?|directions|weather|forecast|dentist",run)
