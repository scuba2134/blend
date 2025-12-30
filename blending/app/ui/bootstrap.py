from __future__ import annotations

from pathlib import Path

import streamlit as st


def configure_page() -> None:
    project_root = Path(__file__).resolve().parents[3]
    logo_path = project_root / "bp_logo.svg"

    st.set_page_config(
        page_title="Blender Inferential",
        layout="wide",
    )

    with st.sidebar:
        if logo_path.is_file():
            try:
                st.image(str(logo_path), width="stretch")
            except Exception:
                pass
        st.markdown("## Blender Inferential")
