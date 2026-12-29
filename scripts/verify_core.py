"""Loopback checks. Approves only its exact local, randomly named test fact and removes it afterwards."""
import argparse
from http.client import HTTPConnection
import json
import secrets
import string
import sys
from websockets.sync.client import connect
from verify import get, require, transport

FINANCE = "What is cashflow and how do I control it?"


def change(path,method,body=None):
    conn=HTTPConnection("127.0.0.1",8765,timeout=8)
    try:
        conn.request(method,"/api/"+path,json.dumps(body) if body else None,
                     {"X-Rexy":"core","Content-Type":"application/json"})
        response=conn.getresponse()
        require(response.status==200,f"{method} failed ({response.status})")
        return json.loads(response.read())
    finally:
        conn.close()


def socket():
    ws=connect("ws://127.0.0.1:8765/ws?user_id=1",origin="http://127.0.0.1:1420",
               open_timeout=5,close_timeout=2,proxy=None)
    require(json.loads(ws.recv(timeout=5)).get("orb")=="idle","Missing idle state")
    return ws


def ask(ws,text,**extra):
    ws.send(json.dumps(dict(type="user_message",text=text,mode="text",**extra)))
    frames=[]
    while True:
        m=json.loads(ws.recv(timeout=48))
        require(m["type"]!="error","Turn failed")
        if m.get("orb")=="idle":
            break
        frames.append(m)
    final=frames[-1]
    require(final["type"]=="message" and final.get("final"),"No final reply")
    states=[e["orb"] for e in frames if e["type"]=="state"]
    require(states[:2]==["routing","thinking"],"Routing state sequence")
    require("".join(e["text"] for e in frames if e["type"]=="token")==final["text"],"Token stream mismatch")
    route=next(e for e in frames if e["type"]=="routing")
    require(route["selected"][0]==final["agent"] and len(route["agents"])==8,"Routing mismatch")
    return final


def run(allow_degraded):
    ready=get("/health")=={"status":"ok"}
    require(ready or allow_degraded,"Start storage or explicitly use -AllowDegraded.")
    require(get("/health/providers")["active"] in {"local","online","offline"},"Expected mode")
    transport()
    print("PASS  Health, model mode, Echo and ping")
    with socket() as ws:
        reply=ask(ws,FINANCE)
        require(reply["agent"]=="finance","Cash flow routing")
        card=reply["cards"][0]
        require(card["type"]=="cashflow" and len(card["controls"])==3 and card["rows"],"Cash flow card")
        net=sum(r["amount"] for r in card["rows"])
        require(abs(net-card["net"])<.01 and abs(card["income"]-card["expenses"]-net)<.01,"Cash flow totals")
        trace=get("/api/agent_runs/"+str(reply["trace_id"]))["trace_json"]
        require("finance_query" in trace["tools"] and "respond" in trace["steps"],"Execution trace")
        require(ask(ws,FINANCE,agent="coding")["agent"]=="coding","Manual override")
        require(ask(ws,"Show schedule and check my inbox")["agents"]==["personal","comms"],"Multi-step plan")
        require(ask(ws,"???")["clarify"],"Clarification")
        ws.send(json.dumps(dict(type="user_message",mode="text",text=FINANCE)))
        require(json.loads(ws.recv(timeout=5)).get("orb")=="routing","Missing routing")
        ws.send('{"type":"interrupt"}')
        while True:
            m=json.loads(ws.recv(timeout=10))
            if m.get("orb")=="idle":
                break
            require(m["type"]!="message","Interrupt failed")
    print("PASS  Routing, Finance card, manual override, planner, stream, trace and interrupt")
    tag="check"+"".join(secrets.choice(string.ascii_lowercase) for _ in range(12))
    key="favorite_"+tag
    def find():
        return next((f for f in get("/api/memory")["facts"] if f["key"]==key),None)
    require(find() is None,"Test label already in use")
    prompt="What is my favorite "+tag+"?"
    try:
        with socket() as a:
            first=ask(a,"My favorite "+tag+" is cobalt")
            uid=first["approval_ids"][0]
            request=next(q for q in get("/api/approvals?status=pending") if q["approval_id"]==uid)
            preview={"key":key,"value":"cobalt","sensitive":False}
            action=request["action_json"]
            require(action["kind"]=="profile_write" and action["provider"]=="local" and action["preview"]==preview,"Unexpected proposal")
            change("approvals/"+str(uid)+"/decide","POST",dict(decision="approve",expected=preview,
                payload_hash=request["payload_hash"],revision=request["revision"]))
        fact=find()
        require(fact and fact["value"]=="cobalt","Fact missing")
        with socket() as b:
            recall=ask(b,prompt)
            require(first["conversation_id"]!=recall["conversation_id"],"Expected a fresh session")
            require("cobalt" in recall["text"] and "profile" in recall["memory"],"Recall mismatch")
            change("memory/"+str(fact["id"]),"PATCH",dict(value="amber"))
            require("amber" in ask(b,prompt)["text"],"Edit failed")
    finally:
        fact=find()
        if fact:
            change("memory/"+str(fact["id"]),"DELETE")
    require(not find(),"Delete failed")
    print("PASS  New-session recall, profile edit and delete")
    with socket() as ws:
        private=ask(ws,"My salary is "+tag)
        uid=private["approval_ids"][0]
        try:
            messages=get("/api/conversations/"+str(private["conversation_id"])+"/messages")
            require(tag not in json.dumps(messages),"Private candidate reached saved chat")
            require(not any(f["value"]==tag for f in get("/api/memory")["facts"]),"Unapproved fact saved")
        finally:
            change("approvals/"+str(uid)+"/decide","POST",dict(decision="cancel"))
    print("PASS  Sensitive fact withheld and discarded")
    print("CORE CHECKS OK" if ready else "CORE CHECKS OK - DEGRADED, durable storage not verified")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-degraded",action="store_true")
    try:
        run(parser.parse_args().allow_degraded)
    except Exception as exc:
        sys.exit("FAIL  "+(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__)+
                 ". Check the overlay and restart Start-Rexy.cmd.")
