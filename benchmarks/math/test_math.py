import pytest
from core.state import Subtask
from registry.model_registry import ModelRegistry
from router.capability_router import CapabilityRouter
from router.routing_policy import RoutingPolicy


def test_math_capability_benchmark():
    registry = ModelRegistry()
    router = CapabilityRouter(model_registry=registry)

    task = Subtask(
        id="bench_math_1",
        description="Calculate eigenvalues and solve differential equation system",
        required_capabilities={"math": 0.95, "reasoning": 0.85},
    )

    result = router.route_detailed(task, policy=RoutingPolicy.BALANCED)
    assert result.selected_model is not None
    assert "math" in result.capabilities_matched
