import asyncio
import os
import subprocess
from unittest.mock import patch
import pytest
from cryptography.fernet import Fernet
from app.security.vault import Vault
from app.tools import commands
from app.tools.registry import Tool
from fastapi import HTTPException
from scan_repo_secrets import scan,forbidden


class Ring:
    def __init__(self):
        self.data={}
    def set_password(self,s,u,k):
        self.data[s,u]=k
    def get_password(self,s,u):
        return self.data.get((s,u))


def test_native_vault(tmp_path,monkeypatch):
    monkeypatch.delenv("REXY_VAULT_KEY",raising=False)
    keys=Ring()
    secret=os.urandom(32).hex()
    v=Vault(tmp_path,keys=keys)
    if os.name=="nt":
        assert v.windows and v.path.suffix==".dpapi"
    v.prepare()
    v.write({"access":secret})
    assert secret.encode() not in v.path.read_bytes()
    assert Vault(tmp_path,keys=keys).read()=={"access":secret}
    v.write({})
    assert not v.read()


@pytest.mark.parametrize("osname",["darwin","linux"])
def test_unix_store(tmp_path,monkeypatch,osname):
    monkeypatch.delenv("REXY_VAULT_KEY",raising=False)
    v=Vault(tmp_path)
    v.windows=False
    ring=Ring()
    with patch("app.security.vault.system_keys",return_value=ring),patch("sys.platform",osname):
        v.write({"a":"fixture"})
        assert v.read()=={"a":"fixture"}
        ring.data.clear()
        with pytest.raises(OSError):
            v.read()
        with pytest.raises(OSError):
            v.write({"a":"changed"})


def test_fallback_and_tamper(tmp_path,monkeypatch):
    monkeypatch.setenv("REXY_VAULT_KEY",Fernet.generate_key().decode())
    v=Vault(tmp_path)
    v.windows=False
    with pytest.warns(RuntimeWarning):
        v.write({"k":"test secret"})
        assert v.read()=={"k":"test secret"}
        assert b"test secret" not in v.path.read_bytes()
        v.path.write_bytes(v.path.read_bytes()[:-8])
        with pytest.raises(OSError):
            v.read()


@pytest.mark.parametrize("name",[".env",".env.local","sub/.env","assets/voice/me.wav","clip.WAV","models/index",
    "server/.venv/params","client/node_modules/file","foo/bar.onnx","credentials.local.json",
    "docs/OLD_FILES.md","api.key","one.sqlite-wal","bin/secret.pem","d/token123.json","logs/search.log"])
def test_private_paths(name):
    assert forbidden(name)
    assert not forbidden("server/app/models/router.py")
    assert not forbidden(".env.example")


def test_git_index_and_worktree(tmp_path,capsys):
    import shutil
    if not shutil.which("git"):
        pytest.skip("Git not installed")
    def git(*args):
        subprocess.run(["git",*args],cwd=tmp_path,check=True,capture_output=True)
    git("init","-q")
    path=tmp_path/"safe.py"
    path.write_text("api_key = '"+("q"*32)+"'")
    git("add","safe.py")
    path.write_text("valid")
    assert scan(tmp_path)==1
    git("add","safe.py")
    assert scan(tmp_path)==0
    path.write_text("contact@"+"mail."+"org")
    assert scan(tmp_path)==1
    path.write_text("valid")
    (tmp_path/".env").write_text("")
    git("add","-f",".env")
    assert scan(tmp_path)==1
    assert "q"*32 not in capsys.readouterr().out


def test_process_ledger_and_boundary(ask,core):
    seen=[]
    real=subprocess.Popen
    def start(*a,**kw):
        seen.append(core.store.audit[0]["approval_status"])
        assert kw["shell"] is False and not set(kw["env"])-{"SYSTEMROOT","WINDIR"}
        return real(*a,**kw)
    with patch.object(commands.subprocess,"Popen",side_effect=start):
        result=ask("python --version")
    assert "Python 3." in result["cards"][0]["code"] and result["tainted"] and seen==["executing"]
    assert core.store.audit[0]["approval_status"]=="completed"
    assert "README.md" in ask("List workspace files")["cards"][0]["code"]
    assert not ask("read README.md")["approval_ids"]
    assert commands.parse("read ../.env") is None
    with pytest.raises(PermissionError):
        commands.sandbox_exec(program="python",args=["--version"])
    with pytest.raises(HTTPException):
        Tool("unknown").call({})


def test_demo_remains_gated_and_kill(ask,core):
    r=ask("run python hello.py")
    uid=r["approval_ids"][0]
    assert core.gate.queue[uid]["state"]=="pending"
    rec=asyncio.run(core.gate.decide(uid,{"decision":"approve"}))
    assert rec["approval_status"]=="approved" and "Hello from Rexy" in rec["output"]
    second=ask("run python squares.py")["approval_ids"][0]
    asyncio.run(core.gate.expire(True))
    with pytest.raises(HTTPException):
        asyncio.run(core.gate.decide(second,{"decision":"approve"}))


def test_cancellation_kills_process(tmp_path):
    import sys,time
    token=commands.AUTH.set(lambda:True)
    original=subprocess.Popen
    child=[]
    def sleeping(*a,**kw):
        p=original([sys.executable,"-I","-c","import time;time.sleep(10)"],**kw)
        child.append(p)
        return p
    try:
        start=time.monotonic()
        with patch.object(commands.subprocess,"Popen",side_effect=sleeping),pytest.raises(TimeoutError):
            commands.run(commands.Command(program="python",args=["--version"],timeout=1))
        assert time.monotonic()-start<4 and child[0].poll() is not None
    finally:
        commands.AUTH.reset(token)


@pytest.mark.parametrize("program,args",[("workspace",["read","../.env"]),("workspace",["read","C:/Users"]),
    ("python",["-c","anything"]),("python",["-m","pip"]),("workspace",["read","assets/voice/reference.wav"])])
def test_denied_programs(program,args):
    token=commands.AUTH.set(lambda:True)
    try:
        with pytest.raises(PermissionError):
            commands.run(commands.Command(program=program,args=args))
    finally:
        commands.AUTH.reset(token)
