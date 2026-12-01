#!/usr/bin/env bash
# One-click launcher: no installation needed, the app only uses the Python standard library.
cd "$(dirname "$0")" || exit 1
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
$PY app.py "$@"
