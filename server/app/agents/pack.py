"""Small local knowledge index. Return evidence with every passage."""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]/"knowledge"


@lru_cache(maxsize=8)
def pack(agent):
    return json.loads((ROOT/agent/"pack.json").read_text(encoding="utf8"))


def lookup(agent,query,limit=1,default=True):
    words=set(re.findall(r"\w+",query.lower()))
    def score(row):
        return len(words.intersection(row["tags"].lower().split()))
    items=sorted(pack(agent),key=score,reverse=True)
    return [r for r in items if default or score(r)][:limit]


def cite(row):
    return {"title":row["title"],"url":row["url"],"source":"Local guide"}

