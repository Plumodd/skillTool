"""
LocalBrowserSDKFactory - 本地浏览器 SDK 工厂

connect() 完成以下编排：
  1. 从环境变量构建 LocalBrowserSDKConfig
  2. BrowserLauncher.ensure_ready() —— 探测 / 启动浏览器
  3. ManagedStdioMcpProcess.start() —— 拉起 QRI MCP 子进程
  4. 返回 LocalBrowserSDK（async context manager）

任何环节失败都会回收已分配的资源后抛出异常。
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from .browser_launcher import BrowserLauncher, BrowserLaunchError
from .config import LocalBrowserSDKConfig
from .mcp_process import ManagedStdioMcpProcess
from .tab_stabilizer import ensure_active_tab, UnsupportedBrowserContextError
from .toolkit import LocalBrowserSDK

logger = logging.getLogger(__name__)

def _get_warmup_seconds() -> float:
    """
    Quark CDP page session warmup 时长。
    实测启动后必须等 ~30s 才能让 CDP page session 真正就绪，
    否则首次 navigate→screenshot 会卡 60s 超时。
    """
    try:
        return max(0.0, float(os.environ.get("LOCAL_BROWSER_WARMUP_SECONDS", "20")))
    except (TypeError, ValueError):
        return 20.0


class LocalBrowserSDKFactory:
    """本地浏览器 SDK 工厂。"""

    @staticmethod
    async def connect(
        config: Optional[LocalBrowserSDKConfig] = None,
    ) -> LocalBrowserSDK:
        """
        建立本地浏览器 SDK 连接。

        失败时确保已经创建的浏览器进程 / MCP 子进程被正确清理。
        """
        cfg = config or LocalBrowserSDKConfig.from_env()

        launcher = BrowserLauncher(cfg)
        process: Optional[ManagedStdioMcpProcess] = None

        try:
            # 1. 启动 / attach 浏览器
            endpoint = await launcher.ensure_ready()
            # ★ 用实际探测到 / 启动后的 endpoint 覆盖 config，传给 MCP
            cfg.cdp_endpoint = endpoint

            # 2. 启动 MCP + 稳定化 tab；attach 复用 Chrome 时可能碰到
            #    "Browser context management is not supported." → 强杀重启一次
            process, output_dir = await LocalBrowserSDKFactory._start_mcp_and_stabilize(
                cfg, launcher, allow_respawn=True,
            )

            logger.info(
                "[LocalBrowserSDK] connected backend=%s browser=%s attached=%s "
                "cdp=%s mcp_pid=%s output_dir=%s",
                cfg.backend,
                launcher.browser_type,
                launcher.is_attached,
                cfg.cdp_endpoint,
                process.pid,
                output_dir,
            )
            return LocalBrowserSDK(process, launcher, cfg)
        except BaseException:
            # 失败回收：先关 MCP，再关浏览器
            if process is not None:
                try:
                    await process.stop()
                except Exception as exc:
                    logger.warning(
                        "[LocalBrowserSDK] connect 失败时 MCP stop 异常: %s", exc
                    )
            try:
                await launcher.close()
            except Exception as exc:
                logger.warning(
                    "[LocalBrowserSDK] connect 失败时 BrowserLauncher close 异常: %s",
                    exc,
                )
            raise

    @staticmethod
    async def _start_mcp_and_stabilize(
        cfg: LocalBrowserSDKConfig,
        launcher: BrowserLauncher,
        *,
        allow_respawn: bool,
    ) -> tuple[ManagedStdioMcpProcess, Path]:
        """
        启动 MCP 子进程 → warmup → ensure_active_tab。

        若 ensure_active_tab 抛 UnsupportedBrowserContextError（attach 到的
        Chrome 已无可用 BrowserContext），且 allow_respawn=True，则：
          1. 停掉当前 MCP
          2. 让 BrowserLauncher 强杀端口占用进程 + 重新 spawn 干净 Chrome
          3. 递归调用本函数一次（allow_respawn=False，避免死循环）

        Returns:
            (process, output_dir)
        """
        output_dir = _make_session_output_dir(cfg.output_root)
        process = ManagedStdioMcpProcess(cfg, output_dir)
        await process.start()

        # Quark 启动后 ~20-30s 内 CDP page session 仍在异步初始化，
        # 此时执行 navigate 会让旧 sessionId 被静默吊销，后续
        # Page.captureScreenshot 卡 60s。实测必须 sleep 30s。
        # 可通过 LOCAL_BROWSER_WARMUP_SECONDS 调整（默认 20）。
        warmup_seconds = _get_warmup_seconds()
        # if warmup_seconds > 0:
        #     logger.info(
        #         "[LocalBrowserSDK] CDP page session warmup sleep %.1fs"
        #         " 后再做 tab 稳定化", warmup_seconds,
        #     )
        #     await asyncio.sleep(warmup_seconds)

        try:
            await ensure_active_tab(process)
        except UnsupportedBrowserContextError as exc:
            if not allow_respawn:
                logger.error(
                    "[LocalBrowserSDK] respawn 后仍报 context 不可用，放弃: %s", exc,
                )
                # 让上层回收资源
                try:
                    await process.stop()
                except Exception:
                    pass
                raise
            logger.warning(
                "[LocalBrowserSDK] 检测到 attach 的 Chrome 无可用 BrowserContext，"
                "kill+respawn 后重试一次: %s", exc,
            )
            # 1) 停旧 MCP（它的 wsUrl 绑在旧 Chrome 上，必须重开）
            try:
                await process.stop()
            except Exception as stop_exc:
                logger.warning(
                    "[LocalBrowserSDK] respawn 前 MCP stop 异常（忽略）: %s",
                    stop_exc,
                )
            # 2) 强杀端口进程 + spawn 新 Chrome
            new_endpoint = await launcher.force_kill_and_respawn()
            cfg.cdp_endpoint = new_endpoint
            # 3) 递归重试一次
            return await LocalBrowserSDKFactory._start_mcp_and_stabilize(
                cfg, launcher, allow_respawn=False,
            )
        except Exception as exc:
            # 其他异常：只告警，不阻断（保持原有行为）
            logger.warning(
                "[LocalBrowserSDK] ensure_active_tab 异常（继续）: %s: %s",
                type(exc).__name__, exc,
            )
        return process, output_dir

    @staticmethod
    @asynccontextmanager
    async def connect_cm(
        config: Optional[LocalBrowserSDKConfig] = None,
    ) -> AsyncIterator[LocalBrowserSDK]:
        """
        async context manager 包装，符合 task_runner.sdk_cm_factory 约定。
        """
        sdk = await LocalBrowserSDKFactory.connect(config)
        try:
            yield sdk
        finally:
            await sdk.disconnect()


def _make_session_output_dir(output_root: Path) -> Path:
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:8]
    path = Path(output_root) / f"session_{timestamp}_{suffix}"
    path.mkdir(parents=True, exist_ok=True)
    return path
