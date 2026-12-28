import pytest
from execution.execution_plan import build_execution_plan
from execution.task_graph import TaskNode
from meta.complexity import Complexity


@pytest.mark.asyncio
async def test_dag_parallel_vs_sequential_speedup():
    # Define a 3-generation diamond DAG: t0 -> (t1, t2) -> t3
    nodes = [
        TaskNode(id="t0", title="Task 0", description="Gather initial data", assigned_agent="ResearchAgent"),
        TaskNode(id="t1", title="Task 1", description="Process data partition A", assigned_agent="CodingAgent", dependencies=["t0"]),
        TaskNode(id="t2", title="Task 2", description="Process data partition B", assigned_agent="CodingAgent", dependencies=["t0"]),
        TaskNode(id="t3", title="Task 3", description="Synthesize findings", assigned_agent="WritingAgent", dependencies=["t1", "t2"]),
    ]

    plan = build_execution_plan("Benchmark prompt", Complexity.COMPLEX, nodes)
    groups = plan.execution_groups()

    assert len(groups) == 3
    assert groups[0] == ["t0"]
    assert set(groups[1]) == {"t1", "t2"}
    assert groups[2] == ["t3"]
