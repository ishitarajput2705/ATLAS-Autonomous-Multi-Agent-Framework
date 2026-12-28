import json
import logging
from collections.abc import Iterator

import httpx
import streamlit as st

from core.logging_config import setup_logging
from settings import get_settings

setup_logging("streamlit")

logger = logging.getLogger(__name__)

API_BASE = get_settings().chiro_api_base


@st.cache_data(ttl=5)
def fetch_models() -> list[dict]:
    try:
        resp = httpx.get(f"{API_BASE}/models", timeout=5)
        return resp.json().get("models", [])
    except Exception:
        return []


@st.cache_data(ttl=10)
def fetch_history(limit: int = 5) -> list[dict]:
    try:
        resp = httpx.get(f"{API_BASE}/history?limit={limit}", timeout=5)
        return resp.json().get("records", [])
    except Exception:
        return []


@st.cache_data(ttl=10)
def fetch_memory_stats() -> dict:
    try:
        resp = httpx.get(f"{API_BASE}/memory/stats", timeout=5)
        return resp.json()
    except Exception:
        return {}


@st.cache_data(ttl=30)
def fetch_config() -> dict:
    try:
        resp = httpx.get(f"{API_BASE}/config", timeout=5)
        return resp.json()
    except Exception:
        return {}


def stream_query(prompt: str) -> Iterator[dict]:
    try:
        with httpx.Client(timeout=300) as client:
            with client.stream(
                "POST", f"{API_BASE}/query/stream", json={"user_query": prompt}
            ) as resp:
                for raw_line in resp.iter_lines():
                    if not raw_line.startswith("data:"):
                        continue
                    payload_str = raw_line[len("data:"):].strip()
                    try:
                        payload = json.loads(payload_str)
                    except json.JSONDecodeError:
                        continue
                    yield payload
                    if payload.get("node") in ("done", "error"):
                        break
    except Exception as exc:
        yield {"node": "error", "data": {"__error__": f"Cannot reach Chiro API at {API_BASE}. {exc}"}}


def render_status_sidebar() -> None:
    with st.sidebar:
        st.header("Model Status")
        models = fetch_models()
        if models:
            for m in models:
                icon = "🟢" if m.get("loaded") else "⚪"
                api_tag = " (API)" if m.get("is_api") else ""
                st.markdown(f"{icon} **{m['id']}**{api_tag}")
        else:
            st.warning("Cannot reach API server")

        st.divider()
        st.header("Recent History")
        history = fetch_history()
        if history:
            for rec in history:
                passed_icon = "✅" if rec.get("passed") else "❌"
                st.markdown(
                    f"{passed_icon} `{rec.get('model_used', '?')}` — "
                    f"{rec.get('description', '')[:60]}…"
                )
        else:
            st.caption("No history yet")
