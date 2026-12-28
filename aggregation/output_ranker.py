from aggregation.context_builder import TaskContext


def score(context: TaskContext) -> float:
    """Spec calls for confidence + verifier score; no verifier score exists
    on TaskResult yet (ParallelExecutor doesn't run Validation — that's a
    later phase), so confidence is the whole signal for now. ponytail:
    extend once a validation phase adds verifier_score to
    TaskResult.metadata."""
    return context.confidence


def rank(contexts: list[TaskContext]) -> list[TaskContext]:
    """Higher-confidence outputs first. Used to decide which side of a
    near-duplicate/conflict wins (conflict_resolver.py) — NOT the final
    response order, which stays dependency-based (context_builder.py)."""
    return sorted(contexts, key=score, reverse=True)
