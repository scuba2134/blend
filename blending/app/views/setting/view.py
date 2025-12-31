from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from blending.app.views.diagram import render_diagram_html_from_dict


INFERENTIAL_OPTIONS = ["RVP", "RON", "MON", "T50"]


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
    if st.session_state.get("_persist_loaded"):
        return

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


def _coerce_flow_bph(value: object) -> float | None:
    if value is None:
        return None

    if isinstance(value, str):
        s = value.strip()
        if not s or s == "--":
            return None
        try:
            f = float(s)
        except Exception:
            return None
    else:
        try:
            f = float(value)
        except Exception:
            return None

    if not math.isfinite(f):
        return None
    return f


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

    left_col, right_col = st.columns([1, 1], gap="small")

    profiles = _load_profiles()

    refinery_options = sorted(
        {
            refinery
            for p in profiles
            if (refinery := _refinery_from_tag(p.get("tag", "")))
        }
    )

    selected_refinery = refinery_options[0] if refinery_options else ""
    selected_unit = ""
    selected_profile: dict | None = None

    with left_col:
        with st.container(border=True):
            st.subheader("Settings")
            st.divider()

            basics_col, tanks_col, rundowns_col = st.columns([1, 1, 1], gap="small")

            with basics_col:
                st.markdown("**Blender setup**")
                st.session_state.setdefault("blender_tag", "Blender")
                st.text_input("Blender tag", key="blender_tag")
                blender_tag = str(st.session_state.get("blender_tag") or "").strip() or "Blender"

                st.divider()

                if refinery_options:
                    if (
                        "selected_refinery" not in st.session_state
                        or st.session_state.get("selected_refinery") not in refinery_options
                    ):
                        st.session_state["selected_refinery"] = refinery_options[0]

                    selected_refinery = st.selectbox(
                        "Refinery",
                        options=refinery_options,
                        key="selected_refinery",
                    )
                    unit_candidates = [
                        p for p in profiles if _refinery_from_tag(p.get("tag", "")) == selected_refinery
                    ]
                    unit_options = sorted({_unit_from_tag(p.get("tag", "")) for p in unit_candidates if p.get("tag")})

                    if unit_options:
                        if (
                            "selected_unit" not in st.session_state
                            or st.session_state.get("selected_unit") not in unit_options
                        ):
                            st.session_state["selected_unit"] = unit_options[0]
                        selected_unit = st.selectbox(
                            "Unit",
                            options=unit_options,
                            key="selected_unit",
                        )
                    else:
                        st.session_state["selected_unit"] = ""
                        selected_unit = ""

                    for p in unit_candidates:
                        if _unit_from_tag(p.get("tag", "")) == selected_unit:
                            selected_profile = p
                            break
                else:
                    st.selectbox("Refinery", options=["(no profiles found)"])
                    st.selectbox("Unit", options=["(no profiles found)"])

                default_inferentials = (selected_profile or {}).get("inferentials") or INFERENTIAL_OPTIONS
                st.divider()
                st.session_state.setdefault(
                    "inferentials",
                    [i for i in default_inferentials if i in INFERENTIAL_OPTIONS],
                )
                inferentials = st.multiselect(
                    "Inferentials to track",
                    options=INFERENTIAL_OPTIONS,
                    default=[i for i in default_inferentials if i in INFERENTIAL_OPTIONS],
                    key="inferentials",
                )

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

                    st.divider()
                    st.markdown("**Lab measurements**")
                    if inferentials:
                        for inf in inferentials:
                            st.selectbox(
                                f"{inf} lab tag",
                                options=selector_options,
                                key=f"tank_{i}_lab_{inf}",
                            )
                    else:
                        st.caption("Select at least one inferential to configure lab tags.")

                    st.divider()
                    st.markdown("**Instruments**")
                    tank_tag_for_label = (
                        str(st.session_state.get(f"tank_{i}_tag", "") or "").strip() or "--"
                    )
                    st.selectbox(
                        f"Level ({tank_tag_for_label})",
                        options=["(not set)", "LEVEL"],
                        key=f"tank_{i}_level_detector",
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
                        tag = str(st.session_state.get(f"tank_{i}_rd_{idx}_tag", f"RD_{i + 1}_{idx + 1}") or "").strip()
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

                        st.session_state.setdefault(f"tank_{i}_rd_{r}_tag", f"RD_{i + 1}_{r + 1}")
                        st.text_input("RD tag", key=f"tank_{i}_rd_{r}_tag")

                        st.number_input(
                            "Flow (BPH)",
                            min_value=0.0,
                            value=(
                                _coerce_flow_bph(st.session_state.get(f"tank_{i}_rd_{r}_flow_bph", None))
                                or 0.0
                            ),
                            step=10.0,
                            key=f"tank_{i}_rd_{r}_flow_bph",
                        )

                        st.divider()
                        st.markdown("**Lab measurements**")
                        if inferentials:
                            for inf in inferentials:
                                st.selectbox(
                                    f"{inf} lab tag",
                                    options=selector_options,
                                    key=f"tank_{i}_rd_{r}_lab_{inf}",
                                )
                        else:
                            st.caption("Select at least one inferential to configure lab tags.")

                        st.divider()
                        st.markdown("**Instruments**")
                        rd_tag_for_label = (
                            str(st.session_state.get(f"tank_{i}_rd_{r}_tag", "") or "").strip() or "--"
                        )
                        st.selectbox(
                            f"Flow ({rd_tag_for_label}) detector",
                            options=["(not set)", "FLOW_BPH"],
                            key=f"tank_{i}_rd_{r}_flow_detector",
                        )
                    else:
                        st.caption("No rundowns configured for this tank.")

    with right_col:
        st.subheader("System diagram")
        st.caption("Starter diagram placeholder — we’ll wire this to live data next.")

        primary = st.get_option("theme.primaryColor") or "#99CC00"

        tank_labels = [
            str(st.session_state.get(f"tank_{i}_tag", f"Tank_{i + 1}") or "").strip() or f"Tank_{i + 1}"
            for i in range(n_tanks)
        ]

        rundowns_per_tank: list[int] = [
            int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1) for i in range(n_tanks)
        ]

        rundown_labels_per_tank: list[list[str]] = []
        for i in range(n_tanks):
            n_rd = max(0, int(st.session_state.get(f"tank_{i}_n_rundowns", 1) or 1))
            labels: list[str] = []
            for r in range(n_rd):
                rd_tag = str(st.session_state.get(f"tank_{i}_rd_{r}_tag", f"RD_{i + 1}_{r + 1}") or "").strip()
                flow_bph = _coerce_flow_bph(st.session_state.get(f"tank_{i}_rd_{r}_flow_bph", None))
                label = rd_tag or f"RD_{i + 1}_{r + 1}"
                if flow_bph is not None and flow_bph > 0:
                    label = f"{label} ({flow_bph:.0f} BPH)"
                labels.append(label)
            rundown_labels_per_tank.append(labels)

        tanks, blender = _build_diagram_model(
            tank_labels=tank_labels,
            rundowns_per_tank=rundowns_per_tank,
            rundown_labels_per_tank=rundown_labels_per_tank,
        )

        blender["label"] = blender_tag

        scale = 0.60
        html = render_diagram_html_from_dict(
            tanks=tanks,
            blender=blender,
            scale=scale,
            tank_fill=primary,
            tank_border=primary,
            blender_fill=primary,
            blender_border=primary,
        )

        components.html(html, height=600, scrolling=False)

    _persist_session_state_to_disk()
