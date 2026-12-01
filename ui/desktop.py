"""Desktop launcher: the app opens in a window of its own, not in a browser tab.

The app is a small web server plus a page. This module starts the server on a
free port and shows the page in a native window:

1. pywebview (``pip install pywebview``) - a real desktop window, WebView2 on Windows;
2. otherwise Microsoft Edge or Google Chrome in ``--app`` mode - a window with no
   tabs and no address bar;
3. otherwise the default browser, so the app always opens.

Closing the window stops the server, and each project picks its own free port,
so several projects can run at the same time.

Switches:

    python app.py               open the app in its own window
    python app.py --browser     open it in the default browser instead
    python app.py --no-window   serve only, open nothing (tests and servers)
    PORT=8000 python app.py     try port 8000 first, otherwise any free port
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from typing import Any, Callable

ServerFactory = Callable[[int], Any]
"""Build the HTTP server for a port. Port 0 means: let the system pick a free one."""

WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800
MIN_WIDTH = 900
MIN_HEIGHT = 600

_WINDOWS_BROWSERS = (
    r"Microsoft\Edge\Application\msedge.exe",
    r"Google\Chrome\Application\chrome.exe",
)
_MAC_BROWSERS = (
    "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "Google Chrome.app/Contents/MacOS/Google Chrome",
)
_UNIX_BROWSERS = ("microsoft-edge", "google-chrome", "chromium", "chromium-browser")


# --------------------------------------------------------------------------- port
def requested_port() -> int:
    """The port asked for in ``PORT``, or 0 when nothing was asked for."""
    try:
        return int(os.environ.get("PORT") or 0)
    except ValueError:
        return 0


def start_server(make_server: ServerFactory) -> tuple[Any, int]:
    """Bind the server and return it with the port it got.

    ``PORT`` is used when it is free; otherwise the system picks a free port, so a
    second copy of this app, or another project, never takes over the page.
    """
    wanted = requested_port()
    if wanted:
        try:
            server = make_server(wanted)
            return server, int(server.server_address[1])
        except OSError:
            print(f"Port {wanted} is busy - using a free port instead.")
    server = make_server(0)
    return server, int(server.server_address[1])


# ------------------------------------------------------------------------ window
def find_browser() -> str | None:
    """Path of Microsoft Edge or Google Chrome, or None when neither is installed."""
    if sys.platform.startswith("win"):
        roots = (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"),
                 os.environ.get("LOCALAPPDATA"))
        for root in roots:
            if not root:
                continue
            for relative in _WINDOWS_BROWSERS:
                path = os.path.join(root, relative)
                if os.path.isfile(path):
                    return path
        return None
    if sys.platform == "darwin":
        for relative in _MAC_BROWSERS:
            path = os.path.join("/Applications", relative)
            if os.path.isfile(path):
                return path
        return None
    for name in _UNIX_BROWSERS:
        found = shutil.which(name)
        if found:
            return found
    return None


def window_args(browser: str, url: str, profile_dir: str) -> list[str]:
    """Command line that opens ``url`` as an app window: no tabs, no address bar."""
    size = f"{WINDOW_WIDTH},{WINDOW_HEIGHT}"
    return [browser, f"--app={url}", f"--user-data-dir={profile_dir}",
            "--no-first-run", "--no-default-browser-check", f"--window-size={size}"]


def open_app_window(browser: str, url: str, profile_dir: str) -> Any | None:
    """Start the app window and return the browser process, or None if it failed."""
    try:
        return subprocess.Popen(window_args(browser, url, profile_dir),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        print("Could not start the app window:", exc)
        return None


def profile_dir(title: str) -> str:
    """A private browser profile folder per app, so windows never merge."""
    slug = "".join(ch if ch.isalnum() else "-" for ch in title.lower()).strip("-") or "app"
    return os.path.join(tempfile.gettempdir(), "app-window-" + slug)


def show_webview_window(title: str, url: str) -> bool:
    """Show the page in a pywebview window. True when a window was shown and closed."""
    try:
        import webview  # type: ignore[import-not-found]  # optional: pip install pywebview
    except Exception:
        return False
    try:
        webview.create_window(title, url, width=WINDOW_WIDTH, height=WINDOW_HEIGHT,
                              min_size=(MIN_WIDTH, MIN_HEIGHT))
        webview.start()
        return True
    except Exception as exc:      # no WebView2, no desktop session, old Windows ...
        print(f"The app window could not open ({exc}) - trying Edge or Chrome.")
        return False


# --------------------------------------------------------------------------- run
def mode() -> str:
    """``no-window``, ``browser`` or ``window`` (the default)."""
    if "--no-window" in sys.argv or os.environ.get("NO_BROWSER"):
        return "no-window"
    if "--browser" in sys.argv:
        return "browser"
    return "window"


def run(title: str, make_server: ServerFactory) -> int:
    """Serve the app and show it in a window; returns when the window closes."""
    server, port = start_server(make_server)
    url = f"http://127.0.0.1:{port}"
    print(f"{title} is running at {url}  (close the window to stop)")
    worker = threading.Thread(target=server.serve_forever, name="web-server", daemon=True)
    worker.start()
    try:
        choice = mode()
        if choice == "no-window":
            worker.join()
        elif choice == "browser":
            webbrowser.open(url)
            worker.join()
        elif not show_webview_window(title, url):
            browser = find_browser()
            window = open_app_window(browser, url, profile_dir(title)) if browser else None
            if window is not None:
                window.wait()
            else:
                webbrowser.open(url)
                worker.join()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
    return 0
