from agents.base import BaseAgent
from core.state import Subtask
from meta.planner_interface import DefaultPlanner
from providers.base import BaseProvider


class PlanningAgent(BaseAgent):
    """Wraps the existing Planner (core/planner.py, via PlannerInterface) —
    the planner becomes an implementation detail behind this agent. Does not
    replace or reimplement core/planner.py."""

    name = "PlanningAgent"
    capability = "planning"
    prompt_file = "planning.md"

    def __init__(self) -> None:
        self._planner = DefaultPlanner()

    async def plan(
        self, user_query: str, backend: BaseProvider, allow_decomposition: bool = True
    ) -> list[Subtask]:
        return await self._planner.plan(user_query, backend, allow_decomposition)
