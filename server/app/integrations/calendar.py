from datetime import datetime,timedelta
from urllib.parse import quote,urlencode
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from .mocks import IST

HOST="www.googleapis.com"
BASE="/calendar/v3/calendars/primary/events"


def stamp(value):
    dt=datetime.fromisoformat(str(value))
    return (dt if dt.tzinfo else dt.replace(tzinfo=IST)).astimezone(IST).isoformat()


def event(row):
    def time(key):
        d=row[key]
        return stamp(d.get("dateTime") or d["date"])
    return dict(id=row["id"],title=row.get("summary") or "(busy)",start_iso=time("start"),end_iso=time("end"),
                attendees=[a["email"] for a in row.get("attendees",[]) if a.get("email")],
                location=row.get("location",""),version=row["etag"],
                editable="dateTime" in row["start"] and not row.get("recurringEventId")
                         and not row.get("attendeesOmitted") and row.get("organizer",{}).get("self",False))


def live_rows(hub,start,end):
    query=dict(timeMin=start,timeMax=end,singleEvents="true",orderBy="startTime",maxResults=250,
               fields="nextPageToken,items(id,summary,start,end,location,etag,attendees(email),organizer(self),recurringEventId,attendeesOmitted,status,transparency)")
    data=hub.google.call("calendar_read",HOST,BASE+"?"+urlencode(query))
    if data.get("nextPageToken"):
        raise HTTPException(409,"Too many entries to check safely. Review in Google Calendar.")
    return [event(e) for e in data.get("items",[]) if e.get("status")!="cancelled" and e.get("transparency")!="transparent"]


def mock_rows(hub,c):
    if c is None:
        return [dict(e,editable=True) for e in hub.mock.events]
    return [dict(id=str(r["id"]),title=r["title"],start_iso=stamp(r["start_at"]),end_iso=stamp(r["end_at"]),
                 attendees=r["attendees_json"] or [],location=r["location"] or "",version=r["version"],editable=r["rexy_mock"])
            for r in c.execute("""SELECT *,xmin::text AS version FROM meetings WHERE user_id=1
                AND end_at>now() ORDER BY start_at""")]


def query(hub,offline=False):
    live=hub.live("calendar_read",offline)
    if live:
        now=datetime.now(IST)
        rows=live_rows(hub,now.isoformat(),(now+timedelta(days=60)).isoformat())
    else:
        with hub.store.session() as c:
            rows=mock_rows(hub,c)
    hub.used("calendar_read")
    rows.sort(key=lambda e:e["start_iso"])
    return rows, "connected" if live else "mock"


def overlaps(rows,p):
    return any(e["id"]!=p.get("id") and e["start_iso"]<p["end_iso"] and e["end_iso"]>p["start_iso"] for e in rows)


def apply(hub,c,kind,p,mode,binding,version,check):
    uid=p.get("id")
    live=mode=="connected"
    path=BASE+("/"+quote(uid,safe="") if uid else "")
    if live:
        hub.live("calendar_read")
        if uid and not version:
            raise HTTPException(409,"Check event version before editing.")
        rows=[] if kind=="calendar_delete" else live_rows(hub,p["start_iso"],p["end_iso"])
    else:
        if c is not None:
            c.execute("SELECT pg_advisory_xact_lock(779302)")
        rows=mock_rows(hub,c)
        if uid and not any(e["id"]==uid and e.get("version")==version and e["editable"] for e in rows):
            raise HTTPException(409,"Event changed. Request a new preview.")
    if kind!="calendar_delete" and overlaps(rows,p):
        raise HTTPException(409,"Conflict detected. Nothing added. Choose another slot.")
    check()
    if live:
        body=None
        if kind!="calendar_delete":
            body=dict(summary=p["title"],start={"dateTime":p["start_iso"]},end={"dateTime":p["end_iso"]},
                      location=p["location"])
            if p["attendees"] or uid:
                if uid:
                    old=hub.google.call("calendar_read",HOST,path)
                    if old["etag"]!=version:
                        raise HTTPException(409,"Event changed. Refresh the preview.")
                    attendees={a.get("email"):a for a in old.get("attendees",[])}
                else:
                    attendees={}
                body["attendees"]=[attendees.get(a,{"email":a}) for a in p["attendees"]]
        method={"calendar_create":"POST","calendar_update":"PATCH","calendar_delete":"DELETE"}[kind]
        check()
        hub.google.call("calendar_write",HOST,path+"?sendUpdates=all",method,binding=binding,etag=version,data=body)
    elif c is None:
        if uid:
            hub.mock.events=[e for e in hub.mock.events if e["id"]!=uid]
        if kind!="calendar_delete":
            hub.mock.events.append(dict(p,id=uid or str(next(hub.store.seq)),version=str(next(hub.store.seq))))
    elif kind=="calendar_delete":
        c.execute("DELETE FROM meetings WHERE id=%s AND user_id=1 AND rexy_mock",(int(uid),))
    else:
        args=(p["title"],p["start_iso"],p["end_iso"],Jsonb(p["attendees"]),p["location"])
        if uid:
            c.execute("""UPDATE meetings SET title=%s,start_at=%s,end_at=%s,attendees_json=%s,location=%s
                WHERE id=%s AND user_id=1 AND rexy_mock""",(*args,int(uid)))
        else:
            c.execute("""INSERT INTO meetings(user_id,title,start_at,end_at,attendees_json,location,rexy_mock)
                VALUES(1,%s,%s,%s,%s,%s,true)""",args)
    return ("Google" if live else "Mock")+" calendar event "+kind.split("_")[1]+"d."
