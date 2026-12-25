"""Tiny web server (standard library only): static files plus a JSON API.

The UI tier is a single-page web app in the ``web`` folder. This module only
moves JSON between the browser and the logic tier, so there is nothing to
install: ``python app.py`` is enough.
"""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from logic.exceptions import ValidationError

if getattr(sys, "frozen", False):
    WEB_DIR = os.path.join(getattr(sys, "_MEIPASS"), "web")
else:
    WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
Handler = Callable[[dict, dict], Any]
ROUTE_HEADS = {"dashboard", "appointments", "schedule", "doctors", "patients", "billing", "reports", "settings"}
_LOCK = threading.Lock()


def make_server(routes: dict[str, Handler], host: str, port: int) -> ThreadingHTTPServer:
    """Build the server. ``routes`` maps ``/api/name`` to ``fn(query, body)``."""

    class RequestHandler(BaseHTTPRequestHandler):
        server_version = "Studio/1.0"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send(self, status: int, payload: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        def _json(self, status: int, data: Any) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _api(self, method: str) -> None:
            url = urlparse(self.path)
            handler = routes.get(url.path)
            if handler is None:
                self._json(404, {"error": "Unknown action"})
                return
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            body: dict = {}
            if method == "POST":
                size = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(size) if size else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                except ValueError:
                    self._json(400, {"error": "Bad request body"})
                    return
            try:
                with _LOCK:
                    result = handler(query, body)
            except ValidationError as exc:
                self._json(400, {"error": str(exc), "rule": getattr(exc, "rule", "")})
                return
            except Exception as exc:
                self._json(500, {"error": "Something went wrong: %s" % exc})
                return
            self._json(200, result)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path.startswith("/api/"):
                self._api("GET")
                return
            if path in ("", "/"):
                path = "/index.html"
            full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
            if not full.startswith(WEB_DIR) or not os.path.isfile(full):
                head = path.lstrip("/").split("/")[0]
                if head in ROUTE_HEADS:
                    full = os.path.join(WEB_DIR, "index.html")
                else:
                    self._send(404, b"Not found", "text/plain; charset=utf-8")
                    return
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                ctype += "; charset=utf-8"
            with open(full, "rb") as fh:
                self._send(200, fh.read(), ctype)

        def do_POST(self) -> None:
            if urlparse(self.path).path.startswith("/api/"):
                self._api("POST")
            else:
                self._send(404, b"Not found", "text/plain; charset=utf-8")

    return ThreadingHTTPServer((host, port), RequestHandler)
