"""Default local connection for both native and container launches."""
from urllib.parse import quote, urlunsplit


def storage_url(env):
    if override := env.get("DATABASE_URL"):
        return override
    user = quote(env.get("POSTGRES_USER") or "rexy", safe="")
    database = quote(env.get("POSTGRES_DB") or "rexy", safe="")
    secret = quote(env.get("POSTGRES_PASSWORD") or "", safe="")
    return urlunsplit(("postgresql", f"{user}:{secret}@127.0.0.1:5432", "/"+database, "", ""))
