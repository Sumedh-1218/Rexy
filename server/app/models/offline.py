"""Loopback-only Ollama discovery and conservative sizing. No model downloads."""
import ctypes
import os
import re
import shutil
import sys
from pathlib import Path

GIB = 1024**3
TAG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_./-]{0,95}(?::[a-zA-Z0-9._-]{1,48})?")
FAMILIES = ("gemma3", "llama3.2", "qwen2.5", "gemma3n", "gemma2", "llama3.1", "qwen3", "phi3", "mistral")


def windows_gpus():
    import winreg
    key = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as display:
        for i in range(winreg.QueryInfoKey(display)[0]):
            sub = winreg.EnumKey(display, i)
            if not sub.isdigit():
                continue
            try:
                with winreg.OpenKey(display, sub) as device:
                    name = winreg.QueryValueEx(device, "DriverDesc")[0]
                    size = 0
                    for field in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                        try:
                            value = winreg.QueryValueEx(device, field)[0]
                            size = int.from_bytes(value, "little") if isinstance(value, bytes) else int(value)
                            if size > 0 and size != 0xffffffff:
                                break
                            size = 0
                        except (ValueError, TypeError, OSError):
                            continue
                    yield size, str(name)[:80]
            except OSError:
                continue


def hardware():
    ram = vram = 0
    gpu = ""
    try:
        if sys.platform == "win32":
            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                            ("physical", ctypes.c_uint64), ("rest", ctypes.c_uint64 * 6)]
            info = Memory()
            info.length = ctypes.sizeof(info)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
                ram = info.physical
            vram, gpu = max(windows_gpus(), default=(0, ""))
        else:
            ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
            for path in Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"):
                vram = max(vram, int(path.read_text()))
    except (ImportError, AttributeError, OSError, TypeError, ValueError):
        pass
    return dict(ram_gib=round(ram/GIB, 1) or None, vram_gib=round(vram/GIB, 1) or None, gpu=gpu)


def recommendations(hw):
    ram, vram = hw["ram_gib"] or 0, hw["vram_gib"] or 0
    if 0 < ram < 5 and vram < 2:
        return ["qwen2.5:0.5b", "gemma3:270m"]
    small = ["gemma3:1b", "llama3.2:1b", "qwen2.5:1.5b"]
    if ram >= 23 or (ram >= 11 and vram >= 5.5):
        return ["gemma3:4b", *small, "gemma3n:e2b"]
    return small


def catalog(data):
    """A tag can exist locally yet be a pointer to a remote model."""
    items = {}
    for row in data["models"]:
        name = row.get("name") or row.get("model")
        if not isinstance(name, str) or not TAG.fullmatch(name) or ".." in name:
            continue
        if row.get("remote_host") or row.get("remote_model") or "cloud" in name.lower():
            continue
        family = str((row.get("details") or {}).get("family", "")).lower()
        chat = not re.search("embed|bert|rerank|nomic|bge-|clip", name.lower()+" "+family)
        items[name] = dict(name=name, size=max(0, int(row.get("size") or 0)), chat=chat)
    return [items[name] for name in sorted(items)]


def choose(items, hw, preference, configured):
    candidates = {m["name"]: m for m in items if m["chat"]}
    for tag, source in ((preference, "settings"), (configured, "environment")):
        for name in (tag, tag+":latest"):
            if name in candidates:
                return name, source
    ram, vram = hw["ram_gib"] or 6, hw["vram_gib"] or 0
    budget = max(0.55, (ram-3)*0.55, vram*0.78)*GIB
    fits = [n for n,m in candidates.items() if m["size"] <= budget and n.split(":")[0] in FAMILIES]
    for tag in recommendations(hw):
        if tag in fits:
            return tag, "automatic"
    if fits:
        return min(fits, key=lambda n: (candidates[n]["size"], n)), "automatic"
    return "", "templates"


def cli_present():
    base = os.getenv("LOCALAPPDATA")
    try:
        return bool(shutil.which("ollama") or base and (Path(base)/"Programs/Ollama/ollama.exe").is_file())
    except OSError:
        return False


def record(path, info):
    """Append only when the decision changes. Preserve all pre-existing source notes."""
    hw = info["hardware"]
    line = ("- Step 10 | Ollama " + info["state"] + " | RAM " + str(hw["ram_gib"] or "unknown")
            + " GiB | VRAM " + str(hw["vram_gib"] or "unknown") + " GiB | Recommended "
            + info["recommended"] + " | Selected " + (info["selected"] or "local templates")
            + " | https://ollama.com/library").encode("ascii")
    try:
        path.parent.mkdir(exist_ok=True)
        with path.open("a+b") as file:
            file.seek(0)
            previous = [s for s in file.read().splitlines() if s.startswith(b"- Step 10 | Ollama ")]
            if not previous or previous[-1] != line:
                file.write(b"\n"+line+b"\n")
    except OSError:
        pass
