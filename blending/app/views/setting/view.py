from __future__ import annotations

import json
import math
import os
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from blending.app.views.diagram import render_diagram_html_from_dict
from blending.app.data.refineries_dropdown import render_country_refinery_dropdowns


INFERENTIAL_OPTIONS = ["RVP", "RON", "MON", "T50"]


def _local_data_enabled() -> bool:
    value = (os.getenv("BLENDING_LOCAL_DATA") or "").strip().lower()
    return value in {"1", "true", "yes", "y", "on"}


def _local_defaults_key_for_profile(profile: dict) -> str:
    mode = "local" if _local_data_enabled() else "remote"
    return f"{mode}:{profile.get('tag') or ''}"


def _coerce_int(value: object, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(str(value))
    except Exception:
        return default


def _clear_stale_tank_and_rundown_keys(n_tanks: int, n_rundowns_per_tank: dict[int, int]) -> None:
    # Keep this simple and deterministic: we only manage the known tank/rd key shapes.
    max_items = 24

    for tank_index in range(max_items):
        if tank_index >= n_tanks:
            prefix = f"tank_{tank_index}_"
            for k in list(st.session_state.keys()):
                if isinstance(k, str) and k.startswith(prefix):
                    st.session_state.pop(k, None)
            continue

        n_rundowns = int(n_rundowns_per_tank.get(tank_index, 0) or 0)
        for rundown_index in range(max_items):
            if rundown_index < n_rundowns:
                continue
            prefix = f"tank_{tank_index}_rd_{rundown_index}_"
            for k in list(st.session_state.keys()):
                if isinstance(k, str) and k.startswith(prefix):
                    st.session_state.pop(k, None)


def _flatten_local_settings(local_settings: dict) -> dict[str, object]:
    """Convert structured local_settings into the session_state keys used by the UI."""
    out: dict[str, object] = {}

    tanks = local_settings.get("tanks")
    if not isinstance(tanks, list):
        # Back-compat: if it's already a flat map, return as-is.
        return {str(k): v for k, v in local_settings.items() if isinstance(k, str)}

    out["n_tanks"] = len(tanks)
    for tank_index, tank in enumerate(tanks):
        if not isinstance(tank, dict):
            continue

        tank_tag = str(tank.get("tag") or "").strip() or f"Tank_{tank_index + 1}"
        out[f"tank_{tank_index}_tag"] = tank_tag

        pi_tags = tank.get("pi_tags")
        if not isinstance(pi_tags, dict):
            pi_tags = {}
        for inf in INFERENTIAL_OPTIONS:
            val = pi_tags.get(inf)
            out[f"tank_{tank_index}_pi_{inf}"] = "" if val is None else str(val)

        level_tag = tank.get("level_tag")
        out[f"tank_{tank_index}_pi_level"] = "" if level_tag is None else str(level_tag)

        rundowns = tank.get("rundowns")
        if not isinstance(rundowns, list):
            rundowns = []

        out[f"tank_{tank_index}_n_rundowns"] = len(rundowns)

        for rundown_index, rundown in enumerate(rundowns):
            if not isinstance(rundown, dict):
                continue

            rd_tag = str(rundown.get("tag") or "").strip() or f"RD_{rundown_index + 1}"
            out[f"tank_{tank_index}_rd_{rundown_index}_tag"] = rd_tag

            flow_tag = rundown.get("flow_tag")
            out[f"tank_{tank_index}_rd_{rundown_index}_pi_flow"] = "" if flow_tag is None else str(flow_tag)

            rd_pi_tags = rundown.get("pi_tags")
            if not isinstance(rd_pi_tags, dict):
                rd_pi_tags = {}
            for inf in INFERENTIAL_OPTIONS:
                val = rd_pi_tags.get(inf)
                out[f"tank_{tank_index}_rd_{rundown_index}_pi_{inf}"] = "" if val is None else str(val)

    return out


def _apply_local_profile_defaults(profile: dict) -> None:
    # Apply defaults once per selected profile (so switching profiles works).
    profile_key = _local_defaults_key_for_profile(profile)
    if st.session_state.get("_local_defaults_applied_for") == profile_key:
        return

    defaults = profile.get("local_settings")
    if not isinstance(defaults, dict):
        st.session_state["_local_defaults_applied_for"] = profile_key
        return

    flattened = _flatten_local_settings(defaults)

    # In Local Data mode, local_settings should override whatever was persisted.
    # Do it once per profile selection, then allow the user to edit.
    overwrite = _local_data_enabled()
    for key, value in flattened.items():
        if not isinstance(key, str) or not key:
            continue
        if overwrite:
            st.session_state[key] = value
        else:
            st.session_state.setdefault(key, value)

    if overwrite:
        # Clear any stale keys from previous profiles / persisted state.
        new_n_tanks = _coerce_int(flattened.get("n_tanks", st.session_state.get("n_tanks", 0)), 0)
        n_rundowns_per_tank: dict[int, int] = {}
        for tank_index in range(max(0, min(new_n_tanks, 24))):
            n_rundowns_per_tank[tank_index] = _coerce_int(flattened.get(f"tank_{tank_index}_n_rundowns", 0), 0)

        _clear_stale_tank_and_rundown_keys(new_n_tanks, n_rundowns_per_tank)

        # Clamp active indices to avoid pointing at removed items.
        st.session_state["active_tank_index"] = 0
        for tank_index in range(max(0, min(new_n_tanks, 24))):
            st.session_state[f"active_rundown_index_tank_{tank_index}"] = 0

    st.session_state["_local_defaults_applied_for"] = profile_key


def _small_divider() -> None:
    # Streamlit's st.divider() has fairly generous vertical spacing.
    # Use a compact HR to keep section separation smaller.
    st.markdown(
        "<hr style='margin:0.35rem 0;border:none;border-top:1px solid rgba(49,51,63,0.2);' />",
        unsafe_allow_html=True,
    )


def _project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _settings_state_path() -> Path:
    return _project_root() / "Data" / "settings_state.json"


def _is_jsonable(value: object) -> bool:
    try:
        json.dumps(value)
        return True
    except Exception:
        return False


def _load_persisted_state() -> dict:
    path = _settings_state_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("state"), dict):
            return dict(data["state"])
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _ensure_session_state_loaded_from_disk() -> None:
    # Streamlit can drop widget keys that aren't rendered on a given run.
    # Backfill missing keys from disk every run so switching tanks/rundowns
    # does not recreate tags with defaults.
    persisted = _load_persisted_state()
    for k, v in persisted.items():
        if isinstance(k, str) and not k.startswith("_") and k not in st.session_state:
            st.session_state[k] = v

    st.session_state["_persist_loaded"] = True


def _persist_session_state_to_disk() -> None:
    # Only persist our Settings keys (avoid Streamlit internals).
    allow_exact = {
        "blender_tag",
        "inferentials",
        "n_tanks",
        "selected_refinery",
        "selected_unit",
        "active_tank_index",
    }
    allow_prefixes = (
        "tank_",
        "active_rundown_index_tank_",
    )

    out: dict[str, object] = {}
    for k, v in st.session_state.items():
        if not isinstance(k, str) or k.startswith("_"):
            continue
        if k in allow_exact or k.startswith(allow_prefixes):
            if _is_jsonable(v):
                out[k] = v

    # Merge with existing state so keys for non-visible tanks/rundowns
    # don't get dropped when the UI is showing a different tank.
    merged = _load_persisted_state()
    if not isinstance(merged, dict):
        merged = {}
    merged.update(out)

    payload = {
        "saved_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "state": merged,
    }

    path = _settings_state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    except Exception:
        # Never break the app if persistence fails (e.g., OneDrive lock)
        return


@st.cache_data
def _load_profiles() -> list[dict]:
    project_root = _project_root()
    profile_path = project_root / "Data" / "data_profile.json"
    if not profile_path.is_file():
        return []
    try:
        return json.loads(profile_path.read_text(encoding="utf-8"))
    except Exception:
        return []


def _refinery_from_tag(tag: str) -> str:
    value = (tag or "").strip()
    if not value:
        return ""
    return value.split("_", 1)[0]


def _unit_from_tag(tag: str) -> str:
    value = (tag or "").strip()
    if not value:
        return ""
    parts = value.split("_", 1)
    return parts[1] if len(parts) == 2 else value


def _build_diagram_model(
    tank_labels: list[str],
    rundowns_per_tank: list[int],
    rundown_labels_per_tank: list[list[str]],
) -> tuple[dict, dict]:
    tanks: dict = {}
    for i, tank_label in enumerate(tank_labels):
        n_rd = rundowns_per_tank[i] if i < len(rundowns_per_tank) else 0
        rd_labels = rundown_labels_per_tank[i] if i < len(rundown_labels_per_tank) else []
        rd_labels = rd_labels[: max(0, n_rd)]
        tanks[tank_label] = {
            "level": 0.5,
            "inputs": [{"label": label} for label in rd_labels],
        }

    blender = {"level": 0.55, "h_b": 360, "w_b": 160, "label": "Blender"}
    if len(tank_labels) <= 0:
        tanks = {}
        blender["level"] = 0.0
    return tanks, blender


def render() -> None:
    _ensure_session_state_loaded_from_disk()

    # Settings (left) 40% / Diagram (right) 60%
    left_col, right_col = st.columns([2, 3], gap="small")

    profiles = _load_profiles()

    selected_profile: dict | None = None
    if profiles:
        # In Local Data mode, let users pick a profile. Otherwise keep legacy default.
        if _local_data_enabled():
            tags = [str(p.get("tag") or "").strip() for p in profiles]
            tags = [t for t in tags if t]
            st.session_state.setdefault("selected_profile_tag", tags[0] if tags else "")
            chosen = str(st.session_state.get("selected_profile_tag") or "")
            selected_profile = next((p for p in profiles if str(p.get("tag") or "") == chosen), profiles[0])
        else:
            selected_profile = profiles[0]

    with left_col:
        with st.container(border=True):
            st.subheader("Settings")
            _small_divider()

            basics_col, tanks_col, rundowns_col = st.columns([1, 1, 1], gap="small")

            with basics_col:
                st.markdown("**Blender setup**")
                st.session_state.setdefault("blender_tag", "Blender")
                st.text_input("Blender tag", key="blender_tag")
                blender_tag = str(st.session_state.get("blender_tag") or "").strip() or "Blender"

                _small_divider()

                if _local_data_enabled():
                    st.markdown("**Data source**")
                    st.caption("Local data mode is enabled (Foundry dropdowns disabled).")
                    if profiles:
                        options = [str(p.get("tag") or "").strip() for p in profiles if str(p.get("tag") or "").strip()]
                        st.selectbox(
                            "Local dataset",
                            options=options,
                            key="selected_profile_tag",
                        )
                        # Re-resolve selected profile after selection.
                        chosen = str(st.session_state.get("selected_profile_tag") or "")
                        selected_profile = next((p for p in profiles if str(p.get("tag") or "") == chosen), selected_profile)
                        if isinstance(selected_profile, dict):
                            st.session_state["selected_unit"] = _unit_from_tag(str(selected_profile.get("tag") or ""))
                            _apply_local_profile_defaults(selected_profile)
                else:
                    # Country -> Refinery dropdowns (Foundry)
                    render_country_refinery_dropdowns()

                default_inferentials = (selected_profile or {}).get("inferentials") or INFERENTIAL_OPTIONS
                _small_divider()
                st.session_state.setdefault(
                    "inferentials",
                    [i for i in default_inferentials if i in INFERENTIAL_OPTIONS],
                )
                inferentials = st.multiselect(
                    "Inferentials to track",
                    options=INFERENTIAL_OPTIONS,
                    key="inferentials",
                )

                _small_divider()
                st.session_state.setdefault("n_tanks", 1)
                n_tanks = int(
                    st.number_input(
                        "Number of tanks",
                        min_value=0,
                        max_value=24,
                        value=int(st.session_state.get("n_tanks", 1) or 1),
                        step=1,
                        key="n_tanks",
                    )
                )

                elements = (selected_profile or {}).get("elements") or []
                selector_options = ["(not set)"] + [str(x) for x in elements]

            with tanks_col:
                st.markdown("**Tanks setup**")

                tank_tags_raw: list[str] = [
                    str(st.session_state.get(f"tank_{i}_tag", f"Tank_{i + 1}") or "").strip()
                    for i in range(n_tanks)
                ]

                tank_tags_valid = [t for t in tank_tags_raw if t]
                unique_ok = len({t for t in tank_tags_valid}) == len(tank_tags_valid)
                if len(tank_tags_valid) != len(tank_tags_raw) or not unique_ok:
                    st.error("Each tank tag must be unique and cannot be empty.")

                def _tank_label(idx: int) -> str:
                    tag = str(st.session_state.get(f"tank_{idx}_tag", f"Tank_{idx + 1}") or "").strip()
                    return tag or f"Tank {idx + 1}"

                if n_tanks <= 0:
                    st.caption("No tanks configured.")
                    active_tank_index = 0
                else:
                    active_tank_index = int(
                        st.radio(
                            "Tank",
                            options=list(range(n_tanks)),
                            format_func=_tank_label,
                            horizontal=True,
                            label_visibility="collapsed",
                            key="active_tank_index",
                        )
                    )

                    i = active_tank_index
                    st.session_state.setdefault(f"tank_{i}_tag", f"Tank_{i + 1}")
                    st.text_input("Tank tag", key=f"tank_{i}_tag")

                    _small_divider()
                    st.markdown("**Lab measurements**")
                    if inferentials:
                        for inf in inferentials:
                            if _local_data_enabled():
                                st.text_input(
                                    f"{inf} PI tag",
                                    key=f"tank_{i}_pi_{inf}",
                                )
                            else:
                                st.selectbox(
                                    f"{inf} lab tag",
                                    options=selector_options,
                                    key=f"tank_{i}_lab_{inf}",
                                )
                    else:
                        st.caption("Select at least one inferential to configure lab tags.")

                    _small_divider()
                    st.markdown("**Instruments**")
                    tank_tag_for_label = (
                        str(st.session_state.get(f"tank_{i}_tag", "") or "").strip() or "--"
                    )
                    if _local_data_enabled():
                        st.text_input(
                            f"Level PI tag ({tank_tag_for_label})",
                            key=f"tank_{i}_pi_level",
                        )
                    else:
                        st.selectbox(
                            f"Level ({tank_tag_for_label})",
                            options=["(not set)", "LEVEL"],
                            key=f"tank_{i}_level_detector",
                        )

                    _small_divider()
                    n_rundowns = int(
                        st.number_input(
                            "Number of rundowns",
                            min_value=0,
                            max_value=24,
                            value=int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1),
                            step=1,
                            key=f"tank_{i}_n_rundowns",
                        )
                    )

            with rundowns_col:
                st.markdown("**Rundowns setup**")

                if n_tanks <= 0:
                    st.caption("No tanks configured.")
                else:
                    i = int(st.session_state.get("active_tank_index", 0) or 0)
                    i = max(0, min(i, n_tanks - 1))
                    n_rundowns = int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1)

                    def _rd_label(idx: int) -> str:
                        default = f"RD_{i + 1}" if idx == 0 else f"RD_{i + 1}_{idx + 1}"
                        tag = str(st.session_state.get(f"tank_{i}_rd_{idx}_tag", default) or "").strip()
                        return tag or f"RD {idx + 1}"

                    if n_rundowns > 0:
                        active_rundown_index = int(
                            st.radio(
                                "Rundown",
                                options=list(range(n_rundowns)),
                                format_func=_rd_label,
                                horizontal=True,
                                label_visibility="collapsed",
                                key=f"active_rundown_index_tank_{i}",
                            )
                        )

                        r = active_rundown_index

                        default_rd = f"RD_{i + 1}" if r == 0 else f"RD_{i + 1}_{r + 1}"
                        st.session_state.setdefault(f"tank_{i}_rd_{r}_tag", default_rd)
                        st.text_input("RD tag", key=f"tank_{i}_rd_{r}_tag")

                        _small_divider()
                        st.markdown("**Lab measurements**")
                        if inferentials:
                            for inf in inferentials:
                                if _local_data_enabled():
                                    st.text_input(
                                        f"{inf} PI tag",
                                        key=f"tank_{i}_rd_{r}_pi_{inf}",
                                    )
                                else:
                                    st.selectbox(
                                        f"{inf} lab tag",
                                        options=selector_options,
                                        key=f"tank_{i}_rd_{r}_lab_{inf}",
                                    )
                        else:
                            st.caption("Select at least one inferential to configure lab tags.")

                        _small_divider()
                        st.markdown("**Instruments**")
                        rd_tag_for_label = (
                            str(st.session_state.get(f"tank_{i}_rd_{r}_tag", "") or "").strip() or "--"
                        )
                        if _local_data_enabled():
                            st.text_input(
                                f"Flow tag ({rd_tag_for_label})",
                                key=f"tank_{i}_rd_{r}_pi_flow",
                            )
                        else:
                            st.selectbox(
                                f"Flow ({rd_tag_for_label}) detector",
                                options=["(not set)", "FLOW"],
                                key=f"tank_{i}_rd_{r}_flow_detector",
                            )
                    else:
                        st.caption("No rundowns configured for this tank.")

    with right_col:
        st.subheader("System Diagram")

        primary = st.get_option("theme.primaryColor") or "#99CC00"

        # If a tank tag is empty, don't render it in the diagram.
        included_tanks: list[tuple[int, str]] = []
        for i in range(n_tanks):
            tag = str(st.session_state.get(f"tank_{i}_tag", "") or "").strip()
            if tag:
                included_tanks.append((i, tag))

        tank_labels = [tag for _, tag in included_tanks]

        rundowns_per_tank: list[int] = [
            int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1) for i, _ in included_tanks
        ]

        rundown_labels_per_tank: list[list[str]] = []
        for i, _ in included_tanks:
            n_rd = max(0, int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1))
            labels: list[str] = []
            for r in range(n_rd):
                default_rd = f"RD_{i + 1}" if r == 0 else f"RD_{i + 1}_{r + 1}"
                rd_tag = str(st.session_state.get(f"tank_{i}_rd_{r}_tag", default_rd) or "").strip()
                label = rd_tag or default_rd
                labels.append(label)
            rundown_labels_per_tank.append(labels)

        tanks, blender = _build_diagram_model(
            tank_labels=tank_labels,
            rundowns_per_tank=rundowns_per_tank,
            rundown_labels_per_tank=rundown_labels_per_tank,
        )

        blender["label"] = blender_tag

        # Settings diagram: tag layout (no live numbers). In Local Data mode,
        # show the configured PI tag mapping as small inset labels.
        if _local_data_enabled():
            for tank_index, tank_tag in included_tanks:
                tank_entry = tanks.get(tank_tag)
                if not isinstance(tank_entry, dict):
                    continue

                inset: list[str] = []
                level_tag = str(st.session_state.get(f"tank_{tank_index}_pi_level", "") or "").strip()
                if level_tag:
                    inset.append(f"LEVEL: {level_tag}")
                for inf in inferentials:
                    tag = str(st.session_state.get(f"tank_{tank_index}_pi_{inf}", "") or "").strip()
                    if tag:
                        inset.append(f"{inf}: {tag}")
                if inset:
                    tank_entry["inset"] = inset

                inputs = tank_entry.get("inputs")
                if isinstance(inputs, list):
                    n_rd = max(0, int(st.session_state.get(f"tank_{tank_index}_n_rundowns", 0) or 0))
                    for r in range(min(n_rd, len(inputs))):
                        rd_lines: list[str] = []
                        rd_tag = str(st.session_state.get(f"tank_{tank_index}_rd_{r}_tag", "") or "").strip()
                        if rd_tag:
                            rd_lines.append(rd_tag)
                        flow_tag = str(st.session_state.get(f"tank_{tank_index}_rd_{r}_pi_flow", "") or "").strip()
                        if flow_tag:
                            rd_lines.append(f"FLOW: {flow_tag}")
                        for inf in inferentials:
                            tag = str(st.session_state.get(f"tank_{tank_index}_rd_{r}_pi_{inf}", "") or "").strip()
                            if tag:
                                rd_lines.append(f"{inf}: {tag}")

                        if rd_lines and isinstance(inputs[r], dict):
                            inputs[r]["label"] = "\n".join(rd_lines)

        scale = 0.60
        html = render_diagram_html_from_dict(
            tanks=tanks,
            blender=blender,
            scale=scale,
            tank_fill=primary,
            tank_border=primary,
            blender_fill=primary,
            blender_border=primary,
            show_level_badge=False,
        )

        # Center the diagram within the column and allow scrolling if it ever overflows.
        centered = f'<div style="width:100%;display:flex;justify-content:center;">{html}</div>'
        components.html(centered, height=600, scrolling=True)

    _persist_session_state_to_disk()
