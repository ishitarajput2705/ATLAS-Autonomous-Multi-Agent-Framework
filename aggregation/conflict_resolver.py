import difflib
from dataclasses import dataclass, field

from aggregation.context_builder import TaskContext

_DUPLICATE_RATIO = 0.9
_CONFLICT_RATIO = 0.5


@dataclass
class ConflictResolution:
    kept: list[TaskContext]
    duplicates_removed: list[TaskContext] = field(default_factory=list)
    conflicts: list[tuple[TaskContext, TaskContext]] = field(default_factory=list)


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def resolve(ranked_contexts: list[TaskContext]) -> ConflictResolution:
    """Pairwise text-similarity scan over outputs already sorted by
    confidence (output_ranker.rank) — on a near-duplicate pair, the earlier
    (higher-confidence) item always wins, so the loser is always the later
    one in this input order. ponytail: O(n^2) scan, fine for typical
    subtask counts (<20); swap for embedding similarity if that changes."""
    kept_ids = {c.task_id for c in ranked_contexts}
    duplicates_removed: list[TaskContext] = []
    conflicts: list[tuple[TaskContext, TaskContext]] = []

    for i, a in enumerate(ranked_contexts):
        for b in ranked_contexts[i + 1:]:
            if a.task_id not in kept_ids or b.task_id not in kept_ids:
                continue
            ratio = _similarity(a.output, b.output)
            if ratio >= _DUPLICATE_RATIO:
                kept_ids.discard(b.task_id)
                duplicates_removed.append(b)
            elif ratio >= _CONFLICT_RATIO:
                conflicts.append((a, b))

    kept = [c for c in ranked_contexts if c.task_id in kept_ids]
    return ConflictResolution(kept=kept, duplicates_removed=duplicates_removed, conflicts=conflicts)
