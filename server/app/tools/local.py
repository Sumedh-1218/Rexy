"""Bounded, read-only tools for the single-owner desktop."""
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import io
import re
from urllib.parse import quote_plus

from ..agents.pack import ROOT
from .commands import DEMOS as EXAMPLES, sandbox_exec
from .public import weather_get, food_lookup, web_search, fetch_page
from ..memory.facts import SECRET, sensitive


def csv_parse(file_path="",table="finance",*,text=None):
    if table not in ("finance","finance_transactions"):
        raise ValueError
    if text is None:
        folder=ROOT/"finance"
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}\.csv",file_path):
            raise ValueError
        f=(folder/file_path).resolve()
        if f.parent!=folder.resolve() or f.stat().st_size>131072:
            raise ValueError
        text=f.read_text(encoding="utf-8-sig")
    if len(text.encode())>131072:
        raise ValueError
    reader=csv.DictReader(io.StringIO(text.lstrip("\ufeff")),strict=True)
    rows=[]
    for row in reader:
        if len(rows)>=500 or None in row:
            raise ValueError
        try:
            amount=Decimal(row["amount"].strip().replace(",",""))
            day=date.fromisoformat(row["date"].strip())
            category=(row.get("category") or "Other").strip()[:48]
        except (InvalidOperation,KeyError,AttributeError) as exc:
            raise ValueError from exc
        if not amount.is_finite() or abs(amount)>=10**10 or amount.as_tuple().exponent < -2:
            raise ValueError
        if SECRET.search(category) or sensitive(category):
            category="Private"
        rows.append(dict(date=day.isoformat(),category=category,amount=amount))
    if not rows:
        raise ValueError
    return rows


def thread_summarize(text):
    sentences=re.split(r"(?<=[.!?])\s+|\n+",text)
    return " ".join(dict.fromkeys(s.strip() for s in sentences if s.strip()))[:280]


def draft_reply(body):
    return {"draft":body.strip()[:300],"sent":False}


def maps_lookup(query):
    return "https://www.google.com/maps/search/?api=1&query="+quote_plus(query[:120])


def sandbox_fs(path=""):
    if path=="":
        return list(EXAMPLES)
    if path not in EXAMPLES:
        raise ValueError
    return EXAMPLES[path]


def git_info():
    head=ROOT.parent/".git/HEAD"
    if head.is_file() and not head.is_symlink() and head.stat().st_size<256:
        data=head.read_text(encoding="ascii",errors="replace").strip()
        if data.startswith("ref: refs/heads/"):
            return "Current branch · "+data[16:][:64]
        return "Detached HEAD"
    return "No Git checkout detected in this Rexy folder."


READ={f.__name__:f for f in (csv_parse,thread_summarize,draft_reply,
                             weather_get,maps_lookup,food_lookup,web_search,fetch_page,sandbox_fs,git_info)}
