from pathlib import Path

import yaml

_DEFAULT_PATH = Path(__file__).parent.parent / "configs" / "benchmarks.yaml"


def load_benchmark_config(path: Path = _DEFAULT_PATH) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
