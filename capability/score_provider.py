import logging
from dataclasses import dataclass, field
from typing import Optional

from benchmarking.benchmark_store import BenchmarkStore
from capability.config import ScoreProviderConfig, load_score_provider_config
from core.state import Subtask
from memory.chroma_store import ChromaStore
from registry.model_registry import ModelRegistry

logger = logging.getLogger(__name__)


@dataclass
class CapabilityScore:
    model_id: str
    capability: str
    value: float
    prior: float
    prior_available: bool
    benchmark: Optional[float]
    benchmark_n: int
    history: Optional[float]
    history_n: int
    confidence: float
    source_mix: dict[str, float] = field(default_factory=dict)


class CapabilityScoreProvider:
    """Single source of truth for "how good is model X at capability Y",
    blending three evidence sources by sample count:

        registry/models.yaml prior       (always available, weakest)
        benchmarking/benchmark_store.py  (measured benchmark results)
        ChromaDB runtime history         (memory/chroma_store.py)

    w_bench   = n_bench   / (n_bench   + K)
    w_history = n_history / (n_history + K)
    value     = w_history * history
              + (1 - w_history) * (w_bench * benchmark + (1 - w_bench) * prior)

    Zero benchmark/history data degrades exactly to the prior — this is
    what keeps router behavior unchanged once this provider is wired in
    (a later phase, not this one).

    One instance = one request scope. All three evidence lookups are
    cached on the instance for its lifetime; construct a fresh provider
    (or call clear_cache()) per request/routing decision."""

    def __init__(
        self,
        model_registry: Optional[ModelRegistry] = None,
        benchmark_store: Optional[BenchmarkStore] = None,
        chroma_store: Optional[ChromaStore] = None,
        config: Optional[ScoreProviderConfig] = None,
    ) -> None:
        self._registry = model_registry or ModelRegistry()
        self._bench = benchmark_store or BenchmarkStore()
        self._chroma = chroma_store
        self._chroma_unavailable = False
        self._config = config or load_score_provider_config()

        self._score_cache: dict[tuple[str, str], CapabilityScore] = {}
        self._bench_pair_cache: dict[tuple[str, str], tuple[Optional[float], int]] = {}
        self._bench_rows_cache: Optional[list[dict]] = None
        self._history_cache: dict[str, list] = {}

    def clear_cache(self) -> None:
        self._score_cache.clear()
        self._bench_pair_cache.clear()
        self._bench_rows_cache = None
        self._history_cache.clear()

    def effective(self, model_id: str, capability: str) -> CapabilityScore:
        key = (model_id, capability)
        if key in self._score_cache:
            return self._score_cache[key]

        prior, prior_available = self._prior(model_id, capability)
        bench_score, bench_n = self._benchmark(model_id, capability)
        hist_score, hist_n = self._history(model_id, capability)

        k = self._config.evidence_k
        w_bench = bench_n / (bench_n + k) if bench_n else 0.0
        w_hist = hist_n / (hist_n + k) if hist_n else 0.0

        blended_no_history = w_bench * (bench_score or 0.0) + (1 - w_bench) * prior
        value = w_hist * (hist_score or 0.0) + (1 - w_hist) * blended_no_history
        value = round(min(1.0, max(0.0, value)), 4)

        total_n = bench_n + hist_n
        confidence = round(total_n / (total_n + k), 4) if total_n else 0.0

        source_mix = {
            "history": round(w_hist, 4),
            "benchmark": round((1 - w_hist) * w_bench, 4),
            "prior": round((1 - w_hist) * (1 - w_bench), 4),
        }

        score = CapabilityScore(
            model_id=model_id,
            capability=capability,
            value=value,
            prior=prior,
            prior_available=prior_available,
            benchmark=bench_score,
            benchmark_n=bench_n,
            history=hist_score,
            history_n=hist_n,
            confidence=confidence,
            source_mix=source_mix,
        )
        self._score_cache[key] = score
        return score

    # -- evidence sources -----------------------------------------------

    def _prior(self, model_id: str, capability: str) -> tuple[float, bool]:
        try:
            model = self._registry.get(model_id)
        except KeyError:
            return 0.0, False
        raw = model.capabilities.get(capability)
        if raw is None:
            return 0.0, False
        # Same 0-10 -> 0-1 normalization router/scoring_engine.py already
        # applies, kept consistent in case a declared prior ever uses it.
        normalized = raw / 10.0 if raw > 1.0 else raw
        return normalized, True

    def _benchmark(self, model_id: str, capability: str) -> tuple[Optional[float], int]:
        key = (model_id, capability)
        if key in self._bench_pair_cache:
            return self._bench_pair_cache[key]

        rows = [
            r for r in self._all_bench_rows()
            if r["model_id"] == model_id and r["capability"] == capability
        ]
        if not rows:
            result: tuple[Optional[float], int] = (None, 0)
        else:
            total_n = sum(r["n"] for r in rows)
            total_pass = sum(r["pass_count"] for r in rows)
            result = (round(total_pass / total_n, 4), total_n) if total_n else (None, 0)

        self._bench_pair_cache[key] = result
        return result

    def _all_bench_rows(self) -> list[dict]:
        if self._bench_rows_cache is None:
            self._bench_rows_cache = self._bench.all_results()
        return self._bench_rows_cache

    def _history(self, model_id: str, capability: str) -> tuple[Optional[float], int]:
        records = self._similar_history_records(capability)
        relevant = [r for r in records if r.model_used == model_id]
        if not relevant:
            return None, 0
        total_weight = sum(r.similarity for r in relevant)
        if total_weight == 0.0:
            return None, 0
        weighted = sum(r.similarity * float(r.passed) for r in relevant) / total_weight
        return round(weighted, 4), len(relevant)

    def _similar_history_records(self, capability: str) -> list:
        if capability in self._history_cache:
            return self._history_cache[capability]

        store = self._get_chroma_store()
        if store is None:
            self._history_cache[capability] = []
            return []

        probe = Subtask(id=f"capability-probe-{capability}", description=capability.replace("_", " "))
        records = store.query_similar(probe, k=self._config.history_k)
        self._history_cache[capability] = records
        return records

    def _get_chroma_store(self):
        if self._chroma is not None:
            return self._chroma
        if self._chroma_unavailable:
            return None
        try:
            self._chroma = ChromaStore()
            return self._chroma
        except Exception:
            logger.warning("ChromaDB unavailable — capability history disabled for this provider instance")
            self._chroma_unavailable = True
            return None
