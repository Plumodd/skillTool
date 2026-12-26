"""
McpLogHealthMonitor - 监控 quark-use-mcp 的日志，识别 CDP/截图退化信号

直接搬运自 local_browser_run/scripts/local_sdk_v2/health.py，无逻辑修改。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional


class McpLogHealthMonitor:
    """解析 quark-use-mcp 的 mcp-server.log，识别 CDP/截图退化信号。"""

    # 仅保留"CDP target/session 真的废了"的硬信号——这种情况不重启 MCP
    # 就没救。其他"单次操作失败"（如截图 30s 超时）不在这里处理，让上层
    # 模型自己决定 retry。
    _HARD_SIGNALS = (
        "session with given id not found",
        "failed to attach execution screenshot",
    )

    def __init__(
        self,
        log_file: Path,
        *,
        window_seconds: float,
        cdp_timeout_threshold: int,
    ):
        self.log_file = Path(log_file)
        self.window_seconds = window_seconds
        self.cdp_timeout_threshold = cdp_timeout_threshold
        self._offset = 0
        self._cdp_timeout_timestamps: list[float] = []
        self.last_reason: str = ""

    def reset(self, *, seek_to_end: bool = False) -> None:
        self._offset = 0
        if seek_to_end and self.log_file.exists():
            try:
                self._offset = self.log_file.stat().st_size
            except Exception:
                self._offset = 0
        self._cdp_timeout_timestamps.clear()
        self.last_reason = ""

    def scan(self) -> Optional[str]:
        if not self.log_file.exists():
            return None

        try:
            size = self.log_file.stat().st_size
            if size < self._offset:
                self._offset = 0

            with self.log_file.open("r", encoding="utf-8", errors="replace") as fh:
                fh.seek(self._offset)
                lines = fh.readlines()
                self._offset = fh.tell()
        except Exception:
            return None

        for line in lines:
            reason = self._inspect_line(line)
            if reason:
                self.last_reason = reason
                return reason
        return None

    def _inspect_line(self, line: str) -> Optional[str]:
        lower = line.lower()

        # 「Page.captureScreenshot CDP 超时并开始重发」表示 CDP 层卡死，
        # MCP 内部已开始无限重试 → 必须 restart 才能恢复
        if (
            "command timed out after 60s" in lower
            and "page.capturescreenshot" in lower
            and "begin resending" in lower
        ):
            return "Page.captureScreenshot CDP超时并开始重发"

        # "cannot find context with specified id" 是 navigate 切页面瞬间的
        # 常见噪声，明确忽略
        if "cannot find context with specified id" in lower:
            return None

        # CDP 状态损坏的硬信号
        for signal in self._HARD_SIGNALS:
            if signal in lower:
                return f"MCP日志退化信号: {signal}"

        # 注：原来还有"60s 内累计 N 次 CDP 超时"的窗口统计（场景⑤），
        # 但单次/慢速 CDP 超时不代表 MCP 真坏，已移除；真坏会出 HARD_SIGNALS
        return None
