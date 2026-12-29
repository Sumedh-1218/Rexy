"""Numeric monotonic offsets only. Never serialize text, prompts or arbitrary event dictionaries."""
from collections import deque
from datetime import datetime,timezone
from contextvars import ContextVar
import json
from math import ceil,isfinite
from pathlib import Path
import threading
import time

PATH=Path(__file__).resolve().parents[2]/"logs/voice_metrics.jsonl"
CLOCKS="obs partial endpoint stt decide route plan inference tool compose first_token tts_first audio_start barge_in feedback".split()
AGENTS=("finance","health","personal","comms","research","coding","vision","meta")
ERRORS=("interrupted","unavailable","verification","audio_drop","suspended","unaddressed","no_audio","cancelled")
CURRENT=ContextVar("turn_clock",default=None)
LOCK=threading.Lock()


def number(v,limit=600000):
    if type(v) in (float,int) and 0<=v<=limit and isfinite(v):
        return round(v,3)


class Clock:
    def __init__(self,obs=None):
        obs=obs if isinstance(obs,dict) else {}
        self.data={"t_"+k:None for k in CLOCKS}
        delay=number(obs.get("elapsed"),120000) or 0
        self.start=time.perf_counter()-delay/1000
        observed=datetime.fromtimestamp(time.time()-delay/1000,timezone.utc).isoformat(timespec="milliseconds")
        self.data.update(observed_at=observed,t_obs=0,t_endpoint=number(obs.get("endpoint"),delay),
                         t_partial=number(obs.get("partial"),delay),t_stt=delay if delay else None,
                         asr_confidence=number(obs.get("confidence"),1),audio_drops=int(number(obs.get("drops"),9999) or 0),
                         route_agent=None,route_confidence=None,grounded=None,error=None,barge_ms=None)
        self.done=False

    def mark(self,key):
        name="t_"+key
        if name in self.data and self.data[name] is None:
            self.data[name]=round((time.perf_counter()-self.start)*1000,2)

    def update(self,*,route_agent=None,route_confidence=None,grounded=None,error=None):
        if route_agent in AGENTS:
            self.data.update(route_agent=route_agent,route_confidence=number(route_confidence,1))
        if type(grounded)==bool:
            self.data["grounded"]=grounded
        if error in ERRORS:
            self.data["error"]=error

    def feedback(self,event,ms=None):
        if event=="barge_in":
            self.data["barge_ms"]=number(ms,60000)
            self.mark("barge_in")
            self.update(error="interrupted")
        elif event=="audio_start":
            self.mark("audio_start")
        elif event in ("audio_drop","suspended"):
            self.data["audio_drops"]+=1
            self.update(error=event)
        self.mark("feedback")

    def finish(self):
        if self.done:
            return
        self.done=True
        if self.data["audio_drops"] and not self.data["error"]:
            self.update(error="audio_drop")
        try:
            with LOCK:
                PATH.parent.mkdir(exist_ok=True)
                with PATH.open("a",encoding="ascii") as f:
                    f.write(json.dumps(self.data,separators=(",",":"),allow_nan=False)+"\n")
        except OSError:
            pass


def mark(key):
    clock=CURRENT.get()
    if clock:
        clock.mark(key)


def recent(limit=50):
    items=[]
    try:
        with LOCK, PATH.open("rb") as f:
            f.seek(max(0,f.seek(0,2)-max(1024*1024,limit*1024)))
            lines=deque(f,maxlen=limit)
        for line in lines:
            try:
                r=json.loads(line)
                if not isinstance(r,dict):
                    continue
                row={"t_"+k:number(r.get("t_"+k)) for k in CLOCKS}
                try:
                    row["observed_at"]=datetime.fromisoformat(r.get("observed_at","")).isoformat()
                except (TypeError,ValueError):
                    row["observed_at"]=None
                row.update(audio_drops=int(number(r.get("audio_drops")) or 0),barge_ms=number(r.get("barge_ms")),
                           asr_confidence=number(r.get("asr_confidence"),1),route_confidence=number(r.get("route_confidence"),1),
                           route_agent=r.get("route_agent") if r.get("route_agent") in AGENTS else None,
                           grounded=r.get("grounded") if type(r.get("grounded"))==bool else None,
                           error=r.get("error") if r.get("error") in ERRORS else None)
                items.append(row)
            except (ValueError,TypeError):
                continue
    except OSError:
        pass
    def percentile(values):
        values=sorted(values)
        return dict(n=len(values),**{"p"+str(n):round(values[ceil(len(values)*n/100)-1],1) if values else None for n in (50,95)})
    stats={}
    for name,stamp in (("first_token","t_first_token"),("first_audio","t_audio_start"),("stt_endpoint","t_stt"),
                       ("inference","t_inference"),("tts_first","t_tts_first")):
        samples=[]
        for r in items:
            start=r["t_endpoint"]
            if start is None:
                if name=="stt_endpoint":
                    continue
                start=0
            if r[stamp] is not None and r[stamp]>=start:
                samples.append(r[stamp]-start)
        stats[name]=percentile(samples)
    stats["barge_in"]=percentile(r["barge_ms"] for r in items if r["barge_ms"] is not None)
    return dict(items=items[::-1],stats=stats,audio_drops=sum(r["audio_drops"] for r in items),unit="ms")
