from agents.base import BaseAgent
from agents.coding import CodingAgent
from agents.math import MathAgent
from agents.planning import PlanningAgent
from agents.reasoning import ReasoningAgent
from agents.research import ResearchAgent
from agents.writing import WritingAgent
from core.state import Subtask

# Subtask.required_capabilities dominant key -> registry name.
_CAPABILITY_AGENT = {
    "code_generation": "coding",
    "math": "math",
    "reasoning": "reasoning",
    "analysis": "reasoning",
    "factuality": "research",
    "summarization": "research",
    "instruction_following": "writing",
}

# Rule-based fallback used when a subtask carries no required_capabilities,
# or an unmapped one. A future version could replace this with LLM-based
# classification.
_AGENT_KEYWORDS = {
    "coding": {"code", "python", "api", "bug", "refactor"},
    "research": {"explain", "research", "summary", "document"},
    "writing": {"blog", "readme", "email", "markdown"},
    "reasoning": {"solve", "logic", "reason", "algorithm"},
    "math": {"math", "equation", "calculate"},
}

_DEFAULT_AGENT = "reasoning"  # ponytail: generalist fallback for ambiguous subtasks


class UnknownAgentError(KeyError):
    pass


class AgentRegistry:
    """Registers, retrieves, and selects logical agents. MetaAgent must
    never instantiate a concrete agent directly — always through this."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, name: str, agent: BaseAgent) -> None:
        self._agents[name] = agent

    def get(self, name: str) -> BaseAgent:
        try:
            return self._agents[name]
        except KeyError:
            raise UnknownAgentError(f"No agent registered for '{name}'") from None

    def capabilities(self) -> dict[str, str]:
        return {name: agent.capability for name, agent in self._agents.items()}

    def get_for_subtask(self, subtask: Subtask) -> BaseAgent:
        return self.get(self._select_name(subtask))

    def _select_name(self, subtask: Subtask) -> str:
        if subtask.required_capabilities:
            dominant = max(subtask.required_capabilities.items(), key=lambda kv: kv[1])[0]
            if dominant in _CAPABILITY_AGENT:
                return _CAPABILITY_AGENT[dominant]

        text = subtask.description.lower()
        for name, keywords in _AGENT_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return name

        return _DEFAULT_AGENT


default_registry = AgentRegistry()
default_registry.register("coding", CodingAgent())
default_registry.register("research", ResearchAgent())
default_registry.register("writing", WritingAgent())
default_registry.register("reasoning", ReasoningAgent())
default_registry.register("math", MathAgent())
default_registry.register("planning", PlanningAgent())
