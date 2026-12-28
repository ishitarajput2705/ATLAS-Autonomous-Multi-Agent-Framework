from agents.base import BaseAgent


class CodingAgent(BaseAgent):
    """Code generation, debugging, refactoring, API development, architecture
    implementation. Never hardcodes a model — requests code_generation
    capability from Router."""

    name = "CodingAgent"
    capability = "code_generation"
    prompt_file = "coding.md"
