from __future__ import annotations

from pathlib import Path

import streamlit as st

from blending.app.ui.bootstrap import configure_page


def _darken_hex(hex_color: str, factor: float) -> str:
    value = (hex_color or "").strip()
    if not value.startswith("#"):
        return "#0B1F14"
    value = value[1:]
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        return "#0B1F14"
    try:
        r = int(value[0:2], 16)
        g = int(value[2:4], 16)
        b = int(value[4:6], 16)
    except ValueError:
        return "#0B1F14"
    r = int(r * factor)
    g = int(g * factor)
    b = int(b * factor)
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _render_sidebar_branding() -> None:
    project_root = Path(__file__).resolve().parents[3]
    logo_path = project_root / "bp_logo.svg"
    with st.sidebar:
        left, right = st.columns([1, 2.3], gap="small")
        with left:
            if logo_path.exists():
                st.image(str(logo_path), width=72)
        with right:
            primary_color = st.get_option("theme.primaryColor") or "#009A44"
            title_color = _darken_hex(primary_color, 0.55)
            st.markdown(
                f"""
                <div style="color:{title_color}; font-weight:800; margin-top:6px;">
                    <div style="font-size:34px; line-height:0.95;">Blender</div>
                    <div style="font-size:18px; line-height:1.05; font-weight:700; opacity:0.95;">Optimizer &amp; Monitoring</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.divider()


def run_router() -> None:
    configure_page()

    pages_dir = Path(__file__).resolve().parents[1] / "pages"

    pages = [
        st.Page(
            pages_dir / "settings.py",
            title="Settings",
            icon=":material/settings:",
            default=True,
        ),
        st.Page(
            pages_dir / "trends.py",
            title="Trends",
            icon=":material/show_chart:",
        ),
    ]

    # Keep Streamlit routing, but render our own sidebar so branding can sit
    # above the nav links.
    pg = st.navigation(pages, position="hidden")

    _render_sidebar_branding()
    with st.sidebar:
        st.page_link(pages[0], label="Settings", icon=":material/settings:")
        st.page_link(pages[1], label="Trends", icon=":material/show_chart:")

    pg.run()
