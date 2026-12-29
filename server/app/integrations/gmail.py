"""Unread threads and plain-text replies. Never open links, attachments or HTML."""
import base64
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import parseaddr
import re
from urllib.parse import quote
from fastapi import HTTPException
from ..memory.facts import SECRET

HOST="gmail.googleapis.com"
BASE="/gmail/v1/users/me/"
URGENT=re.compile(r"\b(?:urgent|asap|by (?:today|noon|eod)|overdue|time.sensitive|action required|immediate attention)\b",re.I)
EMAIL=re.compile(r"[A-Za-z0-9_+.-]{1,64}@(?:[A-Za-z0-9-]+\.)+[a-zA-Z]{2,63}")


def gmail_read(service,uid):
    data=service.call("read",HOST,BASE+"threads/"+quote(uid,safe="")+"?format=metadata&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Message-ID")
    messages=data.get("messages",[])
    unread=[m for m in messages if "UNREAD" in m.get("labelIds",[]) and "INBOX" in m.get("labelIds",[])]
    if not unread:
        return None
    latest=unread[-1]
    headers={h["name"].lower():h["value"] for h in latest["payload"]["headers"]}
    sender=parseaddr(headers.get("from",""))[1]
    subject=" ".join(headers.get("subject","(no subject)").split())[:130]
    snippet=" ".join(m.get("snippet","") for m in unread[-3:])[:600]
    if SECRET.search(subject+" "+snippet):
        subject,snippet="Private thread","Review in Gmail."
    mid=headers.get("message-id","")
    return dict(id=uid,sender=sender,subject=subject,body=snippet,
                message_id=mid if re.fullmatch(r"<[^<>\s]{1,240}>",mid) else "",urgent=bool(URGENT.search(subject+" "+snippet)),unread=True)


def gmail_list(hub,offline=False):
    scope="read"
    if not hub.live(scope,offline):
        hub.used(scope)
        return [m.copy() for m in hub.mock.mail if m["unread"]], "mock"
    data=hub.google.call(scope,HOST,BASE+"threads?q=is%3Aunread%20in%3Ainbox&maxResults=5")
    mails=[gmail_read(hub.google,t["id"]) for t in data.get("threads",[])[:5]]
    hub.used(scope)
    return [m for m in mails if m], "connected"


def send(service,preview,binding,thread=None):
    msg=EmailMessage(policy=SMTP)
    msg["To"]=", ".join(preview["to"])
    msg["Subject"]=preview["subject"]
    data={}
    if thread and preview["subject"]==thread["subject"] and preview["to"]==[thread["to"]]:
        data["threadId"]=thread["id"]
        msg["In-Reply-To"]=thread["ref"]
        msg["References"]=thread["ref"]
    msg.set_content(preview["body"])
    raw=base64.urlsafe_b64encode(msg.as_bytes()).decode()
    result=service.call("send",HOST,BASE+"messages/send","POST",binding=binding,data=dict(data,raw=raw))
    if not result.get("id"):
        raise HTTPException(502,"Unconfirmed. Check Gmail before retrying.")
    return "Gmail accepted the message."
