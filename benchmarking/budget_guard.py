from benchmarking.suite import BenchmarkSuite
from discovery.model_candidate import ModelCandidate


class BudgetExceeded(Exception):
    pass


class BudgetGuard:
    """Estimate-then-spend guard for benchmark runs. Local (cost_per_1k=0)
    models always pass — this exists to keep cloud benchmarking from
    surprising anyone with a bill, never to gate local compute."""

    def __init__(self, max_usd_per_run: float = 0.50, max_usd_per_model: float = 0.15) -> None:
        self.max_usd_per_run = max_usd_per_run
        self.max_usd_per_model = max_usd_per_model
        self._spent_total = 0.0
        self._spent_by_model: dict[str, float] = {}

    def estimate_suite_cost(self, candidate: ModelCandidate, suite: BenchmarkSuite) -> float:
        if not candidate.is_api or candidate.cost_per_1k_tokens == 0.0:
            return 0.0
        # Rough token estimate: prompt chars/4 (existing heuristic in
        # providers/base.py:estimate_tokens) plus the case's max output.
        tokens = sum(len(c.prompt) // 4 + c.max_tokens for c in suite.cases)
        return round((candidate.cost_per_1k_tokens / 1000.0) * tokens, 6)

    def check(self, candidate: ModelCandidate, suite: BenchmarkSuite) -> None:
        """Raises BudgetExceeded BEFORE any call is made if running this
        suite against this model would breach either cap."""
        estimated = self.estimate_suite_cost(candidate, suite)
        model_spent = self._spent_by_model.get(candidate.id, 0.0)
        if model_spent + estimated > self.max_usd_per_model:
            raise BudgetExceeded(
                f"'{candidate.id}' would exceed per-model cap "
                f"(${model_spent + estimated:.4f} > ${self.max_usd_per_model})"
            )
        if self._spent_total + estimated > self.max_usd_per_run:
            raise BudgetExceeded(
                f"Run would exceed total budget "
                f"(${self._spent_total + estimated:.4f} > ${self.max_usd_per_run})"
            )

    def record_spend(self, model_id: str, usd: float) -> None:
        self._spent_total += usd
        self._spent_by_model[model_id] = self._spent_by_model.get(model_id, 0.0) + usd
