from __future__ import annotations

from typing import Any

from blending.utils.data_io import get_pi_data, load_data_profile


"""Local PI data loader helper.

This file exists to support a "Local data" workflow (no Foundry calls).
It mirrors the snippet used in notebooks, but wraps it in a small function.
"""


def load_local_pi(*, profile_tag: str = "TQE_Tk489") -> tuple[str, dict[str, Any]]:
    profiles = load_data_profile()
    rot_profile = next((p for p in profiles if p.get("tag") == profile_tag), None)

    if rot_profile is None:
        raise KeyError("profile not found in data_profile.json")

    profile_label = rot_profile.get("tag")
    PI = get_pi_data(rot_profile)
    return str(profile_label), PI


if __name__ == "__main__":
    label, PI = load_local_pi(profile_tag="TQE_Tk489")
    print("Loaded profile:", label)
    print("Top-level keys:", list(PI.keys()))
