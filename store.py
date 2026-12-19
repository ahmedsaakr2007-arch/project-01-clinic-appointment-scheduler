"""Turso (libSQL over HTTPS) adapter that looks like the sqlite3 module.

The apps keep their SQL and their `sqlite3` call sites. When TURSO_DATABASE_URL
and TURSO_AUTH_TOKEN are set, `connect()` returns a connection that speaks the
Turso HTTP pipeline instead of reading a local file. Unset, nothing changes:
local SQLite, same code path as the desktop build.

The token is read from the environment only. It never reaches the browser and
never enters the repository.
"""

from __future__ import annotations

import base64
import http.client
import json
import os
import re
import sqlite3
import ssl
import threading
from urllib.parse import urlparse

_LOCK = threading.Lock()
_CONN: "http.client.HTTPSConnection | None" = None
_HOST = ""
_TOKEN = ""
_TIMEOUT = 25


def enabled() -> bool:
    """True when a Turso database is configured for this process."""
    return bool(os.environ.get("TURSO_DATABASE_URL") and os.environ.get("TURSO_AUTH_TOKEN"))


def _endpoint() -> tuple[str, str]:
    url = os.environ.get("TURSO_DATABASE_URL", "")
    token = os.environ.get("TURSO_AUTH_TOKEN", "")
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path
    host = host.replace("libsql://", "").replace("https://", "").replace("http://", "").strip("/")
    if not host:
        raise sqlite3.OperationalError("TURSO_DATABASE_URL is not a usable URL")
    return host, token


def _http() -> http.client.HTTPSConnection:
    global _CONN, _HOST, _TOKEN
    host, token = _endpoint()
    if _CONN is None or host != _HOST or token != _TOKEN:
        if _CONN is not None:
            try:
                _CONN.close()
            except Exception:
                pass
        _CONN = http.client.HTTPSConnection(host, timeout=_TIMEOUT, context=ssl.create_default_context())
        _HOST, _TOKEN = host, token
    return _CONN


def _drop_http() -> None:
    global _CONN
    if _CONN is not None:
        try:
            _CONN.close()
        except Exception:
            pass
    _CONN = None


def _arg(value) -> dict:
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "integer", "value": "1" if value else "0"}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {"type": "float", "value": repr(value)}
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"type": "blob", "value": base64.b64encode(bytes(value)).decode("ascii")}
    return {"type": "text", "value": str(value)}


def _cell(cell):
    kind = cell.get("type")
    raw = cell.get("value")
    if kind == "null":
        return None
    if kind == "integer":
        return int(raw)
    if kind == "float":
        return float(raw)
    if kind == "blob":
        return base64.b64decode(raw or "")
    return raw


class Row:
    """The parts of sqlite3.Row the apps use: row['col'], row[0], keys(), dict()."""

    __slots__ = ("_cols", "_vals", "_idx")

    def __init__(self, cols: list[str], vals: list):
        self._cols = cols
        self._vals = vals
        self._idx = {name: i for i, name in enumerate(cols)}

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._vals[key]
        return self._vals[self._idx[key]]

    def __iter__(self):
        return iter(self._vals)

    def __len__(self):
        return len(self._vals)

    def __contains__(self, key):
        return key in self._idx

    def keys(self) -> list[str]:
        return list(self._cols)

    def items(self):
        return [(c, v) for c, v in zip(self._cols, self._vals)]

    def __repr__(self) -> str:
        return "Row(" + ", ".join(f"{c}={v!r}" for c, v in zip(self._cols, self._vals)) + ")"


class Cursor:
    def __init__(self, cols: list[str], rows: list[list], lastrowid, rowcount: int):
        self._cols = cols
        self._rows = [Row(cols, r) for r in rows]
        self.lastrowid = lastrowid
        self.rowcount = rowcount
        self._pos = 0

    def fetchone(self):
        if self._pos >= len(self._rows):
            return None
        row = self._rows[self._pos]
        self._pos += 1
        return row

    def fetchall(self):
        rest = self._rows[self._pos:]
        self._pos = len(self._rows)
        return rest

    def __iter__(self):
        return iter(self.fetchall())


_SKIP_PRAGMAS = re.compile(r"^\s*PRAGMA\s+(foreign_keys|journal_mode|synchronous|wal_autocheckpoint)\b", re.I)


def split_statements(script: str) -> list[str]:
    """Split a SQL script on top-level semicolons (no string literals hold ';' here)."""
    out, buf, quote = [], [], None
    for ch in script:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def _run(stmts: list[dict]) -> list[dict]:
    """One HTTP round trip for a list of pipeline requests."""
    payload = json.dumps({"requests": stmts + [{"type": "close"}]})
    body = None
    for attempt in (1, 2):
        with _LOCK:
            conn = _http()
            try:
                conn.request(
                    "POST",
                    "/v2/pipeline",
                    payload,
                    {"Authorization": "Bearer " + _TOKEN, "Content-Type": "application/json"},
                )
                resp = conn.getresponse()
                raw = resp.read()
                if resp.status != 200:
                    raise sqlite3.OperationalError(
                        f"Turso HTTP {resp.status}: {raw[:200].decode('utf-8', 'replace')}"
                    )
                body = json.loads(raw)
                break
            except (http.client.HTTPException, OSError, ValueError) as exc:
                _drop_http()
                if attempt == 2:
                    raise sqlite3.OperationalError(f"Turso unreachable: {exc}") from exc
    results = body.get("results", [])
    out = []
    for item in results:
        if item.get("type") == "error":
            raise sqlite3.OperationalError(item.get("error", {}).get("message", "Turso error"))
        resp = item.get("response", {})
        out.append(resp)
    return out


class Connection:
    """A sqlite3.Connection-shaped view of one Turso database."""

    def __init__(self):
        self.row_factory = Row

    def execute(self, sql: str, params=()):
        stmt = {"sql": sql}
        if params:
            stmt["args"] = [_arg(p) for p in params]
        res = _run([{"type": "execute", "stmt": stmt}])[0].get("result", {})
        cols = [c["name"] for c in res.get("cols", [])]
        rows = [[_cell(c) for c in r] for r in res.get("rows", [])]
        lastrowid = res.get("last_insert_rowid")
        return Cursor(cols, rows, int(lastrowid) if lastrowid is not None else None,
                      int(res.get("affected_row_count") or 0))

    def execute_many(self, sql: str, seq):
        """Run the same statement for each parameter tuple, one round trip."""
        reqs = []
        for params in seq:
            stmt = {"sql": sql}
            if params:
                stmt["args"] = [_arg(p) for p in params]
            reqs.append({"type": "execute", "stmt": stmt})
        if reqs:
            _run(reqs)
        return None

    def executescript(self, script: str) -> None:
        stmts = [s for s in split_statements(script) if not _SKIP_PRAGMAS.match(s)]
        for i in range(0, len(stmts), 40):
            _run([{"type": "execute", "stmt": {"sql": s}} for s in stmts[i:i + 40]])

    def commit(self) -> None:
        """Autocommit: every statement above is already durable when it returns."""

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        _drop_http()

    def cursor(self):
        return self


def connect(*_args, **_kwargs) -> Connection:
    """Drop-in for sqlite3.connect() when Turso is configured."""
    return Connection()
