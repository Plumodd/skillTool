"""Project BrowserSkillActionResult into the Browser Agent wire result."""

from __future__ import annotations

import math
from typing import Any

from executor.protocol import MsgToolResult


_PROTOCOL = "browser_skill_action_result"
_VERSION = 1
_STATUSES = {"success", "failed"}
_MIME_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_ERROR_CODES = {
    "browser_action_failed",
    "browser_action_timeout",
    "browser_action_aborted",
    "cancelled_by_user",
    "sidebar_host_unavailable",
    "target_lost",
    "preview_control_stopped",
    "preview_control_awaiting_user",
    "preview_control_resume_required",
    "preview_control_release_pending",
    "preview_independent_target_required",
    "preview_result_invalid",
    "preview_unavailable",
}
_BASE_FIELDS = {
    "protocol", "version", "action", "status", "ok", "content",
    "duration_ms",
}


def _require_string(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"browser.execute response {field} must be a string")
    return value


def _require_exact_fields(value: dict[str, Any], expected: set[str], field: str) -> None:
    if set(value) != expected:
        raise ValueError(f"browser.execute response {field} has invalid fields")


def _validate_result(result: Any, *, expected_action: str | None) -> dict[str, Any]:
    if not isinstance(result, dict):
        raise TypeError("browser.execute response must be an object")
    if result.get("protocol") != _PROTOCOL:
        raise ValueError("browser.execute response has an invalid protocol")
    if type(result.get("version")) is not int or result["version"] != _VERSION:
        raise ValueError("browser.execute response has an invalid version")

    action = _require_string(result.get("action"), "action")
    if expected_action is not None and action != expected_action:
        raise ValueError("browser.execute response action does not match the request")
    has_legacy_text = "text" in result
    if has_legacy_text:
        _require_string(result.get("text"), "text")
    status = result.get("status")
    ok = result.get("ok")
    content = result.get("content")
    if status not in _STATUSES:
        raise ValueError("browser.execute response has an invalid status")
    if not isinstance(ok, bool):
        raise TypeError("browser.execute response ok must be a boolean")
    if (status == "success") != ok:
        raise ValueError("browser.execute response status and ok disagree")
    if not isinstance(content, list):
        raise TypeError("browser.execute response content must be a list")
    duration_ms = result.get("duration_ms")
    if (
        isinstance(duration_ms, bool)
        or not isinstance(duration_ms, (int, float))
        or not math.isfinite(duration_ms)
        or duration_ms < 0
    ):
        raise ValueError("browser.execute response duration_ms must be a finite non-negative number")

    expected_fields = (
        _BASE_FIELDS
        | ({"text"} if has_legacy_text else set())
        | ({"error"} if status == "failed" else set())
    )
    _require_exact_fields(result, expected_fields, "object")

    for block in content:
        if not isinstance(block, dict):
            raise TypeError("browser.execute response content block must be an object")
        block_type = block.get("type")
        if block_type == "text":
            _require_exact_fields(block, {"type", "text"}, "content text block")
            _require_string(block.get("text"), "content.text")
        elif block_type == "image":
            _require_exact_fields(block, {"type", "mime_type", "data"}, "content image block")
            mime_type = _require_string(block.get("mime_type"), "content.mime_type")
            if mime_type not in _MIME_TYPES:
                raise ValueError("browser.execute response content.mime_type is invalid")
            data = block["data"]
            if data is not None:
                _require_string(data, "content.data")
        else:
            raise ValueError("browser.execute response has an invalid content block")

    if not ok:
        error = result.get("error")
        if not isinstance(error, dict):
            raise TypeError("failed browser.execute response must include error")
        _require_exact_fields(error, {"code", "message"}, "error")
        code = _require_string(error.get("code"), "error.code")
        if code not in _ERROR_CODES:
            raise ValueError("browser.execute response error.code is invalid")
        _require_string(error.get("message"), "error.message")
    elif "error" in result:
        raise ValueError("successful browser.execute response must not include error")
    return result


def browser_skill_result_to_msg(
    result: Any,
    *,
    call_id: str,
    need_snapshot: bool = False,
    expected_action: str | None = None,
) -> MsgToolResult:
    validated = _validate_result(result, expected_action=expected_action)
    text = browser_skill_result_text(validated)
    action = validated["action"]
    screenshot_b64 = ""
    for block in validated["content"]:
        if block["type"] == "image" and block.get("data"):
            screenshot_b64 = block["data"]
            break

    error = None
    if not validated["ok"]:
        error_info = validated["error"]
        error = f'{error_info["code"]}: {error_info["message"]}'

    return MsgToolResult(
        call_id=call_id,
        result=text,
        error=error,
        screenshot_b64=screenshot_b64,
        page_snapshot=text if need_snapshot or action == "browser_take_screenshot" else "",
        active_backend="host_native",
    )


def browser_skill_result_text(result: dict[str, Any]) -> str:
    parts: list[str] = []
    for block in result["content"]:
        if block["type"] == "text" and block["text"]:
            parts.append(block["text"])
    return "\n".join(parts)


def host_native_exception_to_msg(
    error: BaseException,
    *,
    call_id: str,
) -> MsgToolResult:
    return MsgToolResult(
        call_id=call_id,
        result="",
        error=str(error),
        active_backend="host_native",
    )
