import asyncio
import logging
from pathlib import Path
from typing import Awaitable, Callable, Literal, TypeVar

import yaml
from langgraph.graph import END, START, StateGraph

from capability.score_provider import CapabilityScoreProvider
from core.critic import critique
from core.executor import execute
from core.planner import plan
from core.router import NoSuitableModel, Router, task_routing_policy
from core.state import ChiroState, CriticVerdict, ExecutionResult, RoutingDetail, Subtask
from core.verifier import verify
from memory.performance_tracker import PerformanceTracker
from meta.meta_agent import MetaAgent
from meta.planner_interface import PlannerInterface
from providers.base import BaseProvider
from registry.model_registry import ModelRegistry
from registry.tool_registry import ToolRegistry
from router.routing_policy import RoutingPolicy
from selection.role import Role
from selection.role_resolver import RoleResolver, RoleUnavailable

logger = logging.getLogger(__name__)

_THRESHOLDS_PATH = Path(__file__).parent.parent / "configs" / "thresholds.yaml"

# Hard ceiling on role failover attempts per request. RoleResolver normally
# runs out of candidates first (RoleUnavailable); this is the backstop for
# the case where it never does.
_MAX_ROLE_FAILOVER_ATTEMPTS = 3

# Same idea for the execution provider: a backend that raises (Ollama down,
# model not pulled, timeout) must not 500 the request. The failed model is
# excluded and the *existing* Router picks the next candidate. Independent of
# `retries_left`, which counts quality retries the critic asks for.
_MAX_PROVIDER_FAILOVER_ATTEMPTS = 3

_T = TypeVar("_T")

_registry: ModelRegistry | None = None
_router: Router | None = None
_tool_registry: ToolRegistry | None = None
_tracker: PerformanceTracker | None = None
_meta_agent: MetaAgent | None = None
_role_resolver: RoleResolver | None = None


class _GraphPlannerAdapter(PlannerInterface):
    """Delegates to this module's `plan` name at call time (not a bound
    reference), so tests/conftest.py's monkeypatch.setattr(g, "plan", ...)
    keeps intercepting planner output exactly as before."""

    async def plan(self, user_query: str, backend, allow_decomposition: bool = True) -> list[Subtask]:
        return await plan(user_query, backend, allow_decomposition)


def _load_thresholds() -> dict:
    with open(_THRESHOLDS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
    return _registry


def _get_router() -> Router:
    global _router
    if _router is None:
        _router = Router(_get_registry(), performance_tracker=_get_tracker())
    return _router


def _get_tool_registry() -> ToolRegistry:
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = ToolRegistry()
    return _tool_registry


def _get_tracker() -> PerformanceTracker:
    global _tracker
    if _tracker is None:
        _tracker = PerformanceTracker()
    return _tracker


def _get_meta_agent() -> MetaAgent:
    global _meta_agent
    if _meta_agent is None:
        _meta_agent = MetaAgent(planner=_GraphPlannerAdapter())
    return _meta_agent


def _get_role_resolver() -> RoleResolver:
    global _role_resolver
    if _role_resolver is None:
        _role_resolver = RoleResolver(
            _get_registry(), CapabilityScoreProvider(model_registry=_get_registry())
        )
    return _role_resolver


async def _run_with_role_failover(
    role: Role,
    fn: Callable[[BaseProvider], Awaitable[_T]],
    max_attempts: int = _MAX_ROLE_FAILOVER_ATTEMPTS,
) -> _T:
    """Resolves `role` via RoleResolver and runs `fn` with that backend. On
    failure, marks the model failed (cooldown) and re-resolves: RoleResolver's
    own cache/cooldown logic promotes the next cached runner-up, or raises
    RoleUnavailable once its candidates are exhausted — no separate fallback
    system, and never a hardcoded model id.

    Bounded on purpose: cooldowns expiring mid-request (or a resolver that
    keeps handing back a flapping model) could otherwise spin this loop
    forever. Exhausting the budget raises RoleUnavailable like any other
    unresolvable role."""
    resolver = _get_role_resolver()
    tried: list[str] = []
    for attempt in range(1, max_attempts + 1):
        assignment = await resolver.resolve(role)
        logger.info(
            "Role %s -> '%s' (attempt %d/%d): %s",
            role.value, assignment.model_id, attempt, max_attempts, assignment.reason,
        )
        backend = _get_registry().get_backend(assignment.model_id)
        try:
            return await fn(backend)
        except Exception:
            logger.exception(
                "Role %s model '%s' failed — invoking RoleResolver failover",
                role.value, assignment.model_id,
            )
            tried.append(assignment.model_id)
            resolver.mark_failed(assignment.model_id)

    raise RoleUnavailable(
        f"Role {role.value} failover exhausted after {max_attempts} attempts (tried: {tried})"
    )


async def _run_with_meta_failover(fn: Callable[[BaseProvider], Awaitable[_T]]) -> _T:
    """Role.META entry point — kept as the name both pipelines already call."""
    return await _run_with_role_failover(Role.META, fn)


def current_role_selection(role: Role) -> tuple[str | None, str | None]:
    """(model_id, provider) for an already-resolved role, for reporting only.
    Never resolves — a role that has not run yet, or whose candidates are all
    in cooldown, reports (None, None) rather than forcing a selection."""
    try:
        assignment = _get_role_resolver().current(role)
    except RoleUnavailable:
        return None, None
    try:
        return assignment.model_id, _get_registry().get(assignment.model_id).backend
    except KeyError:
        return assignment.model_id, None


async def resolve_role_backend(role: Role) -> BaseProvider:
    """One-shot role resolution for callers that hand the backend to a
    long-running subsystem (Path B's reflection loop) instead of a single
    awaitable, so `_run_with_role_failover`'s retry-the-whole-call contract
    doesn't fit. Same RoleResolver, same config — no second selection path."""
    assignment = await _get_role_resolver().resolve(role)
    logger.info(
        "Role %s -> '%s': %s", role.value, assignment.model_id, assignment.reason
    )
    return _get_registry().get_backend(assignment.model_id)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

def planner_node(state: ChiroState) -> dict:
    plan_result = _run_async(
        _run_with_meta_failover(
            lambda backend: _get_meta_agent().create_plan(state["user_query"], backend)
        )
    )
    subtasks = plan_result.subtasks
    thresholds = _load_thresholds()
    meta_model, meta_provider = current_role_selection(Role.META)
    logger.info(
        "META model '%s' (provider=%s) decomposed the query into %d subtask(s)",
        meta_model, meta_provider, len(subtasks),
    )
    return {
        "subtasks": subtasks,
        "current_subtask_idx": 0,
        "results": {},
        "chosen_model_ids": {},
        "retries_left": {s.id: thresholds["max_retries"] for s in subtasks},
        "allow_api": {s.id: False for s in subtasks},
        "critic_verdict": None,
        "final_response": None,
        "meta_model": meta_model,
        "meta_provider": meta_provider,
        "routing_details": {},
    }


def router_node(state: ChiroState) -> dict:
    """Local candidates first; on NoSuitableModel escalate to API candidates
    in the same pass and route again. If that also finds nothing, routing is
    exhausted for this subtask — never substitute an arbitrary model.

    Exhaustion is only fatal when there is nothing to salvage. Critic-driven
    retries exclude the model they rejected, so a short candidate list runs
    dry after a couple of retries; the earlier (rejected but real) answer is
    then kept and the selection dropped, because failing the request would
    also throw away every other subtask's completed work."""
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    allow_api = state["allow_api"].get(subtask.id, False)
    allow = dict(state["allow_api"])
    chosen = dict(state.get("chosen_model_ids", {}))
    details = dict(state.get("routing_details", {}))

    agent = _get_meta_agent().select_agent(subtask)
    router = _get_router()
    # Scoped task policy (configs/thresholds.yaml:task_routing_policy). Under
    # LOCAL_ONLY the escalation branch below is dead by design: escalating here
    # would put a task on a cloud model behind the operator's back. No provider
    # is disabled globally, and Role.META resolution is unaffected.
    policy = task_routing_policy()
    local_only = policy == RoutingPolicy.LOCAL_ONLY
    try:
        try:
            routing = agent.pick_model_detailed(
                subtask, router, allow_api=allow_api, policy=policy
            )
        except NoSuitableModel as exc:
            if allow_api or local_only:
                if local_only:
                    logger.warning(
                        "No suitable local model for subtask '%s' (%s) — task_routing_policy "
                        "is %s, so the task is NOT escalated to an API model",
                        subtask.id, exc, RoutingPolicy.LOCAL_ONLY.value,
                    )
                raise
            logger.warning(
                "No suitable local model for subtask '%s' (%s) — escalating to API candidates",
                subtask.id, exc,
            )
            allow[subtask.id] = True
            routing = agent.pick_model_detailed(
                subtask, router, allow_api=True, policy=policy
            )
    except NoSuitableModel as exc:
        previous = state["results"].get(subtask.id)
        if previous is None:
            logger.error(
                "Routing failed for subtask '%s' with no earlier answer to keep: %s",
                subtask.id, exc,
            )
            raise
        logger.warning(
            "Routing exhausted for subtask '%s' after exclusions %s (%s) — keeping the "
            "earlier answer from '%s'", subtask.id, subtask.excluded_models, exc,
            previous.model_used,
        )
        chosen.pop(subtask.id, None)
        return {"chosen_model_ids": chosen, "allow_api": allow, "routing_details": details}

    details[subtask.id] = RoutingDetail(
        agent=agent.name,
        capabilities=dict(routing.capabilities_matched or subtask.required_capabilities),
        model=routing.selected_model,
        provider=routing.provider,
        score=routing.score,
        reason=routing.reason,
    )
    logger.info(
        "Router selected '%s' (provider=%s, score=%.3f) for subtask '%s' "
        "(agent=%s, policy=%s, allow_api=%s, excluded=%s)",
        routing.selected_model, routing.provider, routing.score, subtask.id,
        agent.name, policy.value if policy else "default", allow[subtask.id],
        subtask.excluded_models,
    )
    chosen[subtask.id] = routing.selected_model
    return {"chosen_model_ids": chosen, "allow_api": allow, "routing_details": details}


def executor_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    model_id = state.get("chosen_model_ids", {}).get(subtask.id)
    if model_id is None:
        previous = state["results"].get(subtask.id)
        if previous is None:
            raise NoSuitableModel(
                f"No model chosen for subtask '{subtask.id}' — router produced no selection"
            )
        # router_node ran out of candidates but an earlier attempt answered.
        # Re-running the excluded model would defeat the exclusion, so keep
        # what we have and let critic/verifier judge it.
        logger.warning(
            "Subtask '%s': nothing left to route to — keeping the earlier answer from '%s'",
            subtask.id, previous.model_used,
        )
        chosen = dict(state.get("chosen_model_ids", {}))
        chosen[subtask.id] = previous.model_used
        return {"chosen_model_ids": chosen}
    dep_outputs = {
        dep: state["results"][dep].output
        for dep in subtask.depends_on
        if dep in state["results"]
    }

    agent = _get_meta_agent().select_agent(subtask)
    allow_api = state["allow_api"].get(subtask.id, False)
    results = dict(state["results"])
    chosen = dict(state.get("chosen_model_ids", {}))
    subtasks = list(state["subtasks"])
    last_error = ""

    for attempt in range(1, _MAX_PROVIDER_FAILOVER_ATTEMPTS + 1):
        logger.info("Execution started")
        try:
            results[subtask.id] = _run_async(
                agent.run(
                    subtask,
                    model_id,
                    _get_registry(),
                    _get_tool_registry(),
                    dep_outputs,
                    execute_fn=execute,
                )
            )
            chosen[subtask.id] = model_id
            subtasks[idx] = subtask
            return {"results": results, "chosen_model_ids": chosen, "subtasks": subtasks}
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            logger.exception(
                "Provider '%s' failed on subtask '%s' (attempt %d/%d) — excluding it and re-routing",
                model_id, subtask.id, attempt, _MAX_PROVIDER_FAILOVER_ATTEMPTS,
            )
            subtask = agent.retry(subtask, excluded_model=model_id)
            subtasks[idx] = subtask
            try:
                model_id = agent.pick_model(
                    subtask,
                    _get_router(),
                    allow_api=allow_api,
                    policy=task_routing_policy(),
                ).id
            except NoSuitableModel as routing_exc:
                last_error = f"{last_error} (re-routing then failed: {routing_exc})"
                break

    logger.error(
        "Subtask '%s' failed on every candidate model — %s", subtask.id, last_error
    )
    results[subtask.id] = ExecutionResult(
        subtask_id=subtask.id,
        model_used=model_id,
        output="",
        confidence=0.0,
        error=last_error,
    )
    chosen[subtask.id] = model_id
    subtasks[idx] = subtask
    return {"results": results, "chosen_model_ids": chosen, "subtasks": subtasks}


def critic_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    result = state["results"].get(subtask.id)
    if result is None:
        return {"critic_verdict": CriticVerdict(passed=False, reason="no result")}
    if result.error:
        # Execution never produced an answer — there is nothing to judge, and
        # asking a critic model to judge it would burn a call (and likely the
        # same dead provider). Report the real error instead of inventing a
        # quality verdict.
        return {"critic_verdict": CriticVerdict(passed=False, reason=result.error)}
    verdict = _run_async(
        _run_with_role_failover(
            Role.CRITIC, lambda backend: critique(subtask, result, backend)
        )
    )
    return {"critic_verdict": verdict}


def verifier_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    results = dict(state["results"])
    result = results[subtask.id]
    if result.error:
        results[subtask.id] = result.model_copy(update={"confidence": 0.0})
        return {"results": results}
    confidence = _run_async(
        _run_with_role_failover(
            Role.VERIFIER, lambda backend: verify(subtask, result, backend)
        )
    )
    results[subtask.id] = result.model_copy(update={"confidence": confidence})
    return {"results": results}


def memory_write_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    result = state["results"].get(subtask.id)
    if result:
        verdict = state.get("critic_verdict")
        passed = verdict.passed if verdict else True
        _get_tracker().record(
            subtask=subtask,
            model_used=result.model_used,
            output=result.output,
            confidence=result.confidence,
            passed=passed,
        )
    return {}


def assembler_node(state: ChiroState) -> dict:
    parts = [r.output for r in state["results"].values() if r.output]
    draft = "\n".join(parts)
    if not draft.strip():
        return {"final_response": draft}
    max_tokens = _load_thresholds()["max_output_tokens"]
    try:
        final = _run_async(
            _run_with_role_failover(
                Role.META,
                lambda backend: _get_meta_agent().align_output(
                    state["user_query"], draft, backend, max_tokens
                ),
            )
        )
    except RoleUnavailable:
        logger.warning("Assembly alignment skipped — META role unavailable; returning raw draft")
        final = draft
    return {"final_response": final or draft}


# ---------------------------------------------------------------------------
# Conditional edges
# ---------------------------------------------------------------------------

# NOTE: LangGraph discards state mutations made inside conditional edge
# functions — only node return values update state. All bookkeeping
# (retry decrement, model exclusion, api escalation, subtask advance)
# lives in the retry/api_escalate/advance nodes below; edges are pure.

def retry_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    retries = dict(state["retries_left"])
    retries[subtask.id] = retries.get(subtask.id, 0) - 1
    excluded = list(subtask.excluded_models)
    if state["results"].get(subtask.id):
        excluded.append(state["results"][subtask.id].model_used)
    subtasks = list(state["subtasks"])
    subtasks[idx] = subtask.model_copy(update={"excluded_models": excluded})
    return {"retries_left": retries, "subtasks": subtasks}


def api_escalate_node(state: ChiroState) -> dict:
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    allow_api = dict(state["allow_api"])
    allow_api[subtask.id] = True
    return {"allow_api": allow_api}


def advance_node(state: ChiroState) -> dict:
    return {"current_subtask_idx": state["current_subtask_idx"] + 1}


def critic_edge(state: ChiroState) -> Literal["verifier", "retry"]:
    verdict = state["critic_verdict"]
    if verdict and verdict.passed:
        return "verifier"

    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    if state["retries_left"].get(subtask.id, 0) > 0:
        return "retry"

    return "verifier"


def verifier_edge(state: ChiroState) -> Literal["advance", "api_escalate", "assembler"]:
    thresholds = _load_thresholds()
    threshold = thresholds["confidence_threshold"]
    idx = state["current_subtask_idx"]
    subtask = state["subtasks"][idx]
    result = state["results"].get(subtask.id)
    confidence = result.confidence if result else 0.0
    last_subtask = idx >= len(state["subtasks"]) - 1

    if confidence >= threshold:
        return "assembler" if last_subtask else "advance"

    # Low confidence normally buys one API retry. Under a LOCAL_ONLY task
    # policy that retry would break the local-execution guarantee, so the
    # low-confidence local answer is kept instead.
    if not state["allow_api"].get(subtask.id, False):
        if task_routing_policy() == RoutingPolicy.LOCAL_ONLY:
            logger.info(
                "Subtask '%s' confidence %.2f < %.2f but task_routing_policy is %s — "
                "keeping the local answer instead of escalating",
                subtask.id, confidence, threshold, RoutingPolicy.LOCAL_ONLY.value,
            )
        else:
            return "api_escalate"

    return "assembler" if last_subtask else "advance"


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    graph = StateGraph(ChiroState)

    graph.add_node("planner", planner_node)
    graph.add_node("router", router_node)
    graph.add_node("executor", executor_node)
    graph.add_node("critic", critic_node)
    graph.add_node("retry", retry_node)
    graph.add_node("verifier", verifier_node)
    graph.add_node("memory_write", memory_write_node)
    graph.add_node("api_escalate", api_escalate_node)
    graph.add_node("advance", advance_node)
    graph.add_node("assembler", assembler_node)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "router")
    graph.add_edge("router", "executor")
    graph.add_edge("executor", "critic")
    graph.add_conditional_edges("critic", critic_edge, {"verifier": "verifier", "retry": "retry"})
    graph.add_edge("retry", "router")
    graph.add_edge("verifier", "memory_write")
    graph.add_conditional_edges(
        "memory_write",
        verifier_edge,
        {"advance": "advance", "api_escalate": "api_escalate", "assembler": "assembler"},
    )
    graph.add_edge("api_escalate", "router")
    graph.add_edge("advance", "router")
    graph.add_edge("assembler", END)

    return graph.compile()
