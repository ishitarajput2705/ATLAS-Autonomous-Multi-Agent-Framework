import pytest
from core.state import Subtask
from registry.model_registry import ModelRegistry
from router.capability_router import CapabilityRouter
from router.routing_policy import RoutingPolicy


def test_coding_capability_benchmark():
    registry = ModelRegistry()
    router = CapabilityRouter(model_registry=registry)

    task = Subtask(
        id="bench_coding_1",
        description="Implement Red-Black Tree in Rust with unsafe pointer optimizations",
        required_capabilities={"code_generation": 0.95, "debugging": 0.85},
    )

    result = router.route_detailed(task, policy=RoutingPolicy.BALANCED)
    assert result.selected_model is not None
    assert "code_generation" in result.capabilities_matched
