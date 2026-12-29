"""Use synthetic responses only. Never read .env or call an external service."""
import asyncio
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
from app.models import router
from verify import require


async def verify(folder):
    called=[]
    def fake(provider,path,body=None,probe=False):
        if probe:
            return 200,{"models":[{"name":"demo:local"}]}
        called.append(provider)
        if provider=="openrouter":
            return 429,{}
        if provider=="gemini":
            return 503,{}
        if provider=="groq":
            return 200,{"choices":[{"message":{"content":"ok"}}],"usage":{"total_tokens":38}}
        return 200,{"message":{"content":"local demo"},"eval_count":8,"prompt_eval_count":21}
    env={k.upper()+"_API_KEY":"synthetic" for k in router.HOSTS}
    env.update(OPENROUTER_MODEL="demo/demo:free",OLLAMA_MODEL="demo:local",REXY_MODE="auto",
               LOCAL_ONLY="false",RATE_LIMIT_PER_MIN_PER_AGENT="30",DAILY_TOKEN_CAP="200000")
    with patch.dict(os.environ,env),patch.object(router,"request",side_effect=fake):
        ledger=folder/"usage.json"
        model=router.ModelRouter(ledger)
        model.free=["gemini","groq"]
        await model.check()
        require(model.mode=="online","Expected online mode")
        result=await model.complete("research","demo","topic")
        require(result=="ok" and called==["openrouter"]*3+["gemini"]*3+["groq"],"Retry chain")
        model.policy="offline"
        require(await model.complete("coding","demo","topic")=="local demo" and called[-1]=="ollama","Offline")
        model.ready.clear()
        require(not await model.complete("coding","demo","topic"),"Rules fallback")
        model.policy="auto"
        model.models["openrouter"]="unsupported/paid"
        require(not model.allowed("openrouter"),"Paid model accepted")
        model.private=True
        require(not model.chain,"Local-only")
        model.private=False
        model.budget.rpm=1
        require(not await model.complete("research","demo","topic"),"Rate limit")
        new=router.ModelRouter(ledger)
        require(new.budget.charge("",0)>0,"Usage persistence")
        new.budget.cap=1
        require(not new.budget.charge("coding",8),"Daily cap")
        print("PASS  Simulated 429/5xx, provider rotation, offline fallback, privacy and limits")


if __name__=="__main__":
    with TemporaryDirectory() as d:
        asyncio.run(verify(Path(d)))
