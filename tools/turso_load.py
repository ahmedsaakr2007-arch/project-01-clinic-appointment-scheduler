"""Load a local SQLite file into the app's Turso database.

Usage: TURSO_DATABASE_URL=... TURSO_AUTH_TOKEN=... python3 tools/turso_load.py seed.db

Schema is replayed before rows, and every batch turns foreign-key enforcement
off for itself: the local dump writes rows in sqlite_master order, which SQLite
allows because it defaults to foreign_keys=OFF, while Turso defaults to ON.
"""
from __future__ import annotations

import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import store  # noqa: E402

BATCH = 150
SKIP = ("BEGIN", "COMMIT", "ROLLBACK", "PRAGMA")


def statements_for(path: str) -> list[str]:
    src = sqlite3.connect(path)
    raw = [s.strip() for s in src.iterdump()]
    raw = [s for s in raw if s and not s.upper().startswith(SKIP)]
    schema = [s for s in raw if s.upper().startswith(("CREATE TABLE", "CREATE INDEX", "CREATE UNIQUE INDEX",
                                                      "CREATE TRIGGER", "CREATE VIEW"))]
    rows = [s for s in raw if s not in schema]
    return schema + rows


def main() -> int:
    if not store.enabled():
        print("TURSO_DATABASE_URL and TURSO_AUTH_TOKEN must be set", file=sys.stderr)
        return 2
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "seed.db")
    conn = store.connect()
    existing = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
    if existing:
        store._run([{"type": "execute", "stmt": {"sql": "PRAGMA foreign_keys = OFF"}}]
                   + [{"type": "execute", "stmt": {"sql": f'DROP TABLE IF EXISTS "{t}"'}} for t in existing])
        print("dropped:", ", ".join(existing))
    stmts = statements_for(path)
    for i in range(0, len(stmts), BATCH):
        batch = stmts[i:i + BATCH]
        reqs = [{"type": "execute", "stmt": {"sql": "PRAGMA foreign_keys = OFF"}}]
        reqs += [{"type": "execute", "stmt": {"sql": s}} for s in batch]
        store._run(reqs)
    print(f"replayed {len(stmts)} statements from {os.path.basename(path)}")
    total = 0
    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
        name = row[0]
        if name.startswith("sqlite_"):
            continue
        n = conn.execute("SELECT COUNT(*) FROM " + name).fetchone()[0]
        total += n
        print(f"  {name}: {n}")
    print(f"  total rows: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
