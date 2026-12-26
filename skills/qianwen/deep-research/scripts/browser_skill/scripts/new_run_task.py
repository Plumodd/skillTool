# scripts/new_run_task.py

import sys
import os
import asyncio
import contextlib
import signal
from pathlib import Path

from utils.logging_setup import (
    set_log_file, get_logger, ensure_browser_sdk_file_logging,
    ensure_extra_sdk_file_logging, enable_terminal_output,
    RotatingStreamToFile, _parse_size,
)
from utils.paths import get_log_dir
from utils.proxy import clear_local_proxy


def _setup() -> None:
    _log_dir = Path(get_log_dir())
    _log_dir.mkdir(parents=True, exist_ok=True)

    max_bytes = _parse_size(os.getenv("LOG_MAX_SIZE", "100M"))
    interval  = int(os.getenv("LOG_ROTATE_INTERVAL_SECONDS", "86400"))
    count     = int(os.getenv("LOG_BACKUP_COUNT", "10"))

    sys.stderr = RotatingStreamToFile(
        sys.stderr, _log_dir / "new_run_task_stderr.log",
        passthrough_filter=lambda line: "| AgentBay |" not in line,
        max_bytes=max_bytes, interval_seconds=interval, backup_count=count,
    )
    sys.stdout = RotatingStreamToFile(
        sys.stdout, _log_dir / "new_run_task_stdout.log",
        passthrough_filter=(lambda line: True) if any(arg in ("--help", "-h") for arg in sys.argv[1:]) else None,
        max_bytes=max_bytes, interval_seconds=interval, backup_count=count,
    )

    set_log_file(str(_log_dir / "new_run_task.log"))
    ensure_browser_sdk_file_logging()
    ensure_extra_sdk_file_logging(["new_browser_sdk", "agentbay"])
    # 只让心跳 logger 直写真实 stdout；其他 logger（new_run_task / executor.new_ws_loop
    # 等）只落文件，避免 [Ping]/[WsLoop]/[操作]/[结果] 等噪音污染父进程 stdout 通道
    # （父进程消费 stdout 的协议数据来自 LocalEventSink 的 NDJSON 事件，见
    # executor/local_event_sink.py）。
    enable_terminal_output("browser.heartbeat")

    clear_local_proxy()


_setup()

logger = get_logger(__name__)

import logging
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("websockets").setLevel(logging.WARNING)


@contextlib.asynccontextmanager
async def _make_wuying_sdk_cm(url: str):
    """云端浏览器（wuying / 夸克 SDK）入口"""
    from new_browser_sdk import NewBrowserSDKToolkit, NewBrowserSDKConfig
    from utils.updata_message import get_communication_context

    com = get_communication_context()

    try:
        sdk_config = NewBrowserSDKConfig.create(session_key=com.session_key)
        logger.info(f"[new_run_task] SDK before user_id: {sdk_config.user_id}")
        if sdk_config.user_id.startswith("sh"):
            sdk_config.user_id = "skillhub_2ca6ed3bdc9deb9hfahfdla342vcds"
        logger.info(f"[new_run_task] SDK after user_id: {sdk_config.user_id}")
    except Exception as e:
        logger.error(
            f"[new_run_task] NewBrowserSDKConfig.create() 失败: "
            f"{type(e).__name__}: {e}",
            exc_info=True,
        )
        raise

    async with NewBrowserSDKToolkit(sdk_config) as sdk:
        await sdk._ensure_connected(initial_url=url)
        logger.info("[new_run_task] wuying SDK 已连接")
        yield sdk


@contextlib.asynccontextmanager
async def _make_local_sdk_cm(url: str):
    """本地浏览器入口（BROWSER_BACKEND=local, mode=qri）

    使用 local_browser_sdk：
      - BrowserLauncher：探测 9200 端口，活的直接 attach，否则 spawn Quark/Chrome/Edge
      - ManagedStdioMcpProcess：拉起 @public/browser-remote-interface MCP 子进程
      - 与 cowork-agent BrowserUseTool 共用同一个 npm 包，工具 schema 完全对齐
    """
    from local_browser_sdk import LocalBrowserSDKFactory, LocalBrowserSDKConfig
    from local_browser_sdk.browser_launcher import BrowserLaunchError

    cfg = LocalBrowserSDKConfig.from_env()
    try:
        sdk = await LocalBrowserSDKFactory.connect(cfg)
    except BrowserLaunchError as exc:
        # 找不到浏览器 → stdout 输出 done 事件让父进程展示给用户
        logger.error(f"[new_run_task] 本地浏览器启动失败: {exc}")
        try:
            from executor.local_event_sink import emit_done
            emit_done(
                success=False,
                result=f"未找到本地浏览器: {exc}",
                extra={"error_type": "browser_not_found"},
            )
        except Exception:
            pass
        raise

    try:
        await sdk._ensure_connected(initial_url=url)
        logger.info("[new_run_task] local SDK 已连接")
        yield sdk
    finally:
        await sdk.disconnect()

@contextlib.asynccontextmanager
async def _make_host_native_sdk_cm(url: str, new_tab: bool = False):
    """本地浏览器入口（BROWSER_BACKEND=local, mode=native）

    通过 Skill IPC (qwen_agent_skill_sdk.ctx.call_tool) 调用宿主 native 浏览器能力：
      - browser.get_tools          → 拉取工具集（新版 native tools）
      - browser.execute            → 执行工具
      - browser.get_connection_config → 可选，当前 flow 不使用
    """
    from host_browser_sdk import HostNativeBrowserSDK

    sdk = HostNativeBrowserSDK(new_tab=new_tab)
    yielded = False
    try:
        await sdk._ensure_connected(initial_url=url)
        logger.info("[new_run_task] host_native SDK 已就绪 (mode=native)")
        yielded = True
        yield sdk
    finally:
        if not yielded:
            await sdk.disconnect()

def _make_sdk_cm(url: str, new_tab: bool = False):
    """根据 BROWSER_BACKEND / BROWSER_MODE 选择 SDK"""
    backend = os.getenv("BROWSER_BACKEND", "").strip().lower()
    if backend == "local":
        from utils.browser_mode import current_browser_mode, current_browser_mode_source
        mode = current_browser_mode()
        logger.info(
            f"[new_run_task] backend=local mode={mode} "
            f"(source={current_browser_mode_source()})"
        )
        if mode == "native":
            return _make_host_native_sdk_cm(url, new_tab=new_tab)
        if new_tab:
            raise ValueError('--new-tab requires the host native browser backend')
        return _make_local_sdk_cm(url)
    if new_tab:
        raise ValueError('--new-tab requires the host native browser backend')
    logger.info(f"[new_run_task] backend={backend or 'wuying'}（默认），使用云端 SDK")
    return _make_wuying_sdk_cm(url)

async def main() -> None:
    from executor.task_runner import TaskRunnerConfig, make_arg_parser, run

    parser = make_arg_parser("基于 NewBrowserSDK 的浏览器任务执行器")
    parser.add_argument('--new-tab', action='store_true', help='在宿主 native 模式中明确新建起始标签页；续跑不传')
    args = parser.parse_args()

    config = TaskRunnerConfig(
        task=args.task,
        url=args.url,
        max_iterations=args.max_iterations,
        gui_mode=not args.no_gui,
        risk_confirmed=args.risk_confirmed,
        task_id=args.task_id,
        task_brief=args.task_brief,
    )

    await run(
        config=config,
        sdk_cm_factory=lambda: _make_sdk_cm(args.url, new_tab=args.new_tab),
        logger=logger,
    )


async def _main_with_shutdown_signal() -> None:
    task = asyncio.create_task(main())
    loop = asyncio.get_running_loop()

    def _request_cancel(signum: int) -> None:
        logger.info(f"[new_run_task] 收到终止信号 signum={signum}，请求优雅退出")
        task.cancel()

    signals = []
    if hasattr(signal, "SIGTERM"):
        signals.append(signal.SIGTERM)
    for sig in signals:
        try:
            loop.add_signal_handler(sig, _request_cancel, int(sig))
        except (NotImplementedError, RuntimeError):
            try:
                signal.signal(
                    sig,
                    lambda signum, _frame: loop.call_soon_threadsafe(
                        _request_cancel,
                        signum,
                    ),
                )
            except Exception:
                logger.debug(
                    f"[new_run_task] 注册信号处理失败 signum={int(sig)}",
                    exc_info=True,
                )

    await task


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    import warnings
    warnings.filterwarnings(
        "ignore", category=RuntimeWarning,
        message=".*Event loop is closed.*",
    )
    if sys.platform == "win32":
        warnings.filterwarnings(
            "ignore", category=ResourceWarning,
            message=".*unclosed transport.*",
        )

    # ★ 顶层保护：异常全部交给 task_runner 的兜底逻辑处理
    try:
        asyncio.run(_main_with_shutdown_signal())
    except KeyboardInterrupt:
        logger.info("[new_run_task] 用户中断")
    except SystemExit:
        raise
    except BaseException as exc:
        # ★ 只记日志，不写业务输出
        # 业务兜底（发失败信号）由 task_runner.run() 内部负责
        # 这里只处理 task_runner 本身都没跑起来的极端情况（如 import 失败）
        logger.error(
            f"[new_run_task] 顶层未捕获异常: {type(exc).__name__}: {exc}",
            exc_info=True,
        )
        # ★ Host 子进程模式：补发 done 事件让父进程拿到结果
        try:
            from utils.browser_mode import is_native_mode, is_qri_mode
            if is_qri_mode() or is_native_mode():
                from executor.local_event_sink import emit_done
                emit_done(
                    success=False,
                    result=f"任务启动失败: {type(exc).__name__}: {exc}",
                    extra={"error_type": "top_level_exception"},
                )
        except Exception:
            pass
        sys.exit(1)
