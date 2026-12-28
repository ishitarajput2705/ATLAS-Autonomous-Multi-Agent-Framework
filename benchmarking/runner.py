import asyncio
import time
from dataclasses import dataclass, field

from benchmarking.budget_guard import BudgetGuard
from benchmarking.graders import grade
from benchmarking.suite import BenchmarkCase, BenchmarkSuite
from discovery.model_candidate import ModelCandidate
from providers.base import BaseProvider


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    latency_s: float
    output: str
    error: str | None = None


@dataclass
class SuiteResult:
    suite_id: str
    suite_version: int
    capability: str
    model_id: str
    case_results: list[CaseResult] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.case_results)

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.case_results if c.passed)

    @property
    def score(self) -> float:
        return self.pass_count / self.n if self.n else 0.0

    @property
    def latency_p50_ms(self) -> float:
        if not self.case_results:
            return 0.0
        latencies = sorted(c.latency_s for c in self.case_results)
        return round(latencies[len(latencies) // 2] * 1000, 1)


async def _run_case(provider: BaseProvider, case: BenchmarkCase) -> CaseResult:
    start = time.perf_counter()
    try:
        output = await asyncio.wait_for(
            provider.generate(case.prompt, max_tokens=case.max_tokens),
            timeout=case.timeout,
        )
    except Exception as exc:
        return CaseResult(
            case_id=case.id,
            passed=False,
            latency_s=time.perf_counter() - start,
            output="",
            error=f"{type(exc).__name__}: {exc}",
        )
    latency = time.perf_counter() - start
    passed = grade(case.grader, output, case.expected)
    return CaseResult(case_id=case.id, passed=passed, latency_s=latency, output=output)


async def run_suite(provider: BaseProvider, suite: BenchmarkSuite, model_id: str) -> SuiteResult:
    result = SuiteResult(
        suite_id=suite.id, suite_version=suite.version, capability=suite.capability, model_id=model_id,
    )
    for case in suite.cases:
        result.case_results.append(await _run_case(provider, case))
    return result


async def run_cohort(
    providers_by_model: dict[str, BaseProvider],
    candidates_by_model: dict[str, ModelCandidate],
    suites: list[BenchmarkSuite],
    budget_guard: BudgetGuard | None = None,
) -> list[SuiteResult]:
    """Model-major: exhausts every suite for one model before moving to the
    next, so a locally-loaded model is warmed once instead of once per
    suite. `candidates_by_model` is only needed when `budget_guard` is set
    (cost is looked up on the candidate, not the provider)."""
    results: list[SuiteResult] = []
    for model_id, provider in providers_by_model.items():
        candidate = candidates_by_model.get(model_id)
        for suite in suites:
            if budget_guard and candidate:
                budget_guard.check(candidate, suite)
            results.append(await run_suite(provider, suite, model_id))
            if budget_guard and candidate:
                budget_guard.record_spend(model_id, budget_guard.estimate_suite_cost(candidate, suite))
    return results
