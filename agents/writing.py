from agents.base import BaseAgent


class WritingAgent(BaseAgent):
    """Documentation, README, blogs, prompts, markdown."""

    name = "WritingAgent"
    capability = "instruction_following"
    prompt_file = "writing.md"
