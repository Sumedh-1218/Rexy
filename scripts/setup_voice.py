"""Explicit, resumable per-file installation. Never called by Start-Rexy."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
import venv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from app.voice.models import MODELS, DATA, interpreter

torch = ["torch==2.8.0", "transformers==4.56.2"]
packages = {
    "kokoro": [*torch, "kokoro==0.9.4", "misaki[en]==0.9.4"],
    "f5tts": [*torch, "torchaudio==2.8.0", "f5-tts==1.1.15", "audioop-lts==0.2.2"],
    "piper": ["piper-tts==1.3.0"],
}


def matches(file, expected):
    if not file.is_file():
        return False
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == expected


def setup(name):
    exe = interpreter(name)
    if not exe.exists():
        venv.create(exe.parents[1], with_pip=True)
    subprocess.run([exe, "-m", "pip", "--isolated", "install", "--index-url",
                    "https://pypi.org/simple", *packages.get(name, ["faster-whisper==1.2.1"])], check=True)
    repo, revision, files = MODELS[name]
    dest = DATA / name
    dest.mkdir(parents=True, exist_ok=True)
    for key, digest in files.items():
        path = dest / Path(key).name
        if matches(path, digest):
            continue
        print(f"Downloading {repo} / {key}", flush=True)
        tmp = path.with_suffix(path.suffix + ".part")
        try:
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{key}"
            with urllib.request.urlopen(url, timeout=180) as source, tmp.open("wb") as out:
                shutil.copyfileobj(source, out)
            if not matches(tmp, digest):
                raise ValueError(f"SHA-256 mismatch for {key}. Retry the download.")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    print(f"Loading {name} offline for a startup check...", flush=True)
    worker = Path(__file__).resolve().parents[1] / "server/app/voice/worker.py"
    result = subprocess.run([exe, "-I", worker, name], input=b"{}\n", capture_output=True, timeout=300)
    replies = [json.loads(line) for line in result.stdout.splitlines() if line.startswith(b"{")]
    if not replies or replies[-1].get("value") != "ready":
        detail = replies[-1].get("error") if replies else "process exited"
        raise RuntimeError(f"{name} could not load ({detail}). See docs/VOICE.md.")
    print(f"Verified {name} files. Restart Rexy.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="+", choices=list(MODELS))
    for model in parser.parse_args().models:
        setup(model)
