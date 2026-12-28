import logging

from aggregation.context_builder import build_context
from aggregation.conflict_resolver import resolve
from aggregation.merge_engine import merge
from aggregation.output_ranker import rank
from aggregation.response_builder import build_response
from execution.task_result import TaskResult

logger = logging.getLogger(__name__)


def aggregate(results: dict[str, TaskResult], execution_order: list[str]) -> str:
    """The Aggregator: every TaskResult in, one coherent markdown response
    out. Owns the final draft — MetaAgent never builds the answer itself.
    Never judges correctness (Reflection's job) or quality (Validation's
    job) — only "how do I combine all successful outputs into one
    coherent response.\""""
    logger.info("Aggregation Started")

    logger.info("Building Context")
    contexts = build_context(results, execution_order)
    if not contexts:
        logger.info("Aggregation Finished | no successful task outputs")
        return ""

    logger.info("Ranking Outputs")
    ranked = rank(contexts)

    logger.info("Resolving Conflicts")
    resolution = resolve(ranked)

    sections = merge(resolution)

    logger.info("Building Final Response")
    response = build_response(sections)

    logger.info("Aggregation Finished")
    return response
