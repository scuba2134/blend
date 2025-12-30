from __future__ import annotations

from pathlib import Path

import streamlit as st

from blending.app.ui.bootstrap import configure_page


def _render_sidebar_branding() -> None:
    with st.sidebar:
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
