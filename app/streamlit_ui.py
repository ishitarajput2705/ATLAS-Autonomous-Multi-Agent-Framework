"""
Chiro multi-page UI — run with:
    uv run streamlit run app/streamlit_ui.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))  # noqa: E402

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Chiro", page_icon="🤖", layout="wide")

pages = [
    st.Page("streamlit_pages/chat.py", title="Chat", icon="💬", default=True),
    st.Page("streamlit_pages/pipeline.py", title="Pipeline", icon="🧩"),
    st.Page("streamlit_pages/models.py", title="Models", icon="🧠"),
    st.Page("streamlit_pages/memory.py", title="Memory", icon="🗂️"),
    st.Page("streamlit_pages/settings.py", title="Settings", icon="⚙️"),
]

st.navigation(pages).run()
