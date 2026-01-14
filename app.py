from __future__ import annotations

# Streamlit executes the target file as a script, so relative imports like
# `from .ui...` fail because there is no known parent package.
import os
import sys
from pathlib import Path


# ---- Internal switches ----
# If True, the app runs in "Local data" mode:
# - skips Foundry dropdowns
# - allows selecting a local profile from Data/data_profile.json
# - prepopulates Settings with local PI tag mapping defaults (if provided)
local_data = False

if local_data:
    os.environ.setdefault("BLENDING_LOCAL_DATA", "1")

if __package__ in (None, ""):
    project_root = Path(__file__).resolve().parent
    sys.path.insert(0, str(project_root))

try:
    from blending.app.ui.router import run_router
except KeyError:
    # Streamlit's hot-reload can occasionally leave partially imported modules
    # in an inconsistent state. Clearing and retrying avoids a crash.
    for name in list(sys.modules.keys()):
        if name == "blending" or name.startswith("blending."):
            sys.modules.pop(name, None)
    from blending.app.ui.router import run_router

if __name__ == "__main__":
    run_router()
