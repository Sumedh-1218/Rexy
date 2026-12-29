"""Public model tasks only. The application computes facts and executes approved tools."""
import asyncio
import http.client
import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from . import offline
from ..memory.facts import SECRET, sensitive
from ..agents.base import AgentResult

HOSTS = {"openrouter":"openrouter.ai", "gemini":"generativelanguage.googleapis.com", "groq":"api.groq.com"}
CHAT = {"openrouter":"/api/v1/chat/completions", "groq":"/openai/v1/chat/completions"}
MODES = ("auto","online","offline")
NOTICES = {"local":"Switching to local mode, Rexy is ready.",
           "online":"Switching to online mode, Rexy is ready.",
           "offline":"Switching to local mode, Rexy is ready."}
PROBES = {"openrouter":"/api/v1/key", "gemini":"/v1beta/models?pageSize=1",
          "groq":"/openai/v1/models", "ollama":"/api/tags"}
MAX_OUT = 320
ROOT = Path(__file__).resolve().parents[3]


def limit(key, default):
    try:
        return min(10**9,max(0,int(os.getenv(key,default))))
    except ValueError:
        return 0


class Budget:
    """Single-device ledger. Only day, specialist, timestamp and token counts are recorded."""
    def __init__(self, path):
        self.path=Path(path)
        self.guard=threading.Lock()
        self.rpm=limit("RATE_LIMIT_PER_MIN_PER_AGENT",30)
        self.cap=limit("DAILY_TOKEN_CAP",200000)

    def charge(self, agent, reserve, receipt=None):
        now=time.time()
        day=datetime.now().date().isoformat()
        with self.guard:
            info=json.loads(self.path.read_text(encoding="ascii")) if self.path.exists() else {}
            if info.get("day")!=day:
                info=dict(day=day,tokens=0,calls=info.get("calls",{}))
            if not agent:
                return info["tokens"]
            if receipt:
                if receipt[0]!=day:
                    return
                info["tokens"]+=reserve-receipt[1]
            else:
                calls=[stamp for stamp in info["calls"].get(agent,[]) if stamp>now-60]
                if len(calls)>=self.rpm or info["tokens"]+reserve>self.cap:
                    return 0
                info["calls"][agent]=calls+[now]
                info["tokens"]+=reserve
            tmp=self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(info),encoding="ascii")
            tmp.replace(self.path)
            return day,reserve


def local():
    host=os.getenv("OLLAMA_HOST","").strip() or "http://localhost:11434"
    addr=urlparse(host if "://" in host else "http://"+host)
    if addr.scheme!="http" or addr.hostname not in ("localhost","127.0.0.1","::1") or addr.username is not None or addr.path not in ("","/") or addr.query or addr.fragment:
        raise ValueError("Loopback Ollama only")
    return http.client.HTTPConnection("::1" if addr.hostname=="::1" else "127.0.0.1",addr.port or 11434,timeout=42)


def request(provider,path,body=None,probe=False):
    conn=local() if provider=="ollama" else http.client.HTTPSConnection(HOSTS[provider],timeout=4)
    try:
        if probe:
            conn.timeout=1.6
        headers={"Content-Type":"application/json"}
        if provider in HOSTS:
            key=os.environ[provider.upper()+"_API_KEY"].strip()
            if provider=="gemini":
                headers["x-goog-api-key"]=key
            else:
                headers["Authorization"]="Bearer "+key
        verb="POST" if body else "GET"
        conn.request(verb,path,json.dumps(body).encode() if body else None,headers)
        res=conn.getresponse()
        if res.status!=200 or (probe and provider in HOSTS):
            return res.status,{}
        data=res.read(1048577)
        if len(data)>1048576:
            return 502,{}
        return res.status,json.loads(data)
    finally:
        conn.close()


def invoke(provider,model,system,prompt,image=None,structured=False):
    mime="image/png" if image and image.startswith("iVBOR") else "image/jpeg"
    if provider=="gemini":
        parts=[{"text":prompt}]
        if image:
            parts.append({"inline_data":{"mime_type":mime,"data":image}})
        body={"system_instruction":{"parts":[{"text":system}]},"contents":[{"parts":parts}],
              "generationConfig":{"maxOutputTokens":MAX_OUT,"temperature":.2}}
        if structured:
            body["generationConfig"]["responseMimeType"]="application/json"
        status,data=request(provider,"/v1beta/models/"+model+":generateContent",body)
        if status!=200:
            return status,"",0
        answer=" ".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
        return status,answer,data.get("usageMetadata",{}).get("totalTokenCount",0)
    user={"role":"user","content":prompt}
    body={"model":model,"messages":[{"role":"system","content":system},user],"stream":False}
    if provider=="ollama":
        if image:
            user["images"]=[image]
        if structured:
            body["format"]="json"
        body.update(options={"num_predict":MAX_OUT,"temperature":.2,"num_ctx":4096})
        status,data=request(provider,"/api/chat",body)
        if status!=200:
            return status,"",0
        return status,data["message"]["content"],data.get("prompt_eval_count",0)+data.get("eval_count",0)
    if image:
        user["content"]=[{"type":"text","text":prompt},
                         {"type":"image_url","image_url":{"url":"data:"+mime+";base64,"+image}}]
    if structured:
        body["response_format"]={"type":"json_object"}
    body["max_completion_tokens" if provider=="groq" else "max_tokens"]=MAX_OUT
    if provider=="openrouter":
        body["provider"]={"max_price":{"prompt":0,"completion":0,"image":0,"request":0}}
    if provider=="groq":
        body["reasoning_effort"]="low"
    status,data=request(provider,CHAT[provider],body)
    if status!=200:
        return status,"",0
    return status,data["choices"][0]["message"]["content"],data.get("usage",{}).get("total_tokens",0)


class ModelRouter:
    def __init__(self,ledger=None):
        self.budget=Budget(ledger or ROOT/"server/.rexy-usage.json")
        self.configured=[p for p in HOSTS if os.getenv(p.upper()+"_API_KEY","").strip()]
        self.models={"openrouter":os.getenv("OPENROUTER_MODEL","openrouter/free").strip(),
                     "gemini":"gemini-3.1-flash-lite","groq":"openai/gpt-oss-20b",
                     "ollama":"",
                     "vision":os.getenv("OLLAMA_VISION_MODEL","gemma3:4b")}
        self.configured_tag=os.getenv("OLLAMA_MODEL","").strip()
        self.preference=""
        self.hardware=offline.hardware()
        self.items=[]
        self.source="templates"
        self.service="checking"
        self.log_path=None if ledger else ROOT/"docs/SOURCES.md"
        self.forced=os.getenv("LOCAL_ONLY","false").lower()=="true"
        self.policy=os.getenv("REXY_MODE","auto").lower()
        if self.policy not in MODES:
            self.policy="offline"
        self.private=False
        self.disabled=[]
        self.free=[]
        self.reachable=set()
        self.ready=set()
        self.failures={}
        self.reason=""
        self.last="rules"
        self.lock=asyncio.Lock()
        self.probe_lock=asyncio.Lock()
        self.logged=None
        self.checked=None

    @property
    def blocked(self):
        return self.forced or self.private or self.policy=="offline"

    def allowed(self,p):
        if self.blocked or p not in self.configured:
            return False
        if p=="openrouter":
            m=self.models[p]
            return m=="openrouter/free" or bool(re.fullmatch(r"[\w./-]+:free",m))
        return p in self.free

    @property
    def chain(self):
        return [p for p in HOSTS if self.allowed(p) and p in self.reachable and p not in self.failures]

    @property
    def mode(self):
        if self.chain:
            return "online"
        return "offline" if self.blocked else "local"

    def setup(self,options):
        if options.get("router_mode") in MODES:
            self.policy=options["router_mode"]
        tag=options.get("ollama_model","")
        self.preference=tag if isinstance(tag,str) and offline.TAG.fullmatch(tag) else ""
        self.private=options.get("local_only") is True
        self.disabled=options.get("disabled_agents",[])
        self.free=options.get("free_accounts",[])

    def local_status(self):
        choices=offline.recommendations(self.hardware)
        return dict(state=self.service,running=self.service=="running",models=self.items,
                    selected=self.models["ollama"],preference=self.preference,source=self.source,
                    hardware=self.hardware,recommended=choices[0],alternatives=choices[1:],
                    fallback="rules",interval_sec=60)

    async def check(self,local_only=False):
        async with self.probe_lock:
            async def ping(p):
                try:
                    status,data=await asyncio.to_thread(request,p,PROBES[p],None,True)
                    if status==200:
                        return offline.catalog(data) if p=="ollama" else True
                except ValueError:
                    if p=="ollama":
                        return "invalid_host_or_response"
                except Exception:
                    pass
                return None
            online=[] if local_only else [p for p in HOSTS if self.allowed(p)]
            found,*reach=await asyncio.gather(ping("ollama"),*(ping(p) for p in online))
            if isinstance(found,list):
                self.service,self.items="running",found
            else:
                self.service=found or ("stopped" if offline.cli_present() else "not_detected")
                self.items=[]
            self.ready={m["name"] for m in self.items if m["chat"]}
            self.models["ollama"],self.source=offline.choose(self.items,self.hardware,self.preference,self.configured_tag)
            if not local_only:
                self.reachable={p for p,ok in zip(online,reach) if ok and self.allowed(p)}
                self.failures.clear()
                self.checked=int(time.time())
            decision=(self.service,self.models["ollama"])
            if self.log_path and decision!=self.logged:
                await asyncio.to_thread(offline.record,self.log_path,self.local_status())
                self.logged=decision

    async def test_local(self):
        await self.check(local_only=True)
        if not self.models["ollama"]:
            return dict(ok=False,provider="rules",message="Local templates active. Start Ollama and select an installed chat model.")
        result=await self.complete("local_test","Answer in two words.","Reply with Rexy ready.",remote=False)
        if not result:
            return dict(ok=False,provider="rules",message=self.reason or "No local response. Using templates.")
        return dict(ok=True,provider="ollama",message=self.models["ollama"]+" replied · "+result[:120])

    async def monitor(self):
        clock=asyncio.get_running_loop().time
        delay=60
        while True:
            await asyncio.sleep(delay)
            start=clock()
            await self.check()
            delay=max(1,60-(clock()-start))

    def installed(self,m):
        return bool(m) and (m in self.ready or m+":latest" in self.ready)

    def status(self):
        def state(p):
            if p not in self.configured:
                return "No key"
            if self.blocked:
                return "Local only"
            if not self.allowed(p):
                return "Requires :free" if p=="openrouter" else "Confirm free tier"
            return self.failures.get(p) or ("Reachable" if p in self.reachable else "Unreachable")
        try:
            used=self.budget.charge("",0)
        except (OSError,ValueError,KeyError,TypeError):
            used=None
        return dict(active=self.mode,requested=self.policy,online=self.configured,available=self.chain,
                    offline=["rules"]+(["ollama"] if self.installed(self.models["ollama"]) else []),
                    keys={p:p in self.configured for p in HOSTS},provider_status={p:state(p) for p in HOSTS},checked=self.checked,last_provider=self.last,
                    vision_local=self.installed(self.models["vision"]),local_only=self.forced or self.private,
                    forced=self.forced,disabled_agents=self.disabled,free_accounts=self.free,reason=self.reason,
                    used=used,cap=self.budget.cap,rpm=self.budget.rpm,online_check="authenticated_probe",ollama=self.local_status())

    async def complete(self,agent,system,prompt,*,image=None,remote=True,structured=False):
        async with self.lock:
            self.reason=""
            self.last="rules"
            names=list(self.chain) if remote else []
            local_model=self.models["vision" if image else "ollama"]
            if self.installed(local_model):
                names.append("ollama")
            for p in names:
                if image and p=="groq":
                    continue
                model=local_model if p=="ollama" else self.models[p]
                if image and p=="openrouter":
                    model="openrouter/free"
                for attempt in range(3):
                    if p!="ollama" and not self.allowed(p):
                        break
                    # Reserve before transmission, including retries. Keep reservations on unknown outcomes.
                    reserve=len((system+prompt).encode())+MAX_OUT+160+(3072 if image else 0)
                    try:
                        ticket=self.budget.charge(agent,reserve)
                    except (OSError,ValueError,KeyError,TypeError):
                        ticket=0
                    if not ticket:
                        self.reason="Rate or daily token limit reached, or ledger unavailable"
                        return ""
                    try:
                        code,text,used=await asyncio.wait_for(
                            asyncio.to_thread(invoke,p,model,system,prompt,image,*([True] if structured else [])),timeout=43 if p=="ollama" else 5)
                        if code==200 and isinstance(text,str) and text.strip():
                            self.reason=""
                            if isinstance(used,int) and used>0:
                                self.budget.charge(agent,used,ticket)
                            if SECRET.search(text) or sensitive(text):
                                self.reason="Private model response filtered"
                                return ""
                            self.last=p
                            return text.strip()[:1200]
                        if code in (400,404) and p=="openrouter" and model!="openrouter/free":
                            model="openrouter/free"
                            continue
                    except Exception:
                        code=0
                    if p=="ollama" or code<500 and code!=429 or attempt==2:
                        break
                    await asyncio.sleep(.25*2**attempt)
                self.reason=f"{p} unavailable ({code or 'connection'})."
                if p in HOSTS:
                    self.failures[p]="Retry next check"
                else:
                    self.ready.discard(local_model)
                    self.ready.discard(local_model+":latest")
                    if local_model==self.models["ollama"]:
                        self.source="templates"
                        self.models["ollama"]=""
            return ""

    async def dispatch(self,agent,query,context):
        context["preferences"][agent.name]=agent.model_preference
        if agent.name in self.disabled:
            return AgentResult("This specialist is disabled. Enable it in Settings → Models.")
        result=await agent.run(query,context)
        if result.prompt:
            # Only public pack extracts or explicitly local prompts. Never attach profile or ledger data.
            remote=not (context.get("private") or context.get("local_only") or result.local)
            addition=await self.complete(agent.name,agent.system_prompt,result.prompt,remote=remote)
            context["models"].append(self.last)
            if addition and result.slot=="code":
                result.answer="I generated an example in Full Chat. No code was run."
                result.cards[0]["code"]=addition.strip().strip(chr(96)).removeprefix("python\n")
            elif addition and result.slot=="answer":
                result.answer=addition
            elif addition and result.slot=="definition" and not re.search(r"\d|₹|\$|https?://",addition):
                sentence=addition.splitlines()[0][:180].strip()
                if "cash flow" in sentence.casefold() and re.search(r"\bin\b|inflow|receiv",sentence,re.I) and re.search(r"\bout\b|outflow|paid",sentence,re.I):
                    result.answer=sentence.rstrip(".")+". "+result.answer.split(". ",1)[-1]
            result.trace.append(self.last)
        return result
