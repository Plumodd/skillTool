"""Dedicated Host Native Browser IPC trace log.

The normal executor logs are split across several files. This trace keeps the
native backend path in one grep-friendly JSONL file:
  new_run_task -> Skill IPC -> browser.execute -> tool_result
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from utils.paths import get_log_dir

_TRACE_FILE_NAME = "host_native_ipc.log"
_LLM_TOOLS_FILE_NAME = "llm_tools.jsonl"
_MAX_TEXT_LEN = 500


def trace_native_ipc(event: str, **fields: Any) -> None:
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": event,
        **{key: _sanitize(value) for key, value in fields.items()},
    }
    try:
        path = get_log_dir() / _TRACE_FILE_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception:
        # Diagnostic logging must never affect the browser task.
        pass


def trace_llm_tools(event: str, **fields: Any) -> None:
    """Write the exact tool schemas submitted to Browser Agent Server/LLM.

    Unlike trace_native_ipc(), this keeps full arrays and schema objects so the
    submitted tool set can be audited after a production run.
    """
    if not _is_llm_tools_trace_enabled():
        return
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": event,
        **{key: _redact_sensitive(value) for key, value in fields.items()},
    }
    try:
        path = get_log_dir() / _LLM_TOOLS_FILE_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception:
        # Diagnostic logging must never affect the browser task.
        pass


def _sanitize(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return _sanitize_string(value)
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value[:20]]
    if isinstance(value, dict):
        return _sanitize_dict(value)
    return repr(value)[:_MAX_TEXT_LEN]


def _sanitize_dict(value: dict[Any, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, item in value.items():
        key_str = str(key)
        key_lower = key_str.lower()
        if any(token in key_lower for token in ("authorization", "token", "cookie", "sign", "kps", "vcode")):
            sanitized[key_str] = "<redacted>"
            continue
        if key_lower in {"headers", "additional_headers"} and isinstance(item, dict):
            sanitized[key_str] = {"keys": sorted(str(header_key) for header_key in item.keys())}
            continue
        sanitized[key_str] = _sanitize(item)
    return sanitized


def _sanitize_string(value: str) -> str:
    if value.startswith(("http://", "https://", "ws://", "wss://")):
        try:
            parsed = urlsplit(value)
            query = "..." if parsed.query else ""
            return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, ""))
        except Exception:
            pass
    if len(value) <= _MAX_TEXT_LEN:
        return value
    return value[:_MAX_TEXT_LEN] + f"...[truncated,len={len(value)}]"


def _redact_sensitive(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_redact_sensitive(item) for item in value]
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            key_lower = key_str.lower()
            if any(token in key_lower for token in ("authorization", "token", "cookie", "sign", "kps", "vcode")):
                redacted[key_str] = "<redacted>"
            else:
                redacted[key_str] = _redact_sensitive(item)
        return redacted
    return repr(value)


def _is_llm_tools_trace_enabled() -> bool:
    return os.getenv("BROWSER_AGENT_DEBUG_LLM_TOOLS", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
