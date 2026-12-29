"""R1 read-only vocabulary and the existing three approval-only demos."""
from contextvars import ContextVar
from pathlib import Path
import ctypes
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from ..memory.facts import SECRET, sensitive

ROOT=Path(__file__).resolve().parents[3]
AUTH=ContextVar("command_permit",default=None)
DEMOS={"squares.py":"values = [n * n for n in range(1, 6)]\nprint(values)",
       "total.py":"def total(values):\n    return sum(values)\n\nprint(total([3, 5, 8]))",
       "hello.py":'print("Hello from Rexy")'}
LEGACY={"python "+arg:arg for arg in ("--version",*DEMOS)}
DOCS=("README.md","docs/R0_R1.md","docs/CONFIGURATION.md")
READS={("python","--version"),("workspace","list"),*(("workspace","read",p) for p in DOCS)}
CAP=4096


class Command(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid",frozen=True)
    program:Literal["python","workspace"]
    args:list[str]=Field(min_length=1,max_length=2)
    cwd:Literal["."]="."
    timeout:int=Field(default=5,ge=1,le=10)
    profile:Literal["C0","reviewed-demo"]="C0"


def parse(query):
    q=query.lower().strip().rstrip("!?.")
    if q in {"python version","python --version","show python version","check python version"}:
        return Command(program="python",args=["--version"])
    if q in {"list workspace files","list workspace docs"}:
        return Command(program="workspace",args=["list"])
    for p in DOCS:
        if q=="read "+p.lower():
            return Command(program="workspace",args=["read",p])
    return None


def document(name):
    path=ROOT/name
    if name not in DOCS or path.resolve()!=path or not path.is_file():
        raise ValueError("Not a workspace document")
    with path.open("rb") as fp:
        return fp.read(CAP)


def job_for(process):
    # A fresh Job owns all descendants on Windows. The child waits for a
    # one-byte permit, so no task can start before assignment succeeds.
    from ctypes import wintypes as w
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.CreateJobObjectW.restype=w.HANDLE
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.TerminateJobObject.argtypes=[w.HANDLE,w.UINT]
    k.CloseHandle.argtypes=[w.HANDLE]
    handle=k.CreateJobObjectW(None,None)
    if not handle or not k.AssignProcessToJobObject(handle,w.HANDLE(int(process._handle))):
        if handle:
            k.CloseHandle(handle)
        raise OSError("Cannot isolate process")
    def cleanup():
        k.TerminateJobObject(handle,1)
        k.CloseHandle(handle)
    return cleanup


def run(command):
    valid=AUTH.get()
    if valid is None or not valid():
        raise PermissionError("No current audit permit")
    args=tuple(command.args)
    if command.profile=="C0":
        if (command.program,*args) not in READS:
            raise PermissionError("Command not in read policy")
    elif command.program!="python" or len(args)!=1 or args[0] not in LEGACY.values():
        raise PermissionError("Unknown demo")
    src="import sys\nif sys.stdin.buffer.read(1)!=b'1': raise SystemExit(1)\n"
    if args==("--version",):
        src+="print('Python',sys.version.split()[0])"
    elif args==("list",):
        src+="from pathlib import Path\nprint('\\n'.join(sorted(p.name for p in Path('.').iterdir())))"
    elif args[0]=="read":
        src+="from pathlib import Path\nsys.stdout.buffer.write(Path('document.txt').read_bytes())"
    else:
        src+=DEMOS[args[0]]
    env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ}
    with tempfile.TemporaryDirectory(prefix="rexy-jail-") as temp:
        folder=Path(temp).resolve()
        if args[0]=="read":
            (folder/"document.txt").write_bytes(document(args[1]))
        if args[0]=="list":
            for name in DOCS:
                if (ROOT/name).is_file():
                    (folder/Path(name).name).touch()
        if not valid():
            raise PermissionError("Stopped")
        proc=subprocess.Popen([sys.executable,"-I","-B","-S","-c",src],cwd=folder,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,shell=False,
            start_new_session=os.name!="nt",creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        def kill():
            if os.name=="nt":
                proc.kill()
            else:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
        output=bytearray()
        def collect():
            output.extend(proc.stdout.read(CAP+1))
        reader=threading.Thread(target=collect,daemon=True)
        try:
            if os.name=="nt":
                kill=job_for(proc)
            reader.start()
            if not valid():
                raise PermissionError("Stopped")
            proc.stdin.write(b"1")
            proc.stdin.close()
            end=time.monotonic()+command.timeout
            while proc.poll() is None:
                if not valid() or time.monotonic()>end:
                    raise TimeoutError("Command stopped")
                if len(output)>CAP:
                    raise ValueError("Output limit")
                time.sleep(.015)
        finally:
            kill()
            proc.wait(timeout=2)
            if reader.ident:
                reader.join(1)
            proc.stdout.close()
            if not proc.stdin.closed:
                proc.stdin.close()
        if proc.returncode or len(output)>CAP or not valid():
            raise ValueError("Command failed or stopped")
        text=output.decode("utf8","replace").strip()
        text=re.sub(r"[\x00-\x09\x0b-\x1f\x7f\u202a-\u202e]"," ",text)
        return "\n".join("[redacted]" if SECRET.search(s) or sensitive(s) or "://" in s or "@" in s
                         else s for s in text.splitlines())


def sandbox_exec(cmd=None,cwd=".",timeout_s=10,**params):
    # Older previews contain an opaque ID. Never split or interpret it as a shell line.
    if cmd is not None:
        if cmd not in LEGACY or params:
            raise ValueError("Unrecognized demo")
        return run(Command(program="python",args=[LEGACY[cmd]],cwd=cwd,timeout=timeout_s,profile="reviewed-demo"))
    return run(Command(cwd=cwd,**params))
