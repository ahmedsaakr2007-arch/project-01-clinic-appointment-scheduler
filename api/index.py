"""Host adapter for the demo: WSGI in front of the app's own modules.

The application code is not modified. This file only translates a WSGI request
into the (query, body) call the app's route table already expects, and serves
the app's own web folder for everything else.
"""
from __future__ import annotations

import json
import mimetypes
import os
import shutil
import sys
import threading
from urllib.parse import parse_qs

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

os.environ.setdefault("APP_DB", "/tmp/app.db")

from logic.exceptions import ValidationError  # noqa: E402
from ui.api import build_routes              # noqa: E402
import app as _app_entry                      # noqa: E402

WEB_DIR = os.path.join(BASE, "web")

_lock = threading.Lock()
_routes = None

SEED_DB = os.path.join(BASE, "seed.db")


def _prepare_db():
    """Give the app a database before it asks for one.

    The demo ships a database built by the app's own seed script. Copying it into
    the writable path costs milliseconds, where seeding inside the first request
    costs tens of seconds on a cold serverless instance. The app still seeds
    itself when no bundled file is there, so nothing breaks without it.
    """
    target = os.environ.get("APP_DB") or "/tmp/app.db"
    if os.path.exists(target) or not os.path.exists(SEED_DB):
        return target
    folder = os.path.dirname(target)
    if folder:
        os.makedirs(folder, exist_ok=True)
    try:
        shutil.copyfile(SEED_DB, target)
    except OSError:
        pass
    return target


def _get_routes():
    global _routes
    with _lock:
        if _routes is None:
            _prepare_db()
            hub = _app_entry.get_hub()
            _routes = build_routes(hub)
    return _routes


def _send(start_response, status, payload, ctype):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    start_response(status, [("Content-Type", ctype), ("Content-Length", str(len(payload))),
                            ("Cache-Control", "no-store")])
    return [payload]


def _json_out(start_response, status, data):
    return _send(start_response, status, json.dumps(data, ensure_ascii=False),
                 "application/json; charset=utf-8")


def _original_path(environ):
    """The path the visitor asked for.

    Vercel's catch-all rewrite sends every request to /api/index, so PATH_INFO
    is the function path, not the visitor's. The rewrite carries the real path
    in the __p query parameter; the headers are a second source in case a
    rewrite ever drops it. Everything below dispatches on this, never on
    PATH_INFO.
    """
    params = parse_qs(environ.get("QUERY_STRING") or "", keep_blank_values=True)
    carried = params.pop("__p", None)
    environ["demo.params"] = params
    if carried:
        path = carried[0]
    else:
        path = (environ.get("HTTP_X_ORIGINAL_PATH")
                or environ.get("HTTP_X_FORWARDED_URI")
                or environ.get("REQUEST_URI")
                or environ.get("PATH_INFO")
                or "/")
    path = path.split("?", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    return path


def application(environ, start_response):
    path = _original_path(environ)
    method = (environ.get("REQUEST_METHOD") or "GET").upper()
    routes = _get_routes()
    if path.startswith("/api/"):
        handler = routes.get(path)
        if handler is None:
            return _json_out(start_response, "404 Not Found", {"error": "Unknown action"})
        query = {k: v[0] for k, v in (environ.get("demo.params") or {}).items()}
        body = {}
        if method == "POST":
            try:
                size = int(environ.get("CONTENT_LENGTH") or 0)
            except ValueError:
                size = 0
            raw = environ["wsgi.input"].read(size) if size else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                return _json_out(start_response, "400 Bad Request", {"error": "Bad request body"})
        try:
            with _lock:
                result = handler(query, body)
        except ValidationError as exc:
            return _json_out(start_response, "400 Bad Request",
                             {"error": str(exc), "rule": getattr(exc, "rule", "")})
        except Exception as exc:
            return _json_out(start_response, "500 Internal Server Error",
                             {"error": "Something went wrong: %s" % exc})
        return _json_out(start_response, "200 OK", result)
    if path in ("", "/"):
        path = "/index.html"
    full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
    if not full.startswith(WEB_DIR) or not os.path.isfile(full):
        return _send(start_response, "404 Not Found", "Not found", "text/plain; charset=utf-8")
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    with open(full, "rb") as fh:
        data = fh.read()
    return _send(start_response, "200 OK", data, ctype)
