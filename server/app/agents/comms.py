import re
from fastapi import HTTPException
from .base import BaseAgent, AgentResult as Result
from ..integrations.gmail import EMAIL
from ..tools.registry import REGISTRY as tools


def run(q,c):
    hub=c["hub"]
    reply=bool(re.search(r"\b(reply|replies|respond|urgent|thread|inbox)\b",q,re.I))
    drafting=bool(re.search(r"\b(draft|reply|replies|respond|write|send|compose)\b",q,re.I))
    if reply or not drafting:
        mails,source=tools["gmail_list"].call(c)
    else:
        mails,source=[],hub.google.mode("send")
    inbox=dict(type="inbox",source=source,items=[dict(id=str(i+1),sender=m["sender"].split("@")[0],
                subject=m["subject"],urgent=m["urgent"]) for i,m in enumerate(mails)])
    order=re.search(r"\b(?:thread|email|mail|message|number)\s*#?([1-5])\b",q,re.I)
    selected=mails[int(order[1])-1:int(order[1])] if order else mails[:1]
    if "urgent" in q.lower():
        selected=[m for m in mails if m["urgent"]]
    if not drafting:
        text=" ".join(tools["thread_summarize"].call(c,text=m["body"]) for m in selected)
        if not re.search("read|summari|thread|urgent",q,re.I):
            text=f"{len(mails)} unread threads in this view. Choose a thread number to read."
        return Result(("Live Gmail" if source=="connected" else "Mock")+" inbox · "+(text or "No matching unread threads."),[inbox],trace=["gmail_list","thread_summarize"])
    live=hub.live("send",c["local_only"])
    if reply and source=="mock" and live:
        raise HTTPException(409,"Connect Gmail Read before replying. Mock threads cannot be sent to Gmail.")
    if not reply:
        address=EMAIL.search(q)
        match=re.split(r"\s+(?:about|regarding|saying)\s+|:\s+",q,1,flags=re.I)
        title=match[1][:90] if len(match)>1 else "Follow-up"
        selected=[dict(sender=address[0] if address else "" if live else "team@example.test",subject=title,body=title)]
    actions=[]
    cards=[]
    for m in selected:
        summary=tools["thread_summarize"].call(c,text=m["body"])
        subject=("Re: " if reply and not m["subject"].lower().startswith("re:") else "")+m["subject"]
        line="Thanks for the note. I’ll review this and follow up shortly." if reply else "Could you please share an update on "+subject+"?"
        if reply and source=="mock":
            line={"1":"Thanks for flagging the test slot. I’ll check availability and follow up before 4 pm.",
                  "3":"Thanks for the heads-up. I’ll verify the room number and send an update before the team arrives."}.get(m["id"],line)
        body=tools["draft_reply"].call(c,body=f"Hello,\n\n{line}\n\nBest,\n{c['name']}")["draft"]
        action=tools["propose_send_email"].call(c,to=[m["sender"]] if m["sender"] else [],subject=subject,body=body)
        action["source"]=source
        if reply and live and m.get("message_id"):
            action["thread"]=dict(id=m["id"],ref=m["message_id"],to=m["sender"],subject=subject)
        actions.append(action)
        cards.append(dict(type="email",summary=summary,**action["preview"]))
    if not actions:
        return Result("No matching unread threads in the first five. Nothing drafted.",[inbox])
    if reply:
        cards.append(inbox)
    label="Gmail" if live else "mock"
    return Result(f"I prepared {len(actions)} {label} draft"+("s" if len(actions)>1 else "")+
                  " for individual review. Nothing has been sent.",cards,actions_proposed=actions,
                  trace=(["gmail_list","gmail_read","thread_summarize"] if reply else [])+["draft_reply"])


agent=BaseAgent("comms","email messages inbox contacts reply drafts communication",
    r"comms|gmail|e?mails?|thread|reply|replies|draft\w*|compose|inbox|send|contacts?|messages?|whatsapp|sms|call",run)
