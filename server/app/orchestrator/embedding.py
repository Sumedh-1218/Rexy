"""A local encoder with a separate, deterministic lexical index when weights are absent."""
import hashlib
import math
import os
from pathlib import Path
import re
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[3]
ALIASES = {
    "cashflow": "cash flow money inflow outflow",
    "dining": "dine dining restaurant restaurants eating takeaway takeout meals",
    "cap": "limit ceiling allowance maximum cap spending",
    "goal": "ambition goal goals target aim",
    "prefer": "like likes prefer favorite favourite preferences preference",
    "coding": "program programming debug debugging compiler code coding",
    "schedule": "schedule meetings meeting calendar appointments agenda",
    "email": "mail mails inbox email emails messages",
    "health": "health exercise workout fitness workouts",
}
WORDS = {word:base for base,group in ALIASES.items() for word in group.split()}
STOP = set("a an about am and are can could do did for from get have how i in is it last me my of on please rexy should that the this to was we what when with you your".split())


def terms(text):
    return [WORDS.get(w, w) for w in re.findall(r"\w+", text.casefold()) if w not in STOP]


def lexical(text):
    values = [0.] * 384
    for term in terms(text):
        digest = hashlib.blake2b(term.encode(), digest_size=4).digest()
        values[int.from_bytes(digest[:2], "little") % 384] += 1 if digest[2] & 1 else -1
    length = math.sqrt(sum(n*n for n in values))
    if not length:
        values[0] = 1
    return [round(n/(length or 1), 7) for n in values]


def cosine(a,b):
    return sum(x*y for x,y in zip(a,b))


class Encoder:
    def __init__(self):
        self.model = None
        self.version = "lexical-v1"

    def load(self):
        folder = ROOT / "data/embeddinggemma-300m"
        if not folder.is_dir():
            return
        os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TRANSFORMERS_OFFLINE="1")
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(str(folder), device="cpu", local_files_only=True,
                                        trust_remote_code=False, truncate_dim=384)
            self.model = model
            self.version = "embeddinggemma-300m-384"
            self.encode("local readiness test")
        except Exception:
            self.fallback()

    def fallback(self):
        self.model = None
        self.version = "lexical-v1"
        self.description.cache_clear()

    def encode(self, text, query=False):
        if self.model is not None:
            try:
                fn = self.model.encode_query if query else self.model.encode_document
                v = fn(text, normalize_embeddings=True, show_progress_bar=False).tolist()
                if len(v) == 384 and all(math.isfinite(x) for x in v):
                    return v
            except Exception:
                pass
            self.fallback()
        return lexical(text)

    @lru_cache(maxsize=16)
    def description(self, text):
        return self.encode(text)

