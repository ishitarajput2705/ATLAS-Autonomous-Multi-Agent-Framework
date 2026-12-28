import pytest
from core.state import Subtask
from registry.model_registry import ModelRegistry
from router.capability_router import CapabilityRouter
from router.routing_policy import RoutingPolicy


def test_reasoning_capability_benchmark():
    registry = ModelRegistry()
    router = CapabilityRouter(model_registry=registry)

    task = Subtask(
        id="bench_reasoning_1",
        description="Deduce logical conclusions from set theory axioms",
        required_capabilities={"reasoning": 0.90, "analysis": 0.85},
    )

    result = router.route_detailed(task, policy=RoutingPolicy.BALANCED)
    assert result.selected_model is not None
    assert result.score > 0.0
    assert "reasoning" in result.capabilities_matched
