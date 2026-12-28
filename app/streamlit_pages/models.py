import streamlit as st

from app.streamlit_common import fetch_models

st.title("Models")

models = fetch_models()
if not models:
    st.warning("Cannot reach API server")
else:
    rows = [
        {
            "id": m.get("id"),
            "loaded": "🟢" if m.get("loaded") else "⚪",
            "backend": m.get("backend"),
            "is_api": m.get("is_api"),
            "role_hint": m.get("role_hint") or "—",
            "context_length": m.get("context_length"),
            "cost_per_1k_tokens": m.get("cost_per_1k_tokens"),
            "vram_gb": m.get("vram_gb") if m.get("vram_gb") is not None else "—",
            "avg_latency_ms": m.get("avg_latency_ms") if m.get("avg_latency_ms") is not None else "—",
            "routing_excluded": m.get("routing_excluded"),
        }
        for m in models
    ]
    st.dataframe(rows, use_container_width=True)

    st.subheader("Capabilities")
    for m in models:
        with st.expander(m.get("id", "?")):
            st.json(m.get("capabilities", {}))
