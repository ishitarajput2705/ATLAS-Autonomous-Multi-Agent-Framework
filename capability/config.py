from pathlib import Path

import yaml
from pydantic import BaseModel

_DEFAULT_CONFIG_PATH = Path(__file__).parent.parent / "configs" / "benchmarks.yaml"


class ScoreProviderConfig(BaseModel):
    """Blend constants for CapabilityScoreProvider. `evidence_k` is the K in
    n/(n+K) — how many samples it takes for measured evidence to outweigh
    the declared prior. `history_k` is how many ChromaDB records to pull
    per capability probe query (memory/chroma_store.py:query_similar)."""

    evidence_k: float = 10.0
    history_k: int = 20


def load_score_provider_config(path: Path = _DEFAULT_CONFIG_PATH) -> ScoreProviderConfig:
    if not path.exists():
        return ScoreProviderConfig()
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    scoring = raw.get("scoring") or {}
    return ScoreProviderConfig(**scoring)
