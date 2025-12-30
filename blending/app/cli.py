from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    config_dir = project_root / ".streamlit"
    config_file = config_dir / "config.toml"
    if config_file.exists():
        os.environ.setdefault("STREAMLIT_CONFIG_DIR", str(config_dir))

    app_path = project_root / "app.py"
    cmd = [sys.executable, "-m", "streamlit", "run", str(app_path)]
    raise SystemExit(subprocess.call(cmd))
