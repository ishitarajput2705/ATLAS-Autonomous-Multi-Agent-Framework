from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


class BenchmarkCase(BaseModel):
    id: str
    prompt: str
    grader: str
    expected: Any
    max_tokens: int = 128
    timeout: float = 30.0


class BenchmarkSuite(BaseModel):
    id: str
    version: int = 1
    capability: str
    cases: list[BenchmarkCase]


def load_suite(path: Path) -> BenchmarkSuite:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return BenchmarkSuite(**raw)


def load_suites(directory: Path) -> list[BenchmarkSuite]:
    return [load_suite(p) for p in sorted(directory.glob("*.yaml"))]
