from __future__ import annotations

from pathlib import Path

import streamlit as st


def configure_page() -> None:
    st.set_page_config(
        page_title="Blender Optimizer & Monitoring",
        layout="wide",
    )
