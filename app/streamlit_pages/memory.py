import streamlit as st

from app.streamlit_common import fetch_history, fetch_memory_stats

st.title("Memory")

stats = fetch_memory_stats()
col1, col2, col3 = st.columns(3)
col1.metric("Records", stats.get("record_count", "—"))
pass_rate = stats.get("pass_rate")
col2.metric("Pass rate", f"{pass_rate:.0%}" if pass_rate is not None else "—")
col3.metric("Embedder", stats.get("embedder_model", "—"))
st.caption(f"Collection: `{stats.get('collection', '—')}`")

limit = st.slider("Records to show", min_value=5, max_value=100, value=20, step=5)
history = fetch_history(limit=limit)
if history:
    st.dataframe(history, use_container_width=True)
else:
    st.caption("No history yet")
