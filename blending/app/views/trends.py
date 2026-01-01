from __future__ import annotations

import json
import streamlit as st

import streamlit.components.v1 as components

from blending.app.views.diagram import render_diagram_html_from_dict
from blending.core.inferentials_entrypoint import prepare_inferential_computation
from blending.utils.data_io import load_data_profile, get_pi_data
from blending.utils.pi_cache import load_pi, save_pi
from blending.visualization.pred_plot import make_rvp_overlay


def _local_data_enabled() -> bool:
    value = (st.session_state.get("_local_data_enabled") or "")
    # Back-compat: Settings uses env var; Trends doesn't want to import os.
    # The value is set in app.py and Settings, so just infer from the profile selector.
    return bool(st.session_state.get("selected_profile_tag"))


def _get_selected_profile() -> dict | None:
    profiles = _load_profiles_cached()
    if not profiles:
        return None

    chosen = str(st.session_state.get("selected_profile_tag") or "").strip()
    if chosen:
        return next((p for p in profiles if str(p.get("tag") or "").strip() == chosen), profiles[0])
    return profiles[0]


@st.cache_data(show_spinner=False)
def _load_profiles_cached() -> list[dict]:
    profiles = load_data_profile()
    return profiles if isinstance(profiles, list) else []


def _profile_cache_key(profile: dict) -> str:
    tag = str(profile.get("tag") or "pi")
    # Include the profile content (stable JSON) so cache invalidates if it changes.
    try:
        payload = json.dumps(profile, sort_keys=True, default=str)
    except Exception:
        payload = str(profile)
    return f"{tag}::{hash(payload)}"


def _load_pi_for_profile(profile: dict) -> dict:
    cache_key = _profile_cache_key(profile)
    ss_key = f"_pi_cache::{cache_key}"

    cached = st.session_state.get(ss_key)
    if isinstance(cached, dict):
        return cached

    profile_tag = str(profile.get("tag") or "pi")

    # Use cached PI if possible (fast), else compute from file.
    try:
        pi = load_pi(profile_tag=profile_tag)
        if isinstance(pi, dict):
            st.session_state[ss_key] = pi
            return pi
    except Exception:
        pass

    pi = get_pi_data(profile)
    try:
        save_pi(pi, profile_tag=profile_tag)
    except Exception:
        # Never break the app if persistence fails (e.g., OneDrive lock)
        pass
    if isinstance(pi, dict):
        st.session_state[ss_key] = pi
    return pi


def _sorted_indexed_keys(pi: dict, prefix: str) -> list[str]:
    keys = [k for k in pi.keys() if isinstance(k, str) and k.startswith(prefix)]

    def _idx(k: str) -> int:
        try:
            return int(k.split("_", 1)[1])
        except Exception:
            return 10**9

    return sorted(keys, key=_idx)


def _latest_numeric(df, preferred_col: str | None = None) -> float | None:
    try:
        if df is None or len(df) == 0:
            return None
        if preferred_col and preferred_col in df.columns:
            return float(df[preferred_col].iloc[0])
        # fall back to second column (first is timestamp)
        if len(df.columns) >= 2:
            return float(df[df.columns[1]].iloc[0])
    except Exception:
        return None
    return None


def _normalize_series_level(df, value_col: str) -> float:
    try:
        if df is None or len(df) == 0 or value_col not in df.columns:
            return 0.5
        s = df[value_col]
        v = float(s.iloc[0])
        vmin = float(s.min())
        vmax = float(s.max())
        if vmax <= vmin:
            return 0.5
        return max(0.0, min(1.0, (v - vmin) / (vmax - vmin)))
    except Exception:
        return 0.5


def _build_value_diagram(
    *,
    pi: dict,
    tank_keys: list[str],
    rd_map: dict[str, list[str]],
    inferentials: list[str],
) -> tuple[dict, dict]:
    # Build a diagram with values for the configured tanks/rundowns.
    tanks: dict[str, dict] = {}

    for tank_key in tank_keys:
        tank_dict = pi.get(tank_key) or {}
        level_df = tank_dict.get("LEVEL")
        level_fill = 0.5
        level_value = None

        if level_df is not None and hasattr(level_df, "columns"):
            # compute_zones uses TANK VOL
            col = "TANK VOL" if "TANK VOL" in level_df.columns else (
                level_df.columns[1] if len(level_df.columns) > 1 else None
            )
            if col:
                level_fill = _normalize_series_level(level_df, col)
                level_value = _latest_numeric(level_df, col)

        inset: list[str] = []
        if level_value is not None:
            inset.append(f"LEVEL: {level_value:.2f}")

        for inf in inferentials:
            df = tank_dict.get(inf)
            v = _latest_numeric(df, inf)
            if v is not None:
                inset.append(f"{inf}: {v:.2f}")

        tanks[tank_key] = {
            "level": level_fill,
            "inputs": [],
            "inset": inset,
        }

    # Attach configured RDs to their configured tank.
    for tank_key, rd_keys in rd_map.items():
        if tank_key not in tanks:
            continue
        for rd_key in rd_keys:
            if rd_key not in pi:
                continue

            rd_dict = pi.get(rd_key) or {}
            flow_df = rd_dict.get("FLOW")
            flow_val = _latest_numeric(flow_df, "VOL 5min")
            lines = [rd_key]
            if flow_val is not None:
                lines.append(f"FLOW: {flow_val:.2f}")
            for inf in inferentials:
                df = rd_dict.get(inf)
                v = _latest_numeric(df, inf)
                if v is not None:
                    lines.append(f"{inf}: {v:.2f}")

            tanks[tank_key]["inputs"].append({"label": "\n".join(lines)})

    blender = {"level": 0.55, "h_b": 360, "w_b": 160, "label": "Blender", "inset": []}
    return tanks, blender


def render() -> None:
    st.title("Trends")

    profile = _get_selected_profile()
    if not isinstance(profile, dict):
        st.warning("No profile selected. Configure a Local dataset in Settings.")
        return

    inferentials = st.session_state.get("inferentials")
    if not isinstance(inferentials, list) or not inferentials:
        inferentials = profile.get("inferentials") or ["RVP", "RON", "MON", "T50"]
    inferentials = [str(x) for x in inferentials if str(x).strip()]

    # Load PI
    try:
        pi = _load_pi_for_profile(profile)
    except Exception as e:
        st.error(f"Failed to load PI data: {e}")
        return

    # Diagram with values
    primary = st.get_option("theme.primaryColor") or "#99CC00"

    # Only show tanks/rundowns that are explicitly configured in Settings.
    n_tanks = int(st.session_state.get("n_tanks", 0) or 0)
    configured_tanks: list[str] = []
    configured_rd_map: dict[str, list[str]] = {}

    for tank_index in range(max(0, n_tanks)):
        tank_tag = str(st.session_state.get(f"tank_{tank_index}_tag", "") or "").strip()
        if not tank_tag:
            continue
        if tank_tag not in pi:
            continue
        configured_tanks.append(tank_tag)

        rd_tags: list[str] = []
        n_rd = int(st.session_state.get(f"tank_{tank_index}_n_rundowns", 0) or 0)
        for r in range(max(0, n_rd)):
            rd_tag = str(st.session_state.get(f"tank_{tank_index}_rd_{r}_tag", "") or "").strip()
            if rd_tag:
                rd_tags.append(rd_tag)
        configured_rd_map[tank_tag] = rd_tags

    tanks, blender = _build_value_diagram(
        pi=pi,
        tank_keys=configured_tanks,
        rd_map=configured_rd_map,
        inferentials=inferentials,
    )
    html = render_diagram_html_from_dict(
        tanks=tanks,
        blender=blender,
        scale=0.60,
        tank_fill=primary,
        tank_border=primary,
        blender_fill=primary,
        blender_border=primary,
        show_level_badge=True,
    )
    components.html(html, height=600, scrolling=False)

    # Plots
    st.subheader("Prediction plots")
    # Only plot explicitly configured tank/rundown pairs (no auto Tank_2/RD_2 defaults).
    pairs: list[tuple[str, str]] = []
    for tank_tag in configured_tanks:
        rd_tags = configured_rd_map.get(tank_tag) or []
        for rd_tag in rd_tags:
            pairs.append((tank_tag, rd_tag))

    if not inferentials:
        st.info("No inferentials selected in Settings.")
        return

    def _chunks(items: list[str], n: int) -> list[list[str]]:
        if n <= 0:
            return [items]
        return [items[i : i + n] for i in range(0, len(items), n)]

    # Pick the first configured Tank/RD pair that has at least one inferential
    # available on the tank, then render the inferentials side-by-side.
    chosen_pair: tuple[str, str] | None = None
    for tank_tag, rd_tag in pairs:
        if tank_tag not in pi or rd_tag not in pi:
            continue
        tank_dict = pi.get(tank_tag) or {}
        if any((tank_dict.get(inf) is not None and not getattr(tank_dict.get(inf), "empty", True)) for inf in inferentials):
            chosen_pair = (tank_tag, rd_tag)
            break

    if chosen_pair is None:
        st.info("No prediction available.")
        return

    tank_tag, rd_tag = chosen_pair

    any_rendered = False
    for row_inferentials in _chunks(inferentials, 3):
        cols = st.columns(len(row_inferentials), gap="small")
        for col, inf in zip(cols, row_inferentials):
            with col:
                df_tp = (pi.get(tank_tag) or {}).get(inf)
                if df_tp is None or getattr(df_tp, "empty", True):
                    continue

                tp = df_tp.head(1)
                if getattr(tp, "empty", True):
                    continue

                try:
                    comp = prepare_inferential_computation(
                        pi=pi,
                        inferential=inf,
                        true_point=tp,
                        tank_key=tank_tag,
                        rd_key=rd_tag,
                    )
                    fig = make_rvp_overlay(
                        df_RD_series=comp.df_rd_series,
                        Zn_TK_dict=comp.zn_tk_dict,
                        true_time=comp.true_time,
                        Z0=comp.z0,
                        prev_two=comp.prev_two,
                        inferential=inf,
                        engine_plot="plotly",
                        height=350,
                        width=520,
                    )
                    fig.update_layout(
                        title={"text": f"{inf} predictions", "x": 0.5, "xanchor": "center"}
                    )
                    st.plotly_chart(fig, width="stretch")
                    any_rendered = True
                except Exception as e:
                    st.error(f"{inf}: {e}")

    if not any_rendered:
        st.info("No prediction available for the selected dataset.")
