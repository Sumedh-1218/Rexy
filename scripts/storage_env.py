"""Explicit local migration for stock Compose. Never change a PostgreSQL role or volume."""
import argparse
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("DATABASE_URL", "POSTGRES_USER", "POSTGRES_DB", "POSTGRES_PASSWORD")


def prepare(root, new=False):
    file = root / ".env"
    if file.is_symlink() or file.exists() == new:
        raise ValueError
    src = (root / ".env.example" if new else file).read_bytes()
    if not new and file.stat().st_nlink != 1:
        raise ValueError
    text = src.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    fields = {}
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip().removeprefix("export ").strip()
        if key.upper() not in FIELDS:
            continue
        if key in fields or not line.startswith(key + "=") or key not in FIELDS:
            raise ValueError
        fields[key] = i
    def current(key):
        return lines[fields[key]].split("=",1)[1].strip() if key in fields else ""
    def put(key, value):
        item = key + "=" + value + nl
        if key in fields:
            lines[fields[key]] = item
        else:
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += nl
            lines.append(item)

    db, user = current("POSTGRES_DB") or "rexy", current("POSTGRES_USER") or "rexy"
    if not all(re.fullmatch("[a-z_][a-z0-9_]{0,62}", n) for n in (db, user)):
        raise ValueError
    secret = current("POSTGRES_PASSWORD")
    if raw := current("DATABASE_URL"):
        uri = urlsplit(raw)
        if (uri.scheme not in {"postgres", "postgresql"} or uri.hostname not in {"127.0.0.1","localhost"}
                or uri.port not in (None,5432) or uri.username != user or uri.path != "/" + db
                or uri.query or uri.fragment or any(c.isspace() for c in raw)):
            raise ValueError
        previous = unquote(uri.password or "")
        if secret and previous and secret != previous:
            raise ValueError
        secret = secret or previous
        put("DATABASE_URL", "")
    if new and not secret:
        secret = secrets.token_urlsafe(32)
    if not re.fullmatch(r"[A-Za-z0-9._~-]{1,256}", secret):
        raise ValueError
    for key, value in (("POSTGRES_USER", user), ("POSTGRES_DB", db), ("POSTGRES_PASSWORD", secret)):
        if current(key) != value:
            put(key, value)
    updated = "".join(lines).encode("utf8")
    if updated != src or new:
        tmp = root / (".env.stage-" + secrets.token_hex(8))
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            try:
                stream.write(updated)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            if new:
                os.link(tmp, file)
            elif not file.is_symlink() and file.read_bytes() == src:
                os.replace(tmp, file)
            else:
                raise ValueError
        finally:
            tmp.unlink(missing_ok=True)
    return len(secret) < 24


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--new", action="store_true", help="new checkout with no .env or previous volume")
    mode.add_argument("--upgrade", action="store_true", help="normalize existing stock local settings")
    args = parser.parse_args()
    try:
        if prepare(ROOT, args.new):
            print("WARNING  Rotate the old database password using the local console. See docs/R1_1.md.")
    except (OSError, ValueError):
        sys.exit("STOP  Check .env and the selected mode. Custom storage needs manual setup in docs/R1_1.md.")
    print("READY  Local storage settings. No database changes.")


if __name__ == "__main__":
    main()
