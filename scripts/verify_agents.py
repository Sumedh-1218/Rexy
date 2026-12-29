"""Loopback contract checks. No screen capture, account actions or permanent schedule writes."""
import json
import sys
from http.client import HTTPConnection
from verify_core import ask, change, socket, get, require, FINANCE
from verify import transport


def check_csv():
    conn=HTTPConnection("127.0.0.1",8765,timeout=8)
    try:
        conn.request("POST","/api/finance/preview",b"date,category,amount\n2026-01-01,Work,175\n2026-01-02,Food,-50\n",
                     {"X-Rexy":"core","Content-Type":"text/csv"})
        r=conn.getresponse()
        require(r.status==200 and json.loads(r.read())["net"]==125,"CSV preview failed")
    finally:
        conn.close()


def check_voice():
    with socket() as ws:
        ws.send(json.dumps(dict(type="voice_options",provider="browser",id=7)))
        ws.send(json.dumps(dict(type="user_message",mode="voice",text=FINANCE,local_only=True)))
        parts=[]
        final=None
        speaking=False
        while True:
            m=json.loads(ws.recv(timeout=45))
            require(m["type"]!="error","Voice transport error")
            if m.get("orb")=="speaking":
                speaking=True
            if m["type"]=="message":
                final=m
            if m["type"]=="token":
                parts.append(m["text"])
            if m["type"]=="voice_end":
                require(speaking and final and final["agent"]=="finance","Finance voice route")
                require(final["text"]=="".join(parts) and " ".join(m["browser"]).split()==final["text"].split(),"Voice content")
                break


def verify():
    health=get("/health")["status"]
    info=get("/health/providers")
    require(health in ("ok","degraded") and info["active"] in ("online","offline","local"),"Provider health")
    require("rules" in info["offline"] and "keys" in info,"Incomplete status")
    require(not info["disabled_agents"],"Enable all specialists in Settings > Models to test every route.")
    print("PASS  Health "+health+" / "+info["active"].upper()+" / provider status")
    transport()
    check_csv()
    with socket() as ws:
        def test(q,name,card=None,**extra):
            reply=ask(ws,q,local_only=True,**extra)
            require(reply["agent"]==name,"Unexpected route for "+name)
            if card:
                require(any(c["type"]==card for c in reply["cards"]),name+" card missing")
            return reply
        f=test(FINANCE,"finance","cashflow")["cards"][0]
        require(len(f["controls"])==3 and f["rows"] and "categories" in f,"Incomplete finance card")
        require(abs(f["income"]-f["expenses"]-f["net"])<.01,"Unexpected net")
        print("PASS  Finance totals, CSV preview, categories and controls")
        p=test("Schedule dentist next Tuesday 4pm","personal","calendar")
        try:
            require(p["cards"][0]["proposed"]["start_iso"][11:16]=="16:00","Calendar time")
        finally:
            for uid in p["approval_ids"]:
                change(f"approvals/{uid}/decide","POST",dict(decision="cancel"))
        test("Show sleep and steps","health","metrics")
        test("Show Python list comprehension code","coding","code")
        test("Look at my screen","vision","vision")
        test("What is my name?","meta")
        citations=test("Research React state with sources","research")["citations"]
        require(any(isinstance(x,dict) and x["url"].startswith("https://") for x in citations),"Missing citation")
        test(FINANCE,"coding","code",agent="coding")
        print("PASS  Calendar, Health, Coding, Vision consent, Meta, Research and manual lock")
        mail=test("Draft a reply to email 1","comms","email")
        uid=mail["cards"][0]["approval"]
        require(uid in mail["approval_ids"],"Missing email gate")
        path=f"approvals/{uid}/decide"
        try:
            edit=change(path,"POST",dict(decision="edit",edited={"body":"Test draft only."}))
            require(edit["approval_status"]=="pending" and not edit["executed"],"Draft edit")
            out=change(path,"POST",dict(decision="approve",revision=edit["revision"]))
            require(out["approval_status"]=="approved" and out["simulated"] and not out["executed"],"Unexpected send")
        finally:
            if any(a["id"]==uid for a in get("/api/approvals")):
                change(path,"POST",dict(decision="cancel"))
        print("PASS  Comms edit and mock approval, no send")
    check_voice()
    print("PASS  Finance voice stream and browser TTS handoff")
    print("STEP 6 OK")
    print("STEP 7 OK")


if __name__=="__main__":
    try:
        verify()
    except Exception as exc:
        sys.exit("FAIL  "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__)+
                 ". Check Start-Rexy.cmd and Settings > Models.")
