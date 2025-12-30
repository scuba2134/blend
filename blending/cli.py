from __future__ import annotations

import subprocess
import sys
from importlib import resources


def _streamlit_app_path() -> str:
    app_pkg = resources.files("blending.app")
    return str(app_pkg.joinpath("streamlit_app.py"))


def main() -> None:
    app_path = _streamlit_app_path()
    cmd = [sys.executable, "-m", "streamlit", "run", app_path]
    raise SystemExit(subprocess.call(cmd))
