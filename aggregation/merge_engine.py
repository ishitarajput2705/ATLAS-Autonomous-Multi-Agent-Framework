from dataclasses import dataclass, field

from aggregation.conflict_resolver import ConflictResolution
from aggregation.context_builder import TaskContext


@dataclass
class MergedSection:
    task_ids: list[str]
    agent: str
    heading: str
    body: str
    conflict_note: str | None = None


def merge(resolution: ConflictResolution) -> list[MergedSection]:
    """Builds one section per surviving task, in dependency order (never
    ranked/completion order — TaskContext.order is fixed by
    context_builder.py). Conflicting pairs collapse into a single section:
    the higher-confidence side's text, with a note naming the disagreeing
    source(s) — the Aggregator surfaces the disagreement, it does not
    decide who's "right" (Reflection's job, per this phase's Important
    Rule)."""
    conflict_partners: dict[str, list[TaskContext]] = {}
    for a, b in resolution.conflicts:
        conflict_partners.setdefault(a.task_id, []).append(b)
        conflict_partners.setdefault(b.task_id, []).append(a)

    ordered_kept = sorted(resolution.kept, key=lambda c: c.order)
    kept_ids = {c.task_id for c in ordered_kept}

    sections: list[MergedSection] = []
    seen: set[str] = set()
    for ctx in ordered_kept:
        if ctx.task_id in seen:
            continue

        partners = [p for p in conflict_partners.get(ctx.task_id, []) if p.task_id in kept_ids]
        if not partners:
            seen.add(ctx.task_id)
            sections.append(MergedSection(
                task_ids=[ctx.task_id], agent=ctx.agent,
                heading=f"{ctx.agent} — {ctx.task_id}", body=ctx.output,
            ))
            continue

        group = sorted([ctx, *partners], key=lambda c: c.order)
        for g in group:
            seen.add(g.task_id)
        primary = max(group, key=lambda c: c.confidence)
        others = [c for c in group if c.task_id != primary.task_id]
        note = "Conflicting information from " + ", ".join(
            f"{o.agent} ({o.task_id})" for o in others
        ) + " — showing the higher-confidence version."
        sections.append(MergedSection(
            task_ids=[c.task_id for c in group], agent=primary.agent,
            heading=f"{primary.agent} — {primary.task_id}", body=primary.output,
            conflict_note=note,
        ))

    return sections
