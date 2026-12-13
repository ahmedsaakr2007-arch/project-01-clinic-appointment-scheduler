"""Simulated frozen (PyInstaller) run.

Checks the two things a packaged exe needs: the pages and the schema are read
from the temporary folder PyInstaller unpacks into (_MEIPASS), and the database
lives next to the .exe so it survives a restart.

    python -m unittest tests.test_frozen -v
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)

SCRIPT = """
import os, sys
sys.frozen = True
sys._MEIPASS = os.environ["FAKE_MEIPASS"]
sys.executable = os.path.join(os.environ["FAKE_RUN_DIR"], "App.exe")
sys.path.insert(0, os.environ["PROJECT"])
import data.database as database
import ui.server as server
print("DB=" + database.DEFAULT_DB)
print("WEB=" + server.WEB_DIR)
print("SCHEMA=" + database.SCHEMA_PATH)
"""


class FrozenTest(unittest.TestCase):
    def test_assets_come_from_meipass_and_the_database_sits_by_the_exe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = os.path.join(tmp, "run")
            meipass = os.path.join(tmp, "meipass")
            os.makedirs(run_dir)
            os.makedirs(meipass)
            env = {k: v for k, v in os.environ.items() if k not in ("APP_DB", "PORT", "NO_BROWSER")}
            env.update(FAKE_MEIPASS=meipass, FAKE_RUN_DIR=run_dir, PROJECT=PROJECT)
            proc = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True,
                                  env=env, timeout=300)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            values = dict(line.split("=", 1) for line in proc.stdout.strip().splitlines() if "=" in line)
            self.assertEqual(os.path.dirname(values["DB"]), run_dir, "database must sit next to the exe")
            self.assertEqual(values["WEB"], os.path.join(meipass, "web"))
            self.assertEqual(values["SCHEMA"], os.path.join(meipass, "data", "schema.sql"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
