import re
from typing import Any, Callable

from tools.python_exec import run as run_python


def grade_exact(output: str, expected: Any) -> bool:
    return output.strip() == str(expected).strip()


def grade_regex(output: str, expected: Any) -> bool:
    return re.search(str(expected), output) is not None


def grade_numeric_tolerance(output: str, expected: Any) -> bool:
    if isinstance(expected, dict):
        target = float(expected["value"])
        tolerance = float(expected.get("tolerance", 0.01))
    else:
        target = float(expected)
        tolerance = 0.01
    match = re.search(r"-?\d+(?:\.\d+)?", output)
    if not match:
        return False
    return abs(float(match.group()) - target) <= tolerance


def grade_python_assert(output: str, expected: Any) -> bool:
    """`expected` is an assertion snippet appended to the model's code and
    run in a subprocess — the same sandbox tools/python_exec.py already
    gives every agent tool call, nothing new introduced here."""
    code = f"{output}\n\n{expected}"
    result = run_python(code)
    return result["exit_code"] == 0


GRADERS: dict[str, Callable[[str, Any], bool]] = {
    "exact": grade_exact,
    "regex": grade_regex,
    "numeric_tolerance": grade_numeric_tolerance,
    "python_assert": grade_python_assert,
}


def grade(grader_name: str, output: str, expected: Any) -> bool:
    """Fails closed: an unknown grader name or a grader that raises counts
    as a failed case, never a skipped one."""
    fn = GRADERS.get(grader_name)
    if fn is None:
        return False
    try:
        return fn(output, expected)
    except Exception:
        return False
