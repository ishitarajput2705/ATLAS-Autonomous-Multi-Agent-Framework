import streamlit as st

from app.streamlit_common import fetch_config

st.title("Settings")

config = fetch_config()
if not config:
    st.warning("Cannot reach API server")
else:
    st.subheader("Environment")
    st.table(config.get("env", {}))

    st.subheader("Thresholds")
    st.json(config.get("thresholds", {}))

    st.subheader("Tools")
    st.dataframe(config.get("tools", []), use_container_width=True)

    st.subheader("Models (raw)")
    st.dataframe(config.get("models", []), use_container_width=True)
