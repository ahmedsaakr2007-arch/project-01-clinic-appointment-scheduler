"""Who is asking.

A visitor's own records carry their visitor id in `owner`. Rows with an empty
owner are the demo's fictional data and are the same for everyone. The web host
sets the id at the start of each request from a signed cookie; everything the
data tier reads is filtered through `current()`.
"""

from __future__ import annotations

import threading

_local = threading.local()


def set_visitor(visitor_id: str | None) -> None:
    _local.vid = visitor_id or ""


def current() -> str:
    return getattr(_local, "vid", "")


def clear() -> None:
    _local.vid = ""
