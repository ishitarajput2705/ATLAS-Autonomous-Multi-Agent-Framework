from agents.base import BaseAgent


class ReasoningAgent(BaseAgent):
    """Logic, planning, structured thinking, problem solving. Also the
    generalist fallback when a subtask doesn't clearly map to another
    specialist (see agents/registry.py:_DEFAULT_AGENT)."""

    name = "ReasoningAgent"
    capability = "reasoning"
    prompt_file = "reasoning.md"
