"""Explicit entry point for running benchmark suites.

Benchmarks cost real local compute (and real money once `--include-api` is
passed), so they are never triggered by importing the app, serving `/query`,
or starting discovery: configs/benchmarks.yaml keeps `auto_run.local_on_startup`
and `auto_run.cloud` false, and nothing under app/ or core/ imports this
module. A human runs it:

    uv run python -m benchmarking.cli --list
    uv run python -m benchmarking.cli --capability planning
    uv run python -m benchmarking.cli --model gemma3 --dry-run
    uv run python -m benchmarking.cli --include-api --model gpt-4o-mini

Results land in benchmarking/benchmark_store.py, where
capability/score_provider.py blends them over the registry/models.yaml priors.
"""
import argparse
import asyncio
import logging
from pathlib import Path

from benchmarking.benchmark_store import BenchmarkStore
from benchmarking.budget_guard import BudgetGuard
from benchmarking.config import load_benchmark_config
from benchmarking.runner import SuiteResult, run_cohort
from benchmarking.suite import BenchmarkSuite, load_suites
from discovery.model_candidate import ModelCandidate
from registry.model_registry import ModelInfo, ModelRegistry

logger = logging.getLogger(__name__)

_SUITES_DIR = Path(__file__).parent / "suites"


def select_suites(
    suites: list[BenchmarkSuite],
    capabilities: list[str] | None = None,
    suite_ids: list[str] | None = None,
) -> list[BenchmarkSuite]:
    return [
        s for s in suites
        if (not capabilities or s.capability in capabilities)
        and (not suite_ids or s.id in suite_ids)
    ]


def select_models(
    registry: ModelRegistry, model_ids: list[str] | None = None, include_api: bool = False,
) -> list[ModelInfo]:
    """Local models only unless --include-api. `routing_excluded` models stay
    benchmarkable on purpose: a model can be excluded from routing (no API key
    configured yet) and still be worth measuring when explicitly named."""
    models = registry.all_models_including_excluded()
    if model_ids:
        return [m for m in models if m.id in model_ids]
    return [m for m in models if include_api or not m.is_api]


def _candidate(model: ModelInfo) -> ModelCandidate:
    return ModelCandidate(
        id=model.id,
        backend=model.backend,
        is_api=model.is_api,
        cost_per_1k_tokens=model.cost_per_1k_tokens,
        context_length=model.context_length,
        origin="cloud_catalog" if model.is_api else "ollama_discovered",
        declared=True,
        declared_id=model.id,
    )


def _fresh(store: BenchmarkStore, model: ModelInfo, suite: BenchmarkSuite, config: dict) -> bool:
    ttl = config.get("ttl_days", {})
    ttl_days = ttl.get("cloud", 30) if model.is_api else ttl.get("local", 14)
    return not store.is_stale(model.id, suite.id, suite.version, digest=None, ttl_days=ttl_days)


def run(
    registry: ModelRegistry,
    store: BenchmarkStore,
    models: list[ModelInfo],
    suites: list[BenchmarkSuite],
    config: dict | None = None,
    force: bool = False,
) -> list[SuiteResult]:
    """Runs `suites` against `models`, skipping pairs whose stored result is
    still within its TTL unless `force`, and persists everything it ran."""
    config = config or {}
    budget = config.get("budget", {})
    guard = BudgetGuard(
        max_usd_per_run=budget.get("max_usd_per_run", 0.50),
        max_usd_per_model=budget.get("max_usd_per_model", 0.15),
    )

    results: list[SuiteResult] = []
    for model in models:
        todo = [s for s in suites if force or not _fresh(store, model, s, config)]
        skipped = len(suites) - len(todo)
        if skipped:
            logger.info("%s: %d suite(s) still fresh, skipped", model.id, skipped)
        if not todo:
            continue

        candidate = _candidate(model)
        model_results = asyncio.run(
            run_cohort(
                providers_by_model={model.id: registry.get_backend(model.id)},
                candidates_by_model={model.id: candidate},
                suites=todo,
                budget_guard=guard,
            )
        )
        for result in model_results:
            suite = _by_id(todo, result.suite_id)
            store.save_result(result, cost_usd=guard.estimate_suite_cost(candidate, suite))
            logger.info(
                "%s / %s (%s): %d/%d passed, p50 %.0fms",
                result.model_id, result.suite_id, result.capability,
                result.pass_count, result.n, result.latency_p50_ms,
            )
        results.extend(model_results)
    return results


def _by_id(suites: list[BenchmarkSuite], suite_id: str) -> BenchmarkSuite:
    return next(s for s in suites if s.id == suite_id)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="benchmarking.cli", description=__doc__.splitlines()[0])
    parser.add_argument("--capability", action="append", help="only suites for this capability (repeatable)")
    parser.add_argument("--suite", action="append", help="only this suite id (repeatable)")
    parser.add_argument("--model", action="append", help="only this model id (repeatable)")
    parser.add_argument("--include-api", action="store_true", help="also benchmark API models (spends money)")
    parser.add_argument("--force", action="store_true", help="re-run suites whose stored result is still fresh")
    parser.add_argument("--dry-run", action="store_true", help="print the model x suite matrix, run nothing")
    parser.add_argument("--list", action="store_true", help="list available suites and exit")
    parser.add_argument("--suites-dir", type=Path, default=_SUITES_DIR)
    parser.add_argument("--db", type=Path, default=None, help="benchmark store path (default: data/benchmarks.db)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    suites = select_suites(load_suites(args.suites_dir), args.capability, args.suite)
    if args.list:
        for suite in suites:
            logger.info("%-28s %-22s %d case(s)", suite.id, suite.capability, len(suite.cases))
        return 0
    if not suites:
        logger.error("No suites matched")
        return 1

    registry = ModelRegistry()
    models = select_models(registry, args.model, args.include_api)
    if not models:
        logger.error("No models matched")
        return 1

    if args.dry_run:
        for model in models:
            for suite in suites:
                logger.info("%s x %s (%s)", model.id, suite.id, suite.capability)
        return 0

    store = BenchmarkStore(args.db) if args.db else BenchmarkStore()
    results = run(registry, store, models, suites, load_benchmark_config(), force=args.force)
    logger.info("Ran %d suite result(s)", len(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
