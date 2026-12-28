from agents.base import BaseAgent


class ResearchAgent(BaseAgent):
    """Information gathering, summarization, documentation, explanation.
    No web search yet — uses existing planner/executor tool-call path."""

    name = "ResearchAgent"
    capability = "factuality"
    prompt_file = "research.md"
