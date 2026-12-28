"""Controlled capability vocabulary for planner output.

The router scores a subtask against capabilities models actually declare
(registry/models.yaml). A planner is free to invent domain words —
"architecture", "security_analysis" — and every one of them scores 0.0 in
router/scoring_engine.py, pulling the weighted capability fit below
thresholds.yaml:min_capability_score and making the task unroutable. This
module maps invented names onto the vocabulary, and drops what cannot be
mapped so it never reaches the router as a silent zero.

Vocabulary and aliases are data (configs/capabilities.yaml), not code.
"""
import logging
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

_CONFIG_PATH = Path(__file__).parent.parent / "configs" / "capabilities.yaml"

_cache: tuple[set[str], dict[str, list[str]]] | None = None


def _load() -> tuple[set[str], dict[str, list[str]]]:
    global _cache
    if _cache is None:
        raw: dict = {}
        if _CONFIG_PATH.exists():
            with open(_CONFIG_PATH, encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
        vocabulary = {_key(name) for name in raw.get("vocabulary") or []}
        aliases = {
            _key(name): [_key(t) for t in targets if _key(t) in vocabulary]
            for name, targets in (raw.get("aliases") or {}).items()
        }
        _cache = (vocabulary, {k: v for k, v in aliases.items() if v})
    return _cache


def _key(name: str) -> str:
    return str(name).strip().lower().replace(" ", "_").replace("-", "_")


def vocabulary() -> set[str]:
    return set(_load()[0])


def aliases() -> dict[str, list[str]]:
    return dict(_load()[1])


def normalize(capabilities: dict[str, float]) -> dict[str, float]:
    """Map requested capabilities onto the controlled vocabulary. Aliases
    expand to their targets (keeping the strongest weight when two requested
    names collide); anything unmapped is dropped with a DEBUG note rather
    than passed through to be scored 0.0."""
    known, alias_map = _load()
    resolved: dict[str, float] = {}
    for name, weight in capabilities.items():
        key = _key(name)
        targets = [key] if key in known else alias_map.get(key, [])
        if not targets:
            logger.debug("Dropping unsupported capability %r (not in vocabulary)", name)
            continue
        for target in targets:
            resolved[target] = max(resolved.get(target, 0.0), weight)
    return resolved
