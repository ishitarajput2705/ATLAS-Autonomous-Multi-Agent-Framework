import contextvars
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_LOG_DIR = Path(__file__).parent.parent / "logs"

# Correlation contextvars
correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")
execution_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("execution_id", default="")


class StructuredFormatter(logging.Formatter):
    """Custom logging formatter that injects correlation and execution IDs."""

    def format(self, record: logging.LogRecord) -> str:
        corr_id = correlation_id_ctx.get()
        exec_id = execution_id_ctx.get()

        prefix_parts = []
        if corr_id:
            prefix_parts.append(f"[{corr_id}]")
        if exec_id:
            prefix_parts.append(f"[{exec_id}]")

        prefix = f"{' '.join(prefix_parts)} " if prefix_parts else ""
        orig_msg = super().format(record)
        return f"{prefix}{orig_msg}"


_ROUTES: dict[str, dict[str, list[str]]] = {
    "backend": {
        "backend.log": ["", "uvicorn", "app.main", "observability"],
        "router.log": ["core.router", "router"],
        "planner.log": ["core.planner", "meta"],
        "executor.log": ["core.executor", "execution"],
        "providers.log": ["providers"],
        "validation.log": ["validation"],
        "reflection.log": ["reflection"],
    },
    "streamlit": {
        "streamlit.log": ["", "app.streamlit_ui"],
    },
}


def _utf8_console_stream():
    """stdout/stderr default to the OS locale encoding, which on Windows is
    cp1252 — it cannot encode the box-drawing separators several modules log
    (router/capability_router.py, providers/provider_manager.py,
    validation/validation_engine.py). Every such record raised
    UnicodeEncodeError inside the handler and printed a `--- Logging error ---`
    traceback instead of the line. Fall back to escaping rather than crashing
    if the stream cannot be reconfigured (pytest capture, pipes)."""
    stream = sys.stderr
    try:
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError, OSError):
        pass
    return stream


def _file_handler(filename: str) -> RotatingFileHandler:
    handler = RotatingFileHandler(
        _LOG_DIR / filename, maxBytes=10_000_000, backupCount=5, encoding="utf-8"
    )
    handler.setFormatter(StructuredFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    return handler


def setup_logging(service: str = "backend", log_level: str = "INFO") -> None:
    _LOG_DIR.mkdir(parents=True, exist_ok=True)

    level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid duplicate console handlers on multiple calls
    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler) for h in root_logger.handlers):
        console = logging.StreamHandler(_utf8_console_stream())
        console.setFormatter(StructuredFormatter("%(levelname)s %(name)s: %(message)s"))
        root_logger.addHandler(console)

    for filename, logger_names in _ROUTES.get(service, {}).items():
        handler = _file_handler(filename)
        for name in logger_names:
            logging.getLogger(name).addHandler(handler)


def set_correlation_id(corr_id: str) -> None:
    correlation_id_ctx.set(corr_id)


def set_execution_id(exec_id: str) -> None:
    execution_id_ctx.set(exec_id)
