from dataclasses import dataclass

from execution.task_result import TaskResult, TaskStatus


@dataclass(frozen=True)
class TaskContext:
    """One successful task's contribution to the Aggregator's global
    context — each Logical Agent only ever saw its own subtask; this is
    where the whole picture gets assembled."""

    task_id: str
    agent: str
    output: str
    confidence: float
    order: int


def build_context(results: dict[str, TaskResult], execution_order: list[str]) -> list[TaskContext]:
    """Only successful, non-empty outputs enter the Aggregator's context —
    failed tasks are Reflection's concern (the Aggregator's own "Important
    Rule": it combines, it never judges correctness). Ordered by
    `execution_order` (dependency order from ExecutionPlan), never by
    completion time."""
    contexts = []
    for position, task_id in enumerate(execution_order):
        result = results.get(task_id)
        if result is None or result.status != TaskStatus.SUCCESS or not result.output:
            continue
        contexts.append(TaskContext(
            task_id=task_id,
            agent=result.agent,
            output=result.output,
            confidence=result.metadata.get("confidence", 0.5),
            order=position,
        ))
    return contexts
