import asyncio
import json
import logging
import queue
import threading
from contextlib import asynccontextmanager
from typing import AsyncIterator

import uuid
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agents.registry import default_registry
from aggregation.aggregator import aggregate
from core.graph import (
    _get_meta_agent, _get_registry, _get_router, _get_tool_registry,
    _get_tracker, _load_thresholds, _run_with_meta_failover, build_graph,
    current_role_selection, resolve_role_backend,
)
from core.router import task_routing_policy
from core.logging_config import set_correlation_id, set_execution_id, setup_logging
from execution.execution_monitor import ExecutionMonitor
from execution.execution_plan import ExecutionPlan
from execution.parallel_executor import ParallelExecutor
from execution.task_result import TaskResult, TaskStatus
from observability.langfuse_tracer import default_tracer
from observability.metrics_collector import default_metrics_collector
from optimization.optimizer import optimize
from providers.ollama_provider import loaded_ollama_models, ollama_reachable, warm_ollama_model
from reflection.reflection_engine import reflect
from selection.role import Role
from validation.validation_engine import validate
from memory.chroma_store import _COLLECTION, _EMBED_MODEL
from settings import get_settings

setup_logging("backend", log_level=get_settings().log_level)
logger = logging.getLogger(__name__)


async def _warm_ollama_models() -> None:
    registry = _get_registry()
    ollama_names = [
        m.ollama_name for m in registry.all_models_including_excluded() if m.backend == "ollama"
    ]
    results = await asyncio.gather(
        *(warm_ollama_model(name) for name in ollama_names), return_exceptions=True,
    )
    for name, ok in zip(ollama_names, results):
        if ok is True:
            logger.info("Warmed Ollama model: %s", name)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _warm_ollama_models()
    yield


app = FastAPI(
    title="Chiro AI Orchestration Engine",
    version="1.0.0",
    description="Model-Agnostic, Capability-Driven Multi-Agent AI Orchestration Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


class QueryRequest(BaseModel):
    user_query: str


def _serialize_state(state: dict | None) -> dict:
    if state is None:
        return {}
    out = {}
    for k, v in state.items():
        if hasattr(v, "model_dump"):
            out[k] = v.model_dump()
        elif isinstance(v, list):
            out[k] = [item.model_dump() if hasattr(item, "model_dump") else item for item in v]
        elif isinstance(v, dict):
            out[k] = {
                dk: dv.model_dump() if hasattr(dv, "model_dump") else dv
                for dk, dv in v.items()
            }
        else:
            out[k] = v
    return out


def _policy_name() -> str | None:
    policy = task_routing_policy()
    return policy.value if policy else None


@app.post("/query")
async def query(req: QueryRequest):
    graph = _get_graph()
    initial = {"user_query": req.user_query}
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, graph.invoke, initial)
    return {
        "final_response": result.get("final_response"),
        "subtasks": [s.model_dump() for s in result.get("subtasks", [])],
        "results": {k: v.model_dump() for k, v in result.get("results", {}).items()},
        "chosen_model_ids": result.get("chosen_model_ids", {}),
        "allow_api_used": any(result.get("allow_api", {}).values()),
        # Which model planned vs. which models executed — the meta/task split
        # is otherwise invisible in the response.
        "meta_model": result.get("meta_model"),
        "meta_provider": result.get("meta_provider"),
        "routing_details": {
            k: v.model_dump() for k, v in result.get("routing_details", {}).items()
        },
        "task_routing_policy": _policy_name(),
    }


async def _sse_stream(user_query: str) -> AsyncIterator[str]:
    graph = _get_graph()
    initial = {"user_query": user_query}
    q: queue.Queue = queue.Queue()

    def _worker():
        try:
            for chunk in graph.stream(initial):
                q.put(chunk)
        except Exception as exc:
            q.put({"__error__": str(exc)})
        finally:
            q.put(None)

    threading.Thread(target=_worker, daemon=True).start()

    while True:
        try:
            chunk = q.get_nowait()
        except queue.Empty:
            await asyncio.sleep(0.05)
            continue

        if chunk is None:
            break

        if "__error__" in chunk:
            yield f"data: {json.dumps({'node': 'error', 'data': chunk})}\n\n"
            break

        node_name = next(iter(chunk))
        serialized = _serialize_state(chunk[node_name])
        yield f"data: {json.dumps({'node': node_name, 'data': serialized})}\n\n"

    yield 'data: {"node": "done", "data": {}}\n\n'


@app.post("/query/stream")
async def query_stream(req: QueryRequest):
    return StreamingResponse(
        _sse_stream(req.user_query),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _record_task_memory(
    plan: ExecutionPlan, results: dict[str, TaskResult], failed_task_ids: set[str]
) -> None:
    """Records the DAG path's per-task outcome the same way
    core/graph.py:memory_write_node already records Path A's — same
    PerformanceTracker/ChromaStore, no new memory mechanism. `passed`
    mirrors Path A's critic-verdict semantics: execution succeeded AND
    Reflection's final review didn't still flag the task."""
    nodes_by_id = {n.id: n for n in plan.nodes}
    tracker = _get_tracker()
    for task_id, result in results.items():
        node = nodes_by_id.get(task_id)
        if node is None:
            continue
        tracker.record(
            subtask=node.to_subtask(),
            model_used=result.model or "unknown",
            output=result.output or "",
            confidence=float(result.metadata.get("confidence", 0.0)),
            passed=result.status == TaskStatus.SUCCESS and task_id not in failed_task_ids,
        )


@app.post("/query/parallel", tags=["Execution"], summary="Execute DAG-based parallel multi-agent query")
async def query_parallel(req: QueryRequest):
    """DAG + ParallelExecutor + Aggregator + Reflection + Validation +
    Optimization, separate from /query."""
    exec_id = f"exec-{uuid.uuid4().hex[:8]}"
    set_correlation_id(exec_id)
    set_execution_id(exec_id)

    default_tracer.trace_query(query_id=exec_id, user_query=req.user_query)

    meta_agent = _get_meta_agent()
    plan = await _run_with_meta_failover(
        lambda backend: meta_agent.build_execution_graph(req.user_query, backend)
    )
    executor = ParallelExecutor(_get_registry(), _get_tool_registry(), _get_router())
    # allow_api=True: cloud + local models compete per wave. The task policy
    # (configs/thresholds.yaml:task_routing_policy) still decides which one wins.
    context = await executor.run(plan, allow_api=True)

    all_results = {**context.completed, **context.failed}
    final_response = aggregate(all_results, plan.execution_order())

    # Reflection is a review activity — same Role.CRITIC selection Path A's
    # critic_node uses, not a separately configured reviewer model.
    outcome = await reflect(
        req.user_query, plan, all_results, final_response,
        await resolve_role_backend(Role.CRITIC),
        default_registry, _get_router(), _get_registry(), _get_tool_registry(),
        ExecutionMonitor(),
    )

    validation_report = validate(
        original_prompt=req.user_query,
        plan=plan,
        results=outcome.results,
        reflection_report=outcome.report,
        aggregated_draft=outcome.response or "",
        execution_context=context,
    )

    if not validation_report.passed:
        logger.info("Validation failed on initial pass — triggering 1 validation retry to Reflection")
        outcome = await reflect(
            req.user_query, plan, outcome.results, outcome.response or "",
            await resolve_role_backend(Role.CRITIC),
            default_registry, _get_router(), _get_registry(), _get_tool_registry(),
            ExecutionMonitor(),
        )
        validation_report = validate(
            original_prompt=req.user_query,
            plan=plan,
            results=outcome.results,
            reflection_report=outcome.report,
            aggregated_draft=outcome.response or "",
            execution_context=context,
        )

    failed_task_ids = set(outcome.report.failed_tasks) if outcome.report else set()
    _record_task_memory(plan, outcome.results, failed_task_ids)
    optimize(_get_router(), outcome.results, failed_task_ids)

    # Record real-time metrics
    models_used = [r.model for r in outcome.results.values() if r.model]
    default_metrics_collector.record_request(
        duration=context.duration,
        success=bool(outcome.response),
        reflection_cycles=outcome.cycles_used,
        validation_passed=validation_report.passed,
        models_used=models_used,
    )

    meta_model, meta_provider = current_role_selection(Role.META)
    return {
        "execution_id": exec_id,
        "final_response": outcome.response or None,
        "meta_model": meta_model,
        "meta_provider": meta_provider,
        "task_routing_policy": _policy_name(),
        "groups": plan.execution_groups(),
        "results": {task_id: r.model_dump() for task_id, r in outcome.results.items()},
        "duration": context.duration,
        "reflection": outcome.report.model_dump() if outcome.report else None,
        "reflection_cycles": outcome.cycles_used,
        "validation": validation_report.model_dump(),
        "validation_passed": validation_report.passed,
    }


@app.get("/models", tags=["Registry"], summary="List registered models and local status")
async def models():
    registry = _get_registry()
    all_models = registry.all_models_including_excluded()
    loaded_names = await loaded_ollama_models()

    return {
        "models": [
            {
                **m.model_dump(),
                "loaded": (m.ollama_name in loaded_names) if m.ollama_name else False,
            }
            for m in all_models
        ]
    }


@app.get("/health", tags=["System"], summary="Comprehensive health check across components")
async def health():
    ollama_ok = await ollama_reachable()

    chroma_ok = False
    try:
        _get_tracker()._store._client.heartbeat()
        chroma_ok = True
    except Exception:
        pass

    registry = _get_registry()
    models_count = len(registry.all_models_including_excluded())

    return {
        "status": "ok" if (ollama_ok and chroma_ok) else "degraded",
        "version": "1.0.0",
        "components": {
            "ollama": "healthy" if ollama_ok else "unreachable",
            "chromadb": "healthy" if chroma_ok else "unreachable",
            "model_registry": f"{models_count} models registered",
        },
        "ollama": ollama_ok,
        "chroma": chroma_ok,
    }


@app.get("/ready", tags=["System"], summary="Readiness probe for deployment orchestrators")
async def ready():
    registry = _get_registry()
    is_ready = len(registry.all_models_including_excluded()) > 0
    return {"status": "ready" if is_ready else "not_ready"}


@app.get("/live", tags=["System"], summary="Liveness probe")
async def live():
    return {"status": "alive"}


@app.get("/metrics", tags=["System"], summary="Real-time operational metrics")
async def metrics():
    return default_metrics_collector.get_metrics()


def _require_store():
    """Memory endpoints are the one place a dead ChromaDB is the answer rather
    than a degradable side effect — say so with a 503 instead of an
    AttributeError on a None store."""
    store = _get_tracker()._store
    if store is None:
        raise HTTPException(status_code=503, detail="Memory store unavailable")
    return store


@app.get("/history")
async def history(limit: int = Query(default=10, ge=1, le=100)):
    store = _require_store()
    count = store._collection.count()
    if count == 0:
        return {"records": []}

    actual_limit = min(limit, count)
    results = store._collection.get(
        limit=actual_limit,
        include=["documents", "metadatas"],
    )
    records = [
        {
            "description": doc,
            "model_used": meta.get("model_used"),
            "confidence": meta.get("confidence"),
            "passed": bool(meta.get("passed")),
        }
        for doc, meta in zip(results["documents"], results["metadatas"])
    ]
    return {"records": list(reversed(records))}


@app.get("/memory/stats")
async def memory_stats():
    store = _require_store()
    count = store._collection.count()
    pass_rate = None
    if count > 0:
        results = store._collection.get(limit=count, include=["metadatas"])
        flags = [bool(m.get("passed")) for m in results["metadatas"]]
        pass_rate = sum(flags) / len(flags) if flags else None

    return {
        "collection": _COLLECTION,
        "embedder_model": _EMBED_MODEL,
        "record_count": count,
        "pass_rate": pass_rate,
    }


@app.get("/config")
async def config():
    registry = _get_registry()
    return {
        "models": [m.model_dump() for m in registry.all_models_including_excluded()],
        "thresholds": _load_thresholds(),
        "tools": _get_tool_registry().list_tools(),
        "env": get_settings().env_status(),
    }
