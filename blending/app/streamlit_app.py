from __future__ import annotations

from pathlib import Path
import tempfile

import pandas as pd
import streamlit as st

from blending.utils.data_io import get_pi_data, load_data_profile


st.set_page_config(page_title="Blending (Inferential)", layout="wide")

st.title("Blending (Inferential) — Streamlit")
st.caption("Minimal Streamlit front-end for the Blending project.")


@st.cache_data(show_spinner=False)
def _profiles() -> list[dict]:
    return load_data_profile()


@st.cache_data(show_spinner=True)
def _load_pi_from_profile(profile_index: int) -> dict:
    profiles = _profiles()
    profile = profiles[profile_index]
    return get_pi_data(profile, format="pickle")


with st.sidebar:
    st.header("Data")
    profiles = _profiles()
    if not profiles:
        st.error("No datasets found in Data/data_profile.json")
        st.stop()

    options = [
        f"{i}: {p.get('name', p.get('filename', 'dataset'))}"
        for i, p in enumerate(profiles)
    ]
    selected = st.selectbox("Dataset", options, index=0)
    profile_index = int(selected.split(":", 1)[0])

    st.divider()
    st.write("Or load a PI file directly")
    upload = st.file_uploader("PI file (.pkl/.pickle/.xlsx)", type=["pkl", "pickle", "xlsx", "xls"])


if upload is not None:
    suffix = Path(upload.name).suffix.lower()
    tmp_path_raw = st.session_state.get("_tmp_upload_path")
    tmp_path = Path(tmp_path_raw) if isinstance(tmp_path_raw, str) and tmp_path_raw else None

    # Recreate temp file if none exists or filename changed.
    if tmp_path is None or tmp_path.name != upload.name or not tmp_path.exists():
        fd, name = tempfile.mkstemp(prefix="blending_upload_", suffix=suffix)
        Path(name).write_bytes(upload.getbuffer())
        tmp_path = Path(name)
        st.session_state["_tmp_upload_path"] = str(tmp_path)

    fmt = "excel" if suffix in {".xlsx", ".xls"} else "pickle"
    pi = get_pi_data(tmp_path, format=fmt)
    st.success(f"Loaded upload: {upload.name}")
else:
    pi = _load_pi_from_profile(profile_index)


st.subheader("Loaded keys")
st.write(list(pi.keys()))

col1, col2 = st.columns(2)

with col1:
    st.subheader("Example: Tank_1 / RVP")
    try:
        df = pi["Tank_1"]["RVP"]
        st.dataframe(df.head(50), use_container_width=True)
    except Exception as e:
        st.warning(f"Could not show Tank_1/RVP: {e}")

with col2:
    st.subheader("Example: RD_1 / FLOW")
    try:
        df = pi["RD_1"]["FLOW"]
        st.dataframe(df.head(50), use_container_width=True)
    except Exception as e:
        st.warning(f"Could not show RD_1/FLOW: {e}")
