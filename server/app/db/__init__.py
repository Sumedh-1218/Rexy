"""Transactional schema installation and first-run sample data."""
import csv
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).parent
TABLES = {
    "finance": "finance_transactions", "health": "health_metrics",
    "tasks": "tasks", "contacts": "contacts", "meetings": "meetings",
    "journal": "journal_entries",
}


def seed(conn,only=None):
    for source, name in TABLES.items():
        if only and source!=only:
            continue
        table = sql.Identifier(name)
        if conn.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(table)).fetchone():
            continue
        with (ROOT / "seed" / f"{source}_sample.csv").open(encoding="utf8", newline="") as f:
            reader = csv.reader(f)
            columns = [sql.Identifier(k) for k in next(reader)]
            query = sql.SQL("INSERT INTO {} (user_id,{}) VALUES (1,{})").format(
                table, sql.SQL(",").join(columns),
                sql.SQL(",").join(sql.Placeholder() for _ in columns))
            for row in reader:
                conn.execute(query, [value or None for value in row])


def postgres_ready(url):
    with psycopg.connect(url, connect_timeout=2, options="-c statement_timeout=6000") as conn:
        conn.execute("SELECT pg_advisory_xact_lock(779301)")
        conn.execute("CREATE TABLE IF NOT EXISTS rexy_migrations (version TEXT PRIMARY KEY)")
        if not conn.execute("SELECT 1 FROM rexy_migrations WHERE version='0001'").fetchone():
            ddl = (ROOT / "migrations/0001_init.sql").read_text(encoding="utf8")
            conn.execute(ddl)
            conn.execute("SELECT setval('users_id_seq', (SELECT MAX(id) FROM users))")
            seed(conn)
            conn.execute("INSERT INTO rexy_migrations VALUES ('0001')")
        if not conn.execute("SELECT 1 FROM rexy_migrations WHERE version='0002'").fetchone():
            conn.execute((ROOT / "migrations/0002_core.sql").read_text(encoding="utf8"))
            conn.execute("INSERT INTO rexy_migrations VALUES ('0002')")
        if not conn.execute("SELECT 1 FROM rexy_migrations WHERE version='0003_finance_seed'").fetchone():
            seed(conn,only="finance")
            conn.execute("INSERT INTO rexy_migrations VALUES ('0003_finance_seed')")
        if not conn.execute("SELECT 1 FROM rexy_migrations WHERE version='0004_actions'").fetchone():
            conn.execute((ROOT / "migrations/0004_actions.sql").read_text(encoding="utf8"))
            conn.execute("INSERT INTO rexy_migrations VALUES ('0004_actions')")
        conn.execute("SELECT embedding::vector FROM episodes LIMIT 0")
        return True
