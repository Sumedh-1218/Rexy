"""Single-owner storage. The fallback is process-local and never overwrites recovered data."""
import csv
import hashlib
import json
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from itertools import count
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from redis import Redis, RedisError
from fastapi import HTTPException
from ..orchestrator.embedding import cosine, terms


SEED = Path(__file__).resolve().parents[1] / "db/seed"
TTL = 3600
PREFIX = "rexy:core:1:"


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(c, sql, *args):
    return c.execute(sql,args).fetchall()


def one(c, sql, *args):
    return c.execute(sql,args).fetchone()


class Store:
    def __init__(self, postgres, redis, status):
        self.url, self.status = postgres, status
        self.cache = Redis.from_url(redis, socket_connect_timeout=.3, socket_timeout=.3, decode_responses=True)
        self.seq = count(-1,-1)
        self.facts, self.episodes, self.runs, self.chats, self.messages = [],[],[],[],[]
        self.working = {}
        self.settings = {"use_sensitive":False}
        self.audit = []
        self.needs_flush=False

    @contextmanager
    def session(self):
        c = None
        if self.status.get("postgres") != "unavailable":
            try:
                c = psycopg.connect(self.url, connect_timeout=2, options="-c statement_timeout=4000", row_factory=dict_row)
            except psycopg.Error:
                self.status["postgres"]="unavailable"
        if c is None:
            yield None
        else:
            with c:
                yield c

    def options(self,c):
        if c is None:
            return dict(self.settings)
        return {r["key"]:r["value_json"] for r in rows(c,
            "SELECT key,value_json FROM settings WHERE key IN ('use_sensitive','theme','mode','local_only','pii_redaction','router_mode','ollama_model','disabled_agents','free_accounts','approval_timeout','blur_screen','revoked_permissions')")}

    def option(self,c,key,value):
        if c is None:
            self.settings[key]=value
        else:
            c.execute("INSERT INTO settings(key,value_json) VALUES(%s,%s) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json",(key,Jsonb(value)))

    def profile(self,c):
        if c is None:
            return list(self.facts)
        return rows(c,"SELECT id,key,value_json AS value,sensitive,confirmed,updated_at FROM profile_facts WHERE user_id=1 ORDER BY updated_at DESC,id DESC")

    def forget_related(self,c,key):
        if c is not None:
            c.execute("DELETE FROM episodes WHERE user_id=1 AND fact_key=%s",(key,))
            c.execute("DELETE FROM messages WHERE fact_key=%s AND conversation_id IN (SELECT id FROM conversations WHERE user_id=1)",(key,))
        self.episodes[:]=[e for e in self.episodes if e["fact_key"]!=key]
        self.messages[:]=[m for m in self.messages if m["fact_key"]!=key]
        self.flush()

    def put(self,c,fact):
        current=next((v for v in self.profile(c) if v["key"]==fact.key),None)
        if current:
            self.forget_related(c,fact.key)
        if c is not None:
            if current:
                c.execute("UPDATE profile_facts SET value_json=%s,sensitive=%s,confirmed=true,updated_at=now() WHERE id=%s",
                          (Jsonb(fact.value),fact.sensitive,current["id"]))
                return current["id"]
            return one(c,"INSERT INTO profile_facts(user_id,key,value_json,sensitive) VALUES(1,%s,%s,%s) RETURNING id",
                       fact.key,Jsonb(fact.value),fact.sensitive)["id"]
        fid=current["id"] if current else next(self.seq)
        if current:
            self.facts.remove(current)
        self.facts.insert(0,dict(id=fid,key=fact.key,value=fact.value,sensitive=fact.sensitive,confirmed=True,updated_at=now()))
        return fid

    def remove(self,c,fact):
        self.forget_related(c,fact["key"])
        if c is None:
            self.facts.remove(fact)
        else:
            c.execute("DELETE FROM profile_facts WHERE user_id=1 AND id=%s",(fact["id"],))

    def flush(self):
        self.working.clear()
        self.needs_flush=True
        if self.status.get("redis")=="ok":
            try:
                for k in self.cache.scan_iter(match=PREFIX+"*"):
                    self.cache.delete(k)
                self.needs_flush=False
            except RedisError:
                self.status["redis"]="unavailable"

    def clear(self,c):
        if c is not None:
            c.execute("DELETE FROM profile_facts WHERE user_id=1")
            c.execute("DELETE FROM episodes WHERE user_id=1")
            c.execute("DELETE FROM conversations WHERE user_id=1")
        self.flush()
        for group in (self.facts,self.episodes,self.chats,self.messages,self.runs):
            group.clear()
        self.option(c,"use_sensitive",False)

    def conversation(self,c,cid=None):
        if c is None:
            if not any(r["id"]==cid for r in self.chats):
                cid=next(self.seq)
                self.chats.insert(0,dict(id=cid,started_at=now()))
            return cid
        if cid and one(c,"SELECT id FROM conversations WHERE user_id=1 AND id=%s",cid):
            return cid
        return one(c,"INSERT INTO conversations(user_id) VALUES(1) RETURNING id")["id"]

    def session_data(self,cid,write=None):
        if self.needs_flush and self.status.get("redis")=="ok":
            self.flush()
        key=PREFIX+str(cid)
        current=time.monotonic()
        self.working={k:v for k,v in self.working.items() if v[0]>current}
        if write is not None:
            self.working[key]=(current+TTL,write)
        if cid>0 and self.status.get("redis")=="ok":
            try:
                if write is not None:
                    self.cache.setex(key,TTL,json.dumps(write))
                else:
                    raw=self.cache.get(key)
                    if raw:
                        return json.loads(raw)
            except (RedisError,ValueError):
                self.status["redis"]="unavailable"
        return self.working.get(key,(0,{}))[1]

    def recall(self,c,query,vector,encoder):
        if c is not None:
            items=rows(c,"""SELECT id,summary,topic,fact_key,1-(embedding <=> %s::vector) AS score
                  FROM episodes WHERE user_id=1 AND encoder=%s AND embedding IS NOT NULL
                  ORDER BY score DESC,id DESC LIMIT 8""",json.dumps(vector),encoder)
            items+=rows(c,"""SELECT id,summary,topic,fact_key,0 AS score FROM episodes
                  WHERE user_id=1 AND encoder IS DISTINCT FROM %s ORDER BY id DESC LIMIT 150""",encoder)
        else:
            items=[{**e,"score":cosine(e["vector"],vector) if e["encoder"]==encoder else 0} for e in self.episodes]
        words=set(terms(query))
        for item in items:
            common=words.intersection(terms(item["summary"]))
            if common:
                item["score"]=max(item["score"],.36+len(common)/max(1,len(words))*.4)
            elif encoder=="lexical-v1":
                item["score"]=0
        return sorted([e for e in items if e["score"]>=.36],key=lambda e:e["score"],reverse=True)[:3]

    def context(self,cid,query,vector,encoder):
        with self.session() as c:
            cid=self.conversation(c,cid)
            options=self.options(c)
            profile=self.profile(c)
            facts={f["key"]:str(f["value"]) for f in profile
                   if f["confirmed"] and (not f["sensitive"] or options.get("use_sensitive") is True)}
            user=one(c,"SELECT display_name FROM users WHERE id=1")["display_name"] if c is not None else "Sumedh Nikam"
            versions={f["key"]:hashlib.sha256(json.dumps(str(f["value"]),sort_keys=True,separators=(",",":")).encode()).hexdigest() for f in profile}
            return dict(cid=cid,profile=facts,profile_versions=versions,name=(facts.get("name",user).split() or ["Sumedh"])[0],
                        owner=user,private_keys={f["key"] for f in profile if f["sensitive"]},
                        working=self.session_data(cid),episodes=self.recall(c,query,vector,encoder),
                        storage="postgres" if c is not None else "temporary")

    def samples(self,kind):
        queries={
            "finance":"SELECT date,category,amount,account,cashflow_tag FROM finance_transactions WHERE user_id=1 ORDER BY date DESC,id DESC LIMIT 500",
            "health":"SELECT date,sleep_h,steps FROM health_metrics WHERE user_id=1 ORDER BY date DESC,id DESC LIMIT 7",
            "meetings":"SELECT title,start_at,end_at FROM meetings WHERE user_id=1 ORDER BY (end_at<now()),start_at LIMIT 100",
            "tasks":"SELECT title,status FROM tasks WHERE user_id=1 ORDER BY id DESC LIMIT 5",
        }
        with self.session() as c:
            data=rows(c,queries[kind]) if c is not None else []
        with (SEED/f"{kind}_sample.csv").open(encoding="utf8",newline="") as f:
            sample=list(csv.DictReader(f))
        if not data:
            if kind in ("finance","health"):
                return [],"No verified rows"
            return list(reversed(sample)), "Sample CSV"
        def same(k,v,r):
            value=r.get(k)
            if value is None:
                return False
            if isinstance(v,datetime):
                return v==datetime.fromisoformat(value)
            return str(v)==str(value)
        seeded=all(any(all(same(k,v,r) for k,v in row.items()) for r in sample) for row in data)
        return data, "Sample rows · PostgreSQL" if seeded else "PostgreSQL"

    def record(self,cid,question,answer,trace,summary,embedding,encoder,key=None):
        with self.session() as c:
            cid=self.conversation(c,cid)
            agent=trace["agents"][0]
            if c is None:
                tid=next(self.seq)
                self.runs.insert(0,dict(id=tid,ts=now(),agent=agent,trace_json=trace,tokens=trace["tokens"],latency_ms=trace["latency_ms"]))
            else:
                tid=one(c,"INSERT INTO agent_runs(agent,trace_json,tokens,latency_ms,conversation_id) VALUES(%s,%s,%s,%s,%s) RETURNING id",
                        agent,Jsonb(trace),trace["tokens"],trace["latency_ms"],cid)["id"]
            for role,content in (("user",question),("assistant",answer)):
                if c is None:
                    self.messages.append(dict(id=next(self.seq),conversation_id=cid,role=role,content=content,agent=agent,
                                              fact_key=key,trace_id=tid,created_at=now()))
                else:
                    c.execute("""INSERT INTO messages(conversation_id,role,content,agent,trace_id,fact_key,tokens,latency_ms)
                              VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                              (cid,role,content,agent,tid,key,len(content.split()),trace["latency_ms"] if role=="assistant" else 0))
            if summary:
                if c is None:
                    self.episodes.insert(0,dict(id=next(self.seq),summary=summary,topic=agent,vector=embedding,
                                                encoder=encoder,fact_key=key,created_at=now()))
                else:
                    c.execute("INSERT INTO episodes(user_id,summary,embedding,encoder,topic,fact_key) VALUES(1,%s,%s::vector,%s,%s,%s)",
                              (summary,json.dumps(embedding),encoder,agent,key))
            if c is None:
                del self.runs[500:]
                del self.messages[:-1000]
                del self.episodes[500:]
        if summary:
            self.session_data(cid,dict(agent=agent,summary=summary,key=key))
        return tid,cid,"postgres" if c is not None else "temporary"

    def log(self,c,agent,action,status,target=None):
        digest=hashlib.sha256(json.dumps([agent,action,target]).encode()).hexdigest()
        if c is not None:
            c.execute("INSERT INTO audit_log(agent,action,approval_status,payload_hash,provider) VALUES(%s,%s,%s,%s,'local')",
                      (agent,action,status,digest))
        else:
            self.audit.insert(0,dict(id=next(self.seq),ts=now(),agent=agent,action=action,
                                     approval_status=status,payload_hash=digest,provider="local"))

    def export(self,c):
        if c is None:
            episodes=[{k:v for k,v in e.items() if k!="vector"} for e in self.episodes]
            chats,messages=self.chats,self.messages
        else:
            episodes=rows(c,"SELECT id,created_at,topic,summary FROM episodes WHERE user_id=1 ORDER BY id DESC")
            chats=rows(c,"SELECT id,started_at FROM conversations WHERE user_id=1 ORDER BY id DESC")
            messages=rows(c,"SELECT m.* FROM messages m JOIN conversations s ON s.id=m.conversation_id WHERE s.user_id=1 ORDER BY m.id")
        return dict(facts=self.profile(c),episodes=episodes,conversations=chats,messages=messages)

