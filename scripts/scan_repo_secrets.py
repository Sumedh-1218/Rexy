"""Check index blobs and worktree versions without printing secret values."""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = {".venv","venv","logs","node_modules","dist","target","models","data",".rexy-private"}
BLOCK = re.compile(r"(?:\.env(?:\..*)?|(?:credentials|token|client_secret).*\.json|.*\.(?:key|pem|p12|pfx|sqlite.*|log|wav|ogg|mp3|webm|flac|m4a|pt|pth|ckpt|bin|onnx|gguf|safetensors|zip))$",re.I)
PATTERNS = {
    "embedded storage credential": rb"""(?i)\b(?:postgres(?:ql)?|rediss?)://[^:/\s@]*:[^\s/@]+@|(?im:^[ \t]*POSTGRES_PASSWORD[ \t]*[:=][ \t]*["']?(?!\$|["'#\s])[^\s"']+)""",
    "key material": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:sk-(?:or-v1-|proj-)?|AIza|gsk_|gh[pousr]_|github_pat_|GOCSPX-|ya29\.|AKIA)[a-zA-Z0-9_-]{16,}",
    "literal credential": rb"""(?i)\b[\w-]*(?:api[_-]?key|access_token|refresh_token|client_secret|private_key|vault_key|password|passwd|auth_token|secret_key|bearer)["']?\s*(?:[:=]|\s)\s*(?!self\.[a-z_]+[,)\s])["']?[a-z0-9._+=/-]{10,}""",
    "identifier": rb"(?i)(?:\b(?:aadhaar|phone|mobile|ssn|pan)\s*[:=]\s*['\"]?\+?[\d -]{9,16}\b|\b[A-Z]{5}[0-9]{4}[A-Z]\b|\b\d{3}-\d{2}-\d{4}\b)",
    "contact": rb"(?i)\b[A-Z0-9._%+-]+@(?!(?:example\.(?:org|com|net)|[\w.-]+\.test|[\w.-]+\.invalid)\b)[a-z0-9.-]+\.[a-z]{2,}\b",
}
CHECKS = [(reason,re.compile(pattern)) for reason,pattern in PATTERNS.items()]


def forbidden(path):
    parts = PurePosixPath(path.lower()).parts
    if not parts:
        return True
    if parts == ("assets","voice","readme.md") or path == ".env.example":
        return False
    return (any(v in PRIVATE and not (v=="models" and parts[:i+1]==("server","app","models"))
                for i,v in enumerate(parts)) or bool(BLOCK.fullmatch(parts[-1]))
            or parts[:2]==("assets","voice") or path.startswith("docs/") and path.endswith("_FILES.md")
            or parts[-1].startswith(".rexy-usage."))


def inspect(fp):
    prev=b""
    while chunk:=fp.read(131072):
        buf=prev+chunk
        for reason,pattern in CHECKS:
            if pattern.search(buf):
                return reason
        prev=buf[-1024:]


def scan(root,history=False):
    def git(*args):
        return subprocess.check_output(["git","--no-replace-objects","-C",str(root),*args],stderr=subprocess.DEVNULL)
    problems=set()
    def flag(reason,name):
        if reason:
            problems.add((name,reason))
    tracked=False
    if shutil.which("git"):
        try:
            tracked=Path(os.fsdecode(git("rev-parse","--show-toplevel").strip())).resolve()==root
        except subprocess.CalledProcessError:
            pass
    if not tracked and (root/".git").exists():
        raise RuntimeError("Cannot read Git index")
    if history and not tracked:
        print("FAIL  Full Git checkout required for --history.")
        return 1
    paths=set()
    if tracked:
        for item in git("ls-files","--stage","-z").split(b"\0"):
            if not item:
                continue
            meta,raw=item.split(b"\t",1)
            mode,oid,stage=meta.split()
            name=os.fsdecode(raw)
            paths.add(name)
            if forbidden(name):
                flag("private or generated path",name)
            elif mode not in (b"100644",b"100755") or stage!=b"0":
                flag("unsupported or unmerged index entry",name)
            else:
                with subprocess.Popen(["git","-C",str(root),"cat-file","blob",oid.decode("ascii")],
                                      stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                    flag(inspect(proc.stdout),name)
                    while proc.stdout.read(131072):
                        pass
                    if proc.wait():
                        raise RuntimeError("Cannot read staged object")
        paths.update(os.fsdecode(p) for p in git("ls-files","--others","--exclude-standard","-z").split(b"\0") if p)
    else:
        print("No Git index. Inspecting shareable source files only.")
        for parent,dirs,names in os.walk(root):
            rel=Path(parent).relative_to(root)
            dirs[:]=[d for d in dirs if d not in {".git","__pycache__",".pytest_cache","node_modules"}
                     and not forbidden((rel/d).as_posix()) and not (root/rel/d).is_symlink()]
            paths.update((rel/n).as_posix() for n in names if not forbidden((rel/n).as_posix()) and not n.endswith(".pyc"))
    for name in sorted(paths):
        p=root/name
        if forbidden(name):
            flag("private or generated path",name)
        elif p.is_symlink() or not p.resolve().is_relative_to(root):
            flag("unsafe link",name)
        elif p.is_file():
            with p.open("rb") as fp:
                flag(inspect(fp),name)
    if history:
        if git("rev-parse","--is-shallow-repository").strip() != b"false" or not git("ls-files","-z"):
            print("FAIL  Need full history and a populated index.")
            return 1
        history_scan(root,git,flag)
    for name,reason in sorted(problems):
        print("FAIL",reason,ascii(name))
    if problems:
        return 1
    print("PASS  Repository scan",len(paths),"paths", "(index + working tree)" if tracked else "(export)")
    return 0


def history_scan(root,git,flag):
    # Name checks include renamed/deleted files even if the blob is also at a safe path.
    changed=git("log","--all","HEAD","--root","-m","--no-renames","--no-ext-diff",
                "--name-only","--format=","-z")
    for raw in set(changed.split(b"\0")):
        if raw and forbidden(os.fsdecode(raw)):
            flag("historical private path",os.fsdecode(raw))
    # Use one process, streaming large objects in bounded blocks. Don't log contents.
    ids=git("rev-list","--objects","--no-object-names","--all","HEAD").splitlines()
    command=["git","--no-replace-objects","-C",str(root),"cat-file","--batch"]
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        for oid in ids:
            proc.stdin.write(oid+b"\n")
            proc.stdin.flush()
            header=proc.stdout.readline().split()
            if len(header)!=3 or header[0]!=oid:
                raise RuntimeError("Unreadable object")
            kind,remaining=header[1],int(header[2])
            start=kind in {b"commit",b"tag"}
            tail=b""
            while remaining:
                block=proc.stdout.read(min(remaining,131072))
                if not block:
                    raise RuntimeError("Truncated object")
                remaining-=len(block)
                if kind==b"tree":
                    continue
                buf=tail+block
                if start:
                    _,found,body=buf.partition(b"\n\n")
                    if not found:
                        tail=buf[-1:]
                        continue
                    start=False
                    buf=body
                for reason,pattern in CHECKS:
                    if pattern.search(buf):
                        flag("historical "+reason,oid[:12].decode("ascii"))
                tail=buf[-1024:]
            if proc.stdout.read(1)!=b"\n":
                raise RuntimeError("Bad frame")
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("History scan failed")
    print("Scanned",len(ids),"reachable objects across local refs and HEAD.")


if __name__=="__main__":
    try:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--history",action="store_true",help="require a full clone and inspect reachable Git history")
        sys.exit(scan(ROOT,parser.parse_args().history))
    except (OSError,RuntimeError,subprocess.SubprocessError):
        sys.exit("FAIL  Unreadable repository. Check Git, file permissions and retry.")
