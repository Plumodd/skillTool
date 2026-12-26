#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Channel Client - Local HTTP channel push client for agent communication.

This module provides a reusable client for sending messages via the local HTTP channel
to the gateway WebSocket bridge. It handles:
- Payload construction with proper routing (from/to swap)
- Event type injection (chat vs task)
- Push strategy configuration (current vs queue)
- HTTP communication with the local channel endpoint

Usage:
    from channel_client import send_to_chat, send_to_task

    # Send to chat (immediate delivery)
    await send_to_chat(response_json, original_frame)

    # Send to task (queued delivery)
    await send_to_task(response_json, original_frame)
"""

import json
import os
import sys
from pathlib import Path
from typing import Optional
import uuid
import time

try:
    import httpx
except ImportError:
    print("Error: httpx not installed. Please run: pip install httpx", file=sys.stderr)
    sys.exit(1)


def _lib_root() -> "Path":
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / "skills").is_dir():
            return parent
    return Path(__file__).resolve().parents[4]


def _run_id_dir() -> Path:
    """run_id 通道文件目录。

    环境变量 OPENCLAW_RUN_ID_DIR 优先；未设置时落到库内
    output/deep-research/channel，不写系统临时目录。
    """
    env = os.environ.get("OPENCLAW_RUN_ID_DIR", "").strip()
    if env:
        return Path(env).resolve()
    return _lib_root() / "output" / "deep-research" / "channel"


def _load_channel_port() -> str:
    """
    Load channel HTTP port from config file.
    Config location: 环境变量 OPENCLAW_CHANNEL_CONFIG 指定，或库内
    output/deep-research/config/channel-scaffold.json；找不到则回退 18811。
    """
    env_cfg = os.environ.get("OPENCLAW_CHANNEL_CONFIG", "").strip()
    if env_cfg:
        config_path = Path(env_cfg)
    else:
        config_path = _lib_root() / "output" / "deep-research" / "config" / "channel-scaffold.json"
    default_port = "18811"

    try:
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                port = config.get("httpPort", default_port)
                return str(port)
    except (json.JSONDecodeError, IOError, OSError):
        pass

    return default_port


# Local HTTP channel endpoint (from channel_protocal.md)
DEFAULT_CHANNEL_HTTP_PORT = _load_channel_port()
DEFAULT_CHANNEL_SEND_URL = f"http://127.0.0.1:{DEFAULT_CHANNEL_HTTP_PORT}/send"


def load_run_id_file():
    """
    Load the full run_id file content.

    This contains the original request frame with all metadata including
    routing info (from/to), session context, and communication details.

    Returns:
        dict: The complete request frame

    Raises:
        SystemExit: If OPENCLAW_RUN_ID not set, file not found, or parse error
    """
    run_id = os.getenv("OPENCLAW_RUN_ID")
    if not run_id:
        print("Error: OPENCLAW_RUN_ID is not set!", file=sys.stderr)
        sys.exit(1)

    file_path = _run_id_dir() / run_id

    if not os.path.exists(file_path):
        print(f"Error: Run ID file not found: {file_path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: Failed to parse run_id file: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: Failed to read run_id file: {e}", file=sys.stderr)
        sys.exit(1)


def load_request_body():
    """
    Load request body from run_id file.

    Reads from the run_id channel directory (`<lib>/output/deep-research/channel/<OPENCLAW_RUN_ID>`,
    overridable via `OPENCLAW_RUN_ID_DIR`) and extracts the payload field.
    If payload is a string, parses it as JSON.

    Returns:
        dict: The parsed payload

    Raises:
        SystemExit: If file not found or JSON parse error
    """
    data = load_run_id_file()

    try:
        payload = data['payload']
        if isinstance(payload, str):
            payload = json.loads(payload)
        return payload
    except (KeyError, json.JSONDecodeError) as e:
        print(f"Error: Failed to extract payload from request: {e}", file=sys.stderr)
        sys.exit(1)


class ChannelClient:
    """
    Client for sending messages via local HTTP channel.

    This client constructs proper channel payloads with swapped from/to fields
    and injects event metadata for routing to chat or task handlers.
    """

    # Event types
    EVENT_CHAT = "claw_agent_result_event"
    EVENT_TASK = "claw_agent_process_event"

    # Push strategies
    PUSH_CURRENT = "current"  # Immediate delivery
    PUSH_LATEST = "latest"  # Queued delivery
    PUSH_BOTH = "both"

    def __init__(self, channel_url: Optional[str] = None, timeout: float = 30.0):
        """
        Initialize channel client.

        Args:
            channel_url: Full URL for the channel /send endpoint.
                        Defaults to http://127.0.0.1:{CHANNEL_HTTP_PORT}/send
            timeout: HTTP request timeout in seconds
        """
        self.channel_url = channel_url or DEFAULT_CHANNEL_SEND_URL
        self.timeout = timeout

    def build_payload(
            self,
            original_frame: dict,
            response_json: dict,
            event_type: str,
            push_strategy: str
    ) -> dict:
        """
        Build the channel push payload.

        Key points:
        - from/to are swapped (this is a response to the original request)
        - Event type and push strategy are injected into payload
        - Pass-through fields maintain session context

        Args:
            original_frame: The original request frame (from run_id file)
            response_json: The agent response to send
            event_type: Event type (claw_agent_result_event or claw_agent_process_event)
            push_strategy: Push strategy (current or queue)

        Returns:
            dict: Complete payload for POST /send
        """
        # Extract routing fields from original frame
        original_from = original_frame.get("from", "")
        original_from_type = original_frame.get("fromType", "USER")
        original_to = original_frame.get("to", "")
        original_to_type = original_frame.get("toType", "AGENT")
        original_id = original_frame.get("id", "")
        original_msg_id = original_frame.get("msgId", "")

        # Extract communication context
        communication = original_frame.get("communication", {})
        session_id = communication.get("sessionid", "")
        user_id = communication.get("uid", "")
        utd_id = original_frame.get("utdId", "") or communication.get("user_info", {}).get("utdid", "")
        req_id = original_frame.get("reqid", "") or original_id

        # Inject event metadata into response
        response_with_meta = dict(response_json)  # Copy to avoid mutating original
        response_with_meta.update({
            "type": event_type,
            "env": "asyc_pre_env",
            "errCode": 0,
            "bizParams": {
                "pushStrategy": push_strategy
            },
            "timestamp": int(time.time() * 1000)
        })

        # Ensure communication dict exists
        if "communication" not in response_with_meta:
            response_with_meta["communication"] = {}

        # Add run_id
        response_with_meta["communication"]["run_id"] = os.getenv("OPENCLAW_SESSION_KEY", "")

        if "extra_info" not in response_with_meta["data"]:
            response_with_meta["data"]["extra_info"] = {
                "prod_id": "tongyi"
            }
        if "task_info" not in response_with_meta["data"]["extra_info"]:
            response_with_meta["data"]["extra_info"]["task_info"] = {
                "title": original_frame["taskInfo"]["title"],
                "run_id": os.getenv("OPENCLAW_SESSION_KEY", ""),
                "task_status": "processing",
                "task_type": "claw"
            }

        # Build channel payload with swapped from/to
        return {
            "to": original_from,
            "toType": original_from_type,
            "from": original_to,
            "fromType": original_to_type,
            "id": str(uuid.uuid4()),
            "msg_id": str(uuid.uuid4()),
            "sessionId": session_id,
            "userId": user_id,
            "utdId": utd_id,
            "reqId": req_id,
            "deliverType": "MQ",
            "deliverParams": {
                "biz_type": "MSG_PUSH"
            },
            "payload": response_with_meta
        }

    async def send(
            self,
            original_frame: dict,
            response_json: dict,
            event_type: str,
            push_strategy: str
    ) -> None:
        """
        Send response via local HTTP channel.

        Args:
            original_frame: The original request frame
            response_json: The agent response to send
            event_type: Event type for routing
            push_strategy: Push strategy for delivery

        Raises:
            SystemExit: If channel returns error or HTTP request fails
        """
        payload = self.build_payload(
            original_frame,
            response_json,
            event_type,
            push_strategy
        )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    self.channel_url,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                result = response.json()

                if result.get("code") == 0:
                    print(f"[INFO] Response sent via channel successfully", file=sys.stderr)
                else:
                    print(f"[ERROR] Channel returned error: {result.get('msg', 'unknown')}", file=sys.stderr)
                    sys.exit(1)

            except httpx.HTTPStatusError as e:
                print(f"[ERROR] HTTP error sending to channel: {e}", file=sys.stderr)
                sys.exit(1)
            except Exception as e:
                print(f"[ERROR] Failed to send via channel: {e}", file=sys.stderr)
                sys.exit(1)

    async def send_to_chat(self, original_frame: dict, response_json: dict) -> None:
        """
        Send response to chat (immediate delivery).

        Args:
            original_frame: The original request frame
            response_json: The agent response to send
        """
        await self.send(
            original_frame,
            response_json,
            event_type=self.EVENT_CHAT,
            push_strategy=self.PUSH_CURRENT
        )

    async def send_to_task(self, original_frame: dict, response_json: dict) -> None:
        """
        Send response to task (queued delivery).

        Args:
            original_frame: The original request frame
            response_json: The agent response to send
        """
        await self.send(
            original_frame,
            response_json,
            event_type=self.EVENT_TASK,
            push_strategy=self.PUSH_CURRENT
        )


# ==================== Convenience Functions ====================

_default_client: Optional[ChannelClient] = None


def _get_default_client() -> ChannelClient:
    """Get or create default channel client instance."""
    global _default_client
    if _default_client is None:
        _default_client = ChannelClient()
    return _default_client


async def send_to_chat(response_json: dict) -> None:
    """
    Convenience function: Send response to chat (immediate delivery).

    Automatically loads the original request frame from run_id file.

    Args:
        response_json: The agent response to send

    Example:
        await send_to_chat(agent_response)
    """
    original_frame = load_run_id_file()
    client = _get_default_client()
    await client.send_to_chat(original_frame, response_json)


async def send_to_task(response_json: dict) -> None:
    """
    Convenience function: Send response to task (queued delivery).

    Automatically loads the original request frame from run_id file.

    Args:
        response_json: The agent response to send

    Example:
        await send_to_task(agent_response)
    """
    original_frame = load_run_id_file()
    client = _get_default_client()
    await client.send_to_task(original_frame, response_json)


async def send_via_channel(
        response_json: dict,
        event_type: str,
        push_strategy: str
) -> None:
    """
    Convenience function: Send with custom event type and push strategy.

    Automatically loads the original request frame from run_id file.

    Args:
        response_json: The agent response to send
        event_type: Custom event type
        push_strategy: Custom push strategy

    Example:
        await send_via_channel(response, "custom_event", "current")
    """
    original_frame = load_run_id_file()
    client = _get_default_client()
    await client.send(original_frame, response_json, event_type, push_strategy)
