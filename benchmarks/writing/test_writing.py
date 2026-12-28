import pytest
from core.state import Subtask
from registry.model_registry import ModelRegistry
from router.capability_router import CapabilityRouter
from router.routing_policy import RoutingPolicy


def test_writing_capability_benchmark():
    registry = ModelRegistry()
    router = CapabilityRouter(model_registry=registry)

    task = Subtask(
        id="bench_writing_1",
        description="Draft an executive summary of macroeconomic market trends",
        required_capabilities={"instruction_following": 0.90, "clarity": 0.85, "markdown": 0.80},
    )

    result = router.route_detailed(task, policy=RoutingPolicy.BALANCED)
    assert result.selected_model is not None
    assert "instruction_following" in result.capabilities_matched
