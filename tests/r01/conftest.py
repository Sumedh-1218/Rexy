import asyncio
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"server"),str(ROOT/"scripts")]


@pytest.fixture
def core(monkeypatch,tmp_path):
    from test_accuracy_suite import fixture
    for key in ("GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","OPENROUTER_API_KEY","GEMINI_API_KEY","GROQ_API_KEY"):
        monkeypatch.setenv(key,"")
    monkeypatch.setenv("AGENT_LOOP_MODE","llm_tools")
    monkeypatch.setenv("LOCAL_ONLY","true")
    monkeypatch.setenv("REXY_MODE","offline")
    value=fixture()
    value.router.budget.path=tmp_path/"usage.json"
    return value


@pytest.fixture
def ask(core):
    def run(q,*,manual=None,local=True):
        frames=[]
        async def emit(**event):
            frames.append(event)
        asyncio.run(core.turn(q,None,manual,emit,local))
        assert frames[-1]["type"]=="message"
        return frames[-1]
    return run
