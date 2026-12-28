from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Coroutine

from core.executor import execute as _default_execute

if TYPE_CHECKING:
    from core.router import Router
    from core.state import ExecutionResult, Subtask
    from registry.model_registry import ModelInfo, ModelRegistry
    from registry.tool_registry import ToolRegistry
    from router.routing_policy import RoutingPolicy
    from router.routing_result import RoutingResult

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

ExecuteFn = Callable[..., Coroutine[Any, Any, "ExecutionResult"]]


class BaseAgent:
    """Owns a responsibility (coding/research/...), never a model. Every
    concrete agent requests the best-fit model from Router per run — models
    are interchangeable, agents are the stable abstraction."""

    name: str = "BaseAgent"
    capability: str = ""
    prompt_file: str = ""

    def build_prompt(self, subtask: "Subtask") -> str:
        """This agent's own prompt (prompts/<prompt_file>), never hardcoded
        inline, prepended to the subtask description."""
        if not self.prompt_file:
            return subtask.description
        template = (_PROMPTS_DIR / self.prompt_file).read_text(encoding="utf-8").strip()
        return f"{template}\n\n{subtask.description}"

    def prepare(self, subtask: "Subtask", dep_outputs: dict | None = None) -> "Subtask":
        return subtask.model_copy(update={"description": self.build_prompt(subtask)})

    def pick_model(
        self,
        subtask: "Subtask",
        router: "Router",
        allow_api: bool = False,
        policy: "RoutingPolicy | str | None" = None,
    ) -> "ModelInfo":
        """Requests the best model from Router. Router's scoring logic is
        untouched — this agent just owns *which* Router call happens.

        The agent name travels with the request so the capability registry
        resolves *this* agent's profile. Without it the registry falls back to
        guessing from the subtask description, so a CodingAgent could be scored
        against the writing profile because the description happened to say
        "document".

        `policy` is the caller's scoped routing constraint (see
        core/router.py:task_routing_policy); None keeps the router's default."""
        return router.route(
            subtask, allow_api=allow_api, agent_name=self.name, policy=policy
        )

    def pick_model_detailed(
        self,
        subtask: "Subtask",
        router: "Router",
        allow_api: bool = False,
        policy: "RoutingPolicy | str | None" = None,
    ) -> "RoutingResult":
        """Same selection as pick_model, returning the full RoutingResult
        (provider, score, reason, capability match) instead of just the
        ModelInfo — for callers that have to report *why* a model won."""
        return router.route_detailed(
            subtask, allow_api=allow_api, agent_name=self.name, policy=policy
        )

    async def run(
        self,
        subtask: "Subtask",
        model_id: str,
        registry: "ModelRegistry",
        tool_registry: "ToolRegistry",
        dep_outputs: dict | None = None,
        execute_fn: ExecuteFn = _default_execute,
    ) -> "ExecutionResult":
        """Delegates to the existing core/executor.py:execute() unchanged.
        execute_fn is injectable so callers (core/graph.py) can route through
        their own patchable module-level `execute` name for tests."""
        prepared = self.prepare(subtask, dep_outputs)
        return await execute_fn(prepared, model_id, registry, tool_registry, dep_outputs)

    def validate_output(self, result: "ExecutionResult") -> bool:
        return bool(result.output and result.output.strip())

    def retry(self, subtask: "Subtask", excluded_model: str | None = None) -> "Subtask":
        excluded = list(subtask.excluded_models)
        if excluded_model and excluded_model not in excluded:
            excluded.append(excluded_model)
        return subtask.model_copy(update={"excluded_models": excluded})
