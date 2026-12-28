from agents.base import BaseAgent


class MathAgent(BaseAgent):
    """Calculations, symbolic reasoning, formulas."""

    name = "MathAgent"
    capability = "math"
    prompt_file = "math.md"
