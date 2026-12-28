import json
import logging
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from capability.vocabulary import normalize as _normalize_capabilities
from providers.base import BaseProvider
from core.state import Subtask

logger = logging.getLogger(__name__)

_THRESHOLDS_PATH = Path(__file__).parent.parent / "configs" / "thresholds.yaml"
_DEFAULT_PLANNER_MAX_TOKENS = 2048

_FEW_SHOT_PATH = Path(__file__).parent.parent / "prompts" / "planner_fewshot.md"
_FEW_SHOT = _FEW_SHOT_PATH.read_text(encoding="utf-8")

_STRICT_SUFFIX = (
    "\n\nReturn ONLY the JSON array. No markdown, no explanation, no extra text."
)

# Appended when meta/complexity.py rated the query SIMPLE, so the complexity
# estimate actually reaches the planner instead of being computed and dropped.
_SINGLE_TASK_SUFFIX = (
    "\n\nThis query is simple: return exactly ONE subtask covering it. Do not split it."
)

# Fallback budget: the planner failed, so the real size of the task is
# unknown — give the executor room for a full answer rather than the
# 256-token per-subtask default.
_FALLBACK_EXPECTED_TOKENS = 1024

# Bound on the planner-output excerpt in DEBUG failure logs. The excerpt is
# the model's own JSON attempt, never the prompt (which would carry the
# few-shot template) and never credentials.
_EXCERPT_CHARS = 400

_planner_max_tokens: int | None = None


def _load_planner_max_tokens() -> int:
    """Planner generation budget from configs/thresholds.yaml — tunables are
    data, not code. Cached; missing file/key falls back to the default."""
    global _planner_max_tokens
    if _planner_max_tokens is None:
        cfg: dict = {}
        if _THRESHOLDS_PATH.exists():
            with open(_THRESHOLDS_PATH, encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        _planner_max_tokens = int(cfg.get("planner_max_tokens", _DEFAULT_PLANNER_MAX_TOKENS))
    return _planner_max_tokens


def _strip_fences(raw: str) -> str:
    return re.sub(r"```[a-z]*\n?", "", raw).replace("```", "")


def _complete_objects(fragment: str) -> list[dict]:
    """Deterministic scan for complete top-level `{...}` objects in an array
    fragment the JSON parser rejected. Tracks string state, escapes and brace
    depth, so braces inside strings and nested objects/arrays are not treated
    as boundaries. A truncated trailing object never closes and is dropped;
    an individually malformed object fails json.loads and is skipped."""
    objects: list[dict] = []
    depth = 0
    start: int | None = None
    in_string = False
    escaped = False

    for i, ch in enumerate(fragment):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    parsed = json.loads(fragment[start:i + 1])
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, dict):
                    objects.append(parsed)
                start = None
    return objects


def _json_items(cleaned: str) -> list[dict]:
    """Best-effort extraction of subtask dicts from a raw model reply.
    Accepts a JSON array, a single JSON object, or either wrapped in prose.
    A truncated array (the planner hitting its token budget mid-object) is
    salvaged object by object rather than discarded whole.
    Raises ValueError when nothing JSON-shaped is present."""
    array_error = ""
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start != -1:
        if end > start:
            try:
                parsed = json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError as exc:
                array_error = f"malformed JSON array: {exc}"
            else:
                if isinstance(parsed, list):
                    return [item for item in parsed if isinstance(item, dict)]
        recovered = _complete_objects(cleaned[start:])
        if recovered:
            logger.debug(
                "Planner array unparseable (%s) — recovered %d complete subtask object(s)",
                array_error or "no closing bracket", len(recovered),
            )
            return recovered

    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(array_error or f"malformed JSON object: {exc}") from None
        if isinstance(parsed, dict):
            return [parsed]

    if array_error:
        raise ValueError(array_error)

    raise ValueError("no JSON array or object found in planner output")


def _capabilities(raw: Any) -> dict[str, float]:
    """Keeps only numeric capability weights, clamped to 0.0-1.0, then maps
    them onto the controlled vocabulary (configs/capabilities.yaml). A weight
    the model emitted as a string/None is dropped rather than failing the
    whole subtask; so is a capability no model declares, which would
    otherwise be scored 0.0 by the router."""
    if not isinstance(raw, dict):
        return {}
    caps: dict[str, float] = {}
    for name, weight in raw.items():
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            continue
        caps[str(name)] = min(1.0, max(0.0, float(weight)))
    return _normalize_capabilities(caps)


def _coerce(item: dict, idx: int) -> Subtask | None:
    """Rebuilds one subtask from a partially-valid planner item. Only a
    missing/empty description is unrecoverable — everything else falls back
    to the Subtask defaults."""
    description = str(item.get("description") or "").strip()
    if not description:
        return None

    expected = item.get("expected_tokens")
    depends_on = item.get("depends_on")
    try:
        return Subtask(
            id=str(item.get("id") or f"s{idx}"),
            description=description,
            required_capabilities=_capabilities(item.get("required_capabilities")),
            expected_tokens=int(expected) if isinstance(expected, (int, float)) else 256,
            depends_on=[str(d) for d in depends_on] if isinstance(depends_on, list) else [],
        )
    except (ValidationError, ValueError, TypeError) as exc:
        logger.warning("Planner item %d unusable, dropped: %s", idx, exc)
        return None


def _parse(raw: str) -> list[Subtask]:
    """Raises ValueError if not a single usable subtask survives; individual
    malformed items are dropped so one bad entry never costs the whole plan."""
    items = _json_items(_strip_fences(raw))
    subtasks = [s for i, item in enumerate(items) if (s := _coerce(item, i)) is not None]
    if not subtasks:
        raise ValueError("planner output contained no usable subtask")
    if len(subtasks) < len(items):
        logger.warning(
            "Planner output partially recovered: %d/%d subtasks usable", len(subtasks), len(items)
        )
    return subtasks


def _fallback(user_query: str) -> list[Subtask]:
    """Single subtask carrying the query verbatim and NO required
    capabilities: a failed parse says nothing about what the task needs, so
    claiming a capability here (the old `instruction_following: 0.5`) sent
    every unparsed query to WritingAgent regardless of its real shape. Empty
    capabilities let the existing fallbacks do their job —
    agents/registry.py keyword matching for agent choice, and
    router/capability_registry.py's keyword profiles for routing."""
    logger.warning("Planner fallback engaged — routing by description keywords instead")
    return [
        Subtask(
            id="s0",
            description=user_query,
            required_capabilities={},
            expected_tokens=_FALLBACK_EXPECTED_TOKENS,
        )
    ]


def _log_plan(subtasks: list[Subtask], allow_decomposition: bool = True) -> list[Subtask]:
    """Observability: which subtasks a request was decomposed into, and what
    each one asks the router for. Descriptions are user content, so they stay
    at DEBUG — INFO carries only ids, capabilities and token budgets, which is
    what is needed to explain a routing decision after the fact."""
    logger.info("Plan: %d subtask(s)", len(subtasks))
    if not allow_decomposition and len(subtasks) > 1:
        logger.warning(
            "Query rated SIMPLE but planner returned %d subtasks — keeping the planner's split",
            len(subtasks),
        )
    for st in subtasks:
        caps = ", ".join(f"{c}={w:.2f}" for c, w in sorted(st.required_capabilities.items()))
        logger.info(
            "  %s | capabilities: %s | expected_tokens=%d",
            st.id, caps or "none (keyword routing)", st.expected_tokens,
        )
        logger.debug("  %s description: %s", st.id, st.description)
    return subtasks


def _log_parse_failure(attempt: int, raw: str, exc: Exception) -> None:
    """Why a plan was discarded, at DEBUG only: `raw` is model output derived
    from the user's query, so it never reaches INFO, and only a bounded
    excerpt is emitted. `recoverable` distinguishes "the model wrote no usable
    JSON at all" from "it wrote subtasks this parse still could not use"."""
    if not logger.isEnabledFor(logging.DEBUG):
        return
    cleaned = _strip_fences(raw)
    start = cleaned.find("[")
    recovered = _complete_objects(cleaned[start:]) if start != -1 else []
    logger.debug(
        "Planner parse failed (attempt %d): reason=%s output_chars=%d "
        "recoverable=%s recoverable_count=%d excerpt=%r",
        attempt,
        exc,
        len(raw),
        bool(recovered),
        len(recovered),
        cleaned[:_EXCERPT_CHARS],
    )


async def plan(
    user_query: str, backend: BaseProvider, allow_decomposition: bool = True
) -> list[Subtask]:
    """`allow_decomposition=False` (a SIMPLE query, per meta/complexity.py)
    asks the planner for a single subtask. It steers the planner rather than
    truncating its output — a planner that still splits is logged, not
    silently overruled."""
    prompt = _FEW_SHOT + user_query
    if not allow_decomposition:
        prompt += _SINGLE_TASK_SUFFIX
    max_tokens = _load_planner_max_tokens()
    attempts = (prompt, prompt + _STRICT_SUFFIX)
    for attempt, attempt_prompt in enumerate(attempts, start=1):
        raw = ""
        try:
            raw = await backend.generate(attempt_prompt, max_tokens=max_tokens)
            return _log_plan(_parse(raw), allow_decomposition)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            is_last = attempt == len(attempts)
            logger.warning(
                "Planner parse failed (attempt %d)%s: %s",
                attempt, " — using fallback" if is_last else "", exc,
            )
            _log_parse_failure(attempt, raw, exc)

    return _log_plan(_fallback(user_query))
