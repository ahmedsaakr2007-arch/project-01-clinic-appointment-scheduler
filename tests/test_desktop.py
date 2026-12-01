"""Tests for the desktop window launcher.

No window, no pywebview and no browser are needed: the tests use a stand-in
server and a stand-in webview module.

    python -m unittest tests.test_desktop -v
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, PROJECT)

from ui import desktop                          # noqa: E402


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def is_listening(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


class FakeServer:
    """Stands in for http.server: keeps the port and can be stopped from a test."""

    def __init__(self, port: int) -> None:
        self.server_address = ("127.0.0.1", port)
        self.closed = False
        self._stop = threading.Event()

    def serve_forever(self) -> None:
        self._stop.wait()

    def shutdown(self) -> None:
        self._stop.set()

    def server_close(self) -> None:
        self.closed = True


def fake_factory(port: int) -> FakeServer:
    """A server factory that behaves like a real one: a busy port raises OSError."""
    if port:
        if is_listening(port):
            raise OSError(f"port {port} is already in use")
        return FakeServer(port)
    return FakeServer(free_port())


class PortTest(unittest.TestCase):
    def tearDown(self) -> None:
        os.environ.pop("PORT", None)

    def test_a_free_port_is_picked_when_none_is_asked_for(self) -> None:
        os.environ.pop("PORT", None)
        server, port = desktop.start_server(fake_factory)
        self.assertGreater(port, 1024)
        self.assertEqual(server.server_address[1], port)

    def test_two_apps_get_two_different_ports(self) -> None:
        os.environ.pop("PORT", None)
        _, first = desktop.start_server(fake_factory)
        _, second = desktop.start_server(fake_factory)
        self.assertNotEqual(first, second)

    def test_the_asked_for_port_is_used_when_it_is_free(self) -> None:
        wanted = free_port()
        os.environ["PORT"] = str(wanted)
        _, got = desktop.start_server(fake_factory)
        self.assertEqual(got, wanted)

    def test_a_busy_port_falls_back_to_a_free_one(self) -> None:
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            taken = int(busy.getsockname()[1])
            os.environ["PORT"] = str(taken)
            _, got = desktop.start_server(fake_factory)
        self.assertNotEqual(got, taken)
        self.assertFalse(is_listening(got))

    def test_a_bad_port_value_is_ignored(self) -> None:
        os.environ["PORT"] = "not-a-number"
        _, got = desktop.start_server(fake_factory)
        self.assertGreater(got, 1024)


class WindowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def fake_webview(self, broken: bool) -> types.ModuleType:
        module = types.ModuleType("webview")

        def create_window(title: str, url: str, **kwargs: Any) -> None:
            self.calls.append((title, url))

        def start() -> None:
            if broken:
                raise RuntimeError("WebView2 runtime is missing")

        module.create_window = create_window          # type: ignore[attr-defined]
        module.start = start                          # type: ignore[attr-defined]
        return module

    def tearDown(self) -> None:
        sys.modules.pop("webview", None)

    def test_the_page_opens_in_a_pywebview_window(self) -> None:
        sys.modules["webview"] = self.fake_webview(False)
        self.assertTrue(desktop.show_webview_window("MediSlot", "http://127.0.0.1:5000"))
        self.assertEqual(self.calls, [("MediSlot", "http://127.0.0.1:5000")])

    def test_a_broken_webview_falls_through_to_the_browser_window(self) -> None:
        sys.modules["webview"] = self.fake_webview(True)
        self.assertFalse(desktop.show_webview_window("MediSlot", "http://127.0.0.1:5000"))

    def test_no_pywebview_installed_is_not_an_error(self) -> None:
        sys.modules["webview"] = None                 # type: ignore[assignment]
        self.assertFalse(desktop.show_webview_window("MediSlot", "http://127.0.0.1:5000"))

    def test_the_window_command_is_app_mode_with_its_own_profile(self) -> None:
        args = desktop.window_args("C:/Edge/msedge.exe", "http://127.0.0.1:5001", "C:/Temp/p")
        self.assertEqual(args[0], "C:/Edge/msedge.exe")
        self.assertIn("--app=http://127.0.0.1:5001", args)
        self.assertTrue(any(arg.startswith("--user-data-dir=") for arg in args))
        self.assertIn("--no-first-run", args)

    def test_each_app_gets_its_own_profile_folder(self) -> None:
        self.assertNotEqual(desktop.profile_dir("MediSlot"), desktop.profile_dir("RedDrop"))


class RunTest(unittest.TestCase):
    def tearDown(self) -> None:
        os.environ.pop("NO_BROWSER", None)
        os.environ.pop("PORT", None)
        sys.argv = [arg for arg in sys.argv if arg != "--browser"]

    def test_run_serves_then_stops_when_the_window_closes(self) -> None:
        os.environ.pop("PORT", None)
        os.environ["NO_BROWSER"] = "1"
        servers: list[FakeServer] = []

        def factory(port: int) -> FakeServer:
            server = fake_factory(port)
            servers.append(server)
            return server

        result: list[int] = []
        thread = threading.Thread(target=lambda: result.append(desktop.run("MediSlot", factory)))
        thread.start()
        for _ in range(100):
            if servers:
                break
            time.sleep(0.05)
        self.assertTrue(servers, "the server never started")
        servers[0].shutdown()                          # the window closing
        thread.join(timeout=10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, [0])
        self.assertTrue(servers[0].closed)


class CheckFlagTest(unittest.TestCase):
    def test_check_builds_the_app_and_exits(self) -> None:
        env = dict(os.environ, APP_DB=os.path.join(tempfile.mkdtemp(), "check.db"))
        proc = subprocess.run([sys.executable, "app.py", "--check"], cwd=PROJECT, env=env,
                              capture_output=True, text=True, timeout=600)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("App built OK", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
