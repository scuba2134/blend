from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any


def _project_root() -> Path:
    # blending/utils/pi_cache.py -> project root
    return Path(__file__).resolve().parents[3]


def default_pi_cache_path(profile_tag: str) -> Path:
    safe = (profile_tag or "pi").replace("/", "_").replace("\\", "_")
    return _project_root() / "Data" / "pi_cache" / f"{safe}.pkl"


def save_pi(pi: Any, *, profile_tag: str | None = None, path: str | Path | None = None) -> Path:
    """Persist the PI object (dict of DataFrames) for reuse by Trends.

    Uses pickle because PI is a nested python structure.
    """

    out_path = Path(path) if path is not None else default_pi_cache_path(profile_tag or "pi")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("wb") as f:
        pickle.dump(pi, f, protocol=pickle.HIGHEST_PROTOCOL)

    return out_path


def load_pi(*, profile_tag: str | None = None, path: str | Path | None = None) -> Any:
    in_path = Path(path) if path is not None else default_pi_cache_path(profile_tag or "pi")
    with in_path.open("rb") as f:
        return pickle.load(f)
