from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from blending.app.views.diagram import render_diagram_html_from_dict


INFERENTIAL_OPTIONS = ["RVP", "RON", "MON", "T50"]


@st.cache_data
def _load_profiles() -> list[dict]:
    project_root = Path(__file__).resolve().parents[3]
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


def _build_diagram_model(n_tanks: int, n_rundowns: int) -> tuple[dict, dict]:
    tanks: dict = {}
    for i in range(n_tanks):
        tanks[f"Tank {i + 1}"] = {"level": 0.5, "inputs": [{"label": f"RD_{max(1, i + 1)}"}]}
    blender = {"level": 0.55, "h_b": 360, "w_b": 160, "label": "Blender"}
    # If no tanks, still show a blender-only diagram.
    if n_tanks <= 0:
        tanks = {}
        blender["level"] = 0.0
    return tanks, blender


def render() -> None:
    # Two-column layout: left settings (fixed ~300px), right diagram.
    st.markdown(
        """
        <style>
        section.main div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:first-child {
            flex: 0 0 300px !important;
            width: 300px !important;
            max-width: 300px !important;
        }
        section.main div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) {
            flex: 1 1 auto !important;
            width: auto !important;
            max-width: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1, 4], gap="large")

    profiles = _load_profiles()

    # Build refinery->unit options from Data/data_profile.json tags.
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
            if refinery_options:
                selected_refinery = st.selectbox("Refinery", options=refinery_options)
                unit_candidates = [p for p in profiles if _refinery_from_tag(p.get("tag", "")) == selected_refinery]
                unit_options = sorted({_unit_from_tag(p.get("tag", "")) for p in unit_candidates if p.get("tag")})
                selected_unit = st.selectbox("Unit", options=unit_options) if unit_options else ""
                for p in unit_candidates:
                    if _unit_from_tag(p.get("tag", "")) == selected_unit:
                        selected_profile = p
                        break
            else:
                st.selectbox("Refinery", options=["(no profiles found)"])
                st.selectbox("Unit", options=["(no profiles found)"])

            default_inferentials = (selected_profile or {}).get("inferentials") or INFERENTIAL_OPTIONS
            inferentials = st.multiselect(
                "Inferentials to track",
                options=INFERENTIAL_OPTIONS,
                default=[i for i in default_inferentials if i in INFERENTIAL_OPTIONS],
            )

            n_tanks = int(st.number_input("Number of tanks", min_value=0, max_value=24, value=3, step=1))

            st.divider()

            elements = (selected_profile or {}).get("elements") or []
            selector_options = ["(not set)"] + [str(x) for x in elements]

            # ----- Tanks -----
            st.markdown("**Tanks**")
            for i in range(n_tanks):
                with st.container(border=True):
                    st.text_input("Tank tag", value=f"Tank_{i + 1}", key=f"tank_{i}_tag")

                    st.markdown("**Lab measurements**")
                    for inf in inferentials:
                        st.selectbox(
                            f"{inf} (lab)",
                            options=selector_options,
                            key=f"tank_{i}_lab_{inf}",
                        )

                    st.markdown("**Instruments**")
                    st.selectbox(
                        "Tank Level (detector)",
                        options=["(not set)", "LEVEL"],
                        key=f"tank_{i}_level_detector",
                    )

            st.divider()

            # ----- Rundowns -----
            st.markdown("**Rundowns**")
            n_rundowns = int(st.number_input("Number of rundowns", min_value=0, max_value=24, value=2, step=1))

            for r in range(n_rundowns):
                with st.container(border=True):
                    st.text_input("RD tag", value=f"RD_{r + 1}", key=f"rd_{r}_tag")

                    st.markdown("**Lab measurements**")
                    for inf in inferentials:
                        st.selectbox(
                            f"{inf} (lab)",
                            options=selector_options,
                            key=f"rd_{r}_lab_{inf}",
                        )

                    st.markdown("**Instruments**")
                    st.selectbox(
                        "Flow (BPH) detector",
                        options=["(not set)", "FLOW_BPH"],
                        key=f"rd_{r}_flow_detector",
                    )

    with right_col:
        st.subheader("System diagram")
        st.caption("Starter diagram placeholder — we’ll wire this to live data next.")

        primary = st.get_option("theme.primaryColor") or "#99CC00"

        # Drive the diagram from the selected counts (levels are placeholders for now).
        tanks, blender = _build_diagram_model(n_tanks=n_tanks, n_rundowns=n_rundowns)

        # Reduce overall diagram size by 25%.
        scale = 0.75
        html = render_diagram_html_from_dict(
            tanks=tanks,
            blender=blender,
            scale=scale,
            tank_fill=primary,
            tank_border=primary,
            blender_fill=primary,
            blender_border=primary,
        )

        components.html(html, height=720, scrolling=False)
