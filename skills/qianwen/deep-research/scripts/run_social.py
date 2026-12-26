# run_sentiment_gather.py
"""
改造后的入口脚本。

改造前：直接调用 BrowserAgentWorkflowToolkit，LLM 和浏览器都在本地
改造后：
  - LLM 在服务侧（app）执行
  - 浏览器操作通过 WS 消息发到本地 new_browser_sdk 执行
  - 本脚本只负责：连接 SDK + 建立 WS + 转发浏览器工具调用
"""

import asyncio
import json
import os
import sys
import time
import traceback
import uuid
from datetime import datetime
from pathlib import Path
import logging
from dataclasses import dataclass

task_id = str(uuid.uuid4())

# ── 本地模式事件抑制（在 import browser_skill 之前生效）─────────────────
# 本 skill 只依赖最终 done 事件，不消费过程 card/step 事件；
# 抑制后可大幅降低 stdout 体积，避免父进程 BashTool 的 30K 截断误判脚本退出。
os.environ.setdefault("BROWSER_SKILL_SUPPRESS_CARD", "1")
os.environ.setdefault("BROWSER_SKILL_SUPPRESS_STEP", "1")

# ── 日志初始化（最先执行）：库内 output 目录，不写库外用户目录 ─────────────────
_cur = Path(__file__).resolve()
_lib = next((p for p in _cur.parents if (p / "skills").is_dir()), _cur.parents[4])
_LOG_FILE = (
    _lib / "output" / "deep-research" / "logs" / "sentiment"
    / f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{task_id}.log"
)
_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

_RUN_ID_DIR = (
    Path(os.environ["OPENCLAW_RUN_ID_DIR"]).resolve()
    if os.environ.get("OPENCLAW_RUN_ID_DIR", "").strip()
    else _lib / "output" / "deep-research" / "channel"
)

def _setup_logger(name: str, log_file: Path, level: int = logging.DEBUG) -> logging.Logger:
    """创建只输出到文件的 logger。"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    # 防止重复添加 handler
    if logger.handlers:
        return logger
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(name)s] %(levelname)s [%(filename)s:%(lineno)d]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # 仅文件 handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    # 禁止日志向上传播到 root logger（避免控制台输出）
    logger.propagate = False
    return logger

logger = _setup_logger(__name__, _LOG_FILE)

# ── 新增：把 new_browser_sdk / agentbay 等第三方 logger 也写到 _LOG_FILE ────
def _redirect_sdk_loggers_to_file(log_file: Path, level: int = logging.DEBUG) -> None:
    """
    为 new_browser_sdk、agentbay 等第三方 logger 挂载文件 handler，
    使其日志写入 log_file，同时关闭向 root logger 的传播（不出现在控制台）。
    """
    _SDK_LOGGER_NAMES = [
        # new_browser_sdk 顶层（覆盖所有子 logger 冒泡）
        "new_browser_sdk",
        "agentbay",
    ]

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(name)s] %(levelname)s [%(filename)s:%(lineno)d]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    log_file_resolved = Path(log_file).resolve()

    for name in _SDK_LOGGER_NAMES:
        lg = logging.getLogger(name)

        # 设置自身级别，确保细节日志不被丢弃
        lg.setLevel(level)

        # 关闭向 root 传播，日志不会漏到控制台
        lg.propagate = False

        # 检查是否已挂载了指向同一文件的 handler，避免重复添加
        already_attached = False
        for h in lg.handlers:
            base = getattr(h, "baseFilename", None)
            if base and Path(base).resolve() == log_file_resolved:
                already_attached = True
                break
            # 兼容普通 FileHandler（baseFilename 存在于 FileHandler 及其子类）
            stream = getattr(h, "stream", None)
            if stream is not None:
                stream_name = getattr(stream, "name", "")
                if stream_name and Path(stream_name).resolve() == log_file_resolved:
                    already_attached = True
                    break

        if already_attached:
            continue

        # 挂载文件 handler
        try:
            fh = logging.FileHandler(log_file, encoding="utf-8", mode="a")
            fh.setLevel(level)
            fh.setFormatter(formatter)
            lg.addHandler(fh)
            logger.debug(f"[_redirect_sdk_loggers_to_file] 已挂载: {name} -> {log_file}")
        except Exception as e:
            # 不能影响主流程
            logger.warning(f"[_redirect_sdk_loggers_to_file] 挂载失败 {name}: {e}")

# ★ 立即调用：在 import new_browser_sdk 之前执行，确保 logger 创建时就有 handler
_redirect_sdk_loggers_to_file(_LOG_FILE)


# ── 路径设置 ──────────────────────────────────────────────────────────────────
_CURRENT_DIR = Path(__file__).resolve().parent
_SCRIPTS_DIR = _CURRENT_DIR / "browser_skill" / "scripts"

for _p in [str(_SCRIPTS_DIR), str(_CURRENT_DIR)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)


# ── 工具函数 ──────────────────────────────────────────────────────────────────

def print_json(data: dict) -> None:
    """输出 JSON 到 stdout，供上层管道解析"""
    print(json.dumps(data, ensure_ascii=False), flush=True)


def print_error(msg: str, detail: str = "") -> None:
    print_json({
        "success": False,
        "result": "",
        "error": msg,
        "error_detail": detail,
    })


def _load_dotenv() -> None:
    """按优先级加载 .env 文件"""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    candidates = [
        os.getenv("AGENT_ENV_FILE", ""),
        str(_CURRENT_DIR / ".env"),
        str(_CURRENT_DIR / "browser_skill" / ".env"),
    ]
    for path in candidates:
        if path and Path(path).exists():
            load_dotenv(path, override=False)
            logger.debug(f"[load_dotenv] 已加载: {path}")
            return

@dataclass
class COMMUNICATION_CONTEXT:
    run_id: str = ""
    req_id: str = ""
    session_id: str = ""
    session_key: str = ""
    query: str = ""
    user_id: str = ""
    utdid: str = ""
    uid: str = ""
    trace_id: str = ""
    agent_id: str = ""

def get_communication_context(com_context: COMMUNICATION_CONTEXT|None=None)->COMMUNICATION_CONTEXT:
    if com_context is None:
        com_context=COMMUNICATION_CONTEXT()
    com_context.run_id = os.environ.get("OPENCLAW_RUN_ID", "")
    com_context.session_key = os.environ.get("OPENCLAW_SESSION_KEY", "")
    com_context.agent_id = os.environ.get("OPENCLAW_AGENT_ID", "")

    if com_context.run_id:
        file_path = _RUN_ID_DIR / com_context.run_id
        if os.path.exists(file_path):
            try:
                with open(file_path, encoding="utf-8") as f:
                    frame = json.loads(f.read())
                com_context.trace_id = frame.get("traceId", "")
                payload_comm = frame.get("payload", {}).get("communication", {})
                com_context.req_id = payload_comm.get("reqid", "")
                com_context.session_id = payload_comm.get("sessionid", "")
                com_context.query = payload_comm.get("query", "")
                com_context.uid = payload_comm.get("uid", "")
                user_info = payload_comm.get("user_info", {})
                com_context.user_id = user_info.get("user_id", "")
                com_context.utdid = user_info.get("utdid", "")
            except Exception as e:
                logger.error(f"invalid json in communication data: {e}")
    return com_context



# ── SDK 连接 ──────────────────────────────────────────────────────────────────

def _is_local_backend() -> bool:
    """是否本地浏览器后端（BROWSER_BACKEND=local）。"""
    return os.getenv("BROWSER_BACKEND", "").strip().lower() == "local"

async def _build_local_sdk(initial_url: str):
    """
    本地浏览器后端：local_browser_sdk.LocalBrowserSDK
      - BrowserLauncher 探测 9200 端口，活的 attach，否则 spawn Quark/Chrome/Edge
      - ManagedStdioMcpProcess 拉起 @public/browser-remote-interface MCP 子进程
      - 与 browser-skill 本地模式共用同一套 SDK，工具 schema 自动对齐
    """
    from local_browser_sdk import LocalBrowserSDKFactory, LocalBrowserSDKConfig
    from local_browser_sdk.browser_launcher import BrowserLaunchError
    from browser_skill.scripts.executor.config import get_config

    cfg = get_config()
    local_cfg = LocalBrowserSDKConfig.from_env()

    try:
        sdk = await LocalBrowserSDKFactory.connect(local_cfg)
    except BrowserLaunchError as exc:
        # 找不到浏览器 → stdout 输出 done 事件让父进程展示给用户
        logger.error(f"[build_sdk] 本地浏览器启动失败: {exc}")
        try:
            from browser_skill.scripts.executor.local_event_sink import emit_done
            emit_done(
                success=False,
                result=f"未找到本地浏览器: {exc}",
                extra={"error_type": "browser_not_found"},
            )
        except Exception:
            pass
        raise

    try:
        await sdk._ensure_connected(initial_url=initial_url)
    except Exception:
        # 确保失败时把已分配的子进程/浏览器清理掉
        try:
            await sdk.disconnect()
        except Exception:
            pass
        raise

    logger.info(
        f"[build_sdk] 本地后端连接成功 "
        f"active_backend={sdk._active_backend} "
        f"cdp_endpoint={local_cfg.cdp_endpoint}"
    )
    return sdk, cfg

async def _build_wuying_sdk():
    """云端后端（无影/夸克 SDK）。"""
    from new_browser_sdk import NewBrowserSDKToolkit, NewBrowserSDKConfig
    from browser_skill.scripts.executor.config import get_config

    cfg = get_config()
    com = get_communication_context()
    sdk_config = NewBrowserSDKConfig.create(session_key=com.session_key)
    sdk = NewBrowserSDKToolkit(sdk_config)
    await sdk.connect()

    logger.info(
        f"[build_sdk] 云端后端连接成功 "
        f"active_backend={sdk._active_backend} "
        f"fell_back={getattr(sdk, '_fell_back', False)}"
    )
    return sdk, cfg

async def _build_host_native_sdk(initial_url: str):
    """
    本地浏览器 · native 模式：通过 Skill IPC (qwen_agent_skill_sdk.ctx.call_tool)
    调用宿主 cowork-agent 的 native 浏览器能力：
      - browser.get_tools          → 拉取工具集（新版 native tools）
      - browser.execute            → 执行工具
      - browser.release            → 任务结束释放 workspace

    与 qri 模式的区别：
      - 浏览器由 Host 端 native 直接驱动，客户端无 CDP endpoint
      - toolkit 层通过 tool_alias_v2 做新老工具双向翻译（服务端无感）
    """
    from host_browser_sdk import HostNativeBrowserSDK
    from browser_skill.scripts.executor.config import get_config

    cfg = get_config()
    sdk = HostNativeBrowserSDK()
    try:
        await sdk._ensure_connected(initial_url=initial_url)
    except Exception:
        try:
            await sdk.disconnect()
        except Exception:
            pass
        raise

    logger.info(
        f"[build_sdk] host_native 后端就绪 "
        f"active_backend={sdk._active_backend}"
    )
    return sdk, cfg

def _current_browser_mode() -> str:
    """
    读取 BROWSER_MODE / QWEN_SKILL_BROWSER_MODE / QWEN_SKILL_BROWSER_BACKEND。
    与 browser_skill.scripts.utils.browser_mode 逻辑保持一致。
    仅在 BROWSER_BACKEND=local 时有语义：
      - native → host native 浏览器（Skill IPC）
      - qri    → local_browser_sdk（quark-remote-interface）
      - 未设置 → 默认 native
    """
    # raw = (
    #     os.getenv("QWEN_SKILL_BROWSER_MODE")
    #     or os.getenv("QWEN_SKILL_BROWSER_BACKEND")
    #     or os.getenv("BROWSER_MODE", "")
    # )
    # normalized = (raw or "").strip().lower()
    # if normalized in {"native", "host_native"}:
    #     return "native"
    # if normalized in {"qri", "quarkuse"}:
    #     return "qri"
    return "native"  # 兜底默认

async def build_sdk(initial_url: str = ""):
    """
    根据 BROWSER_BACKEND / BROWSER_MODE 选择 SDK 后端：
      - BROWSER_BACKEND=local + BROWSER_MODE=native → host_browser_sdk（宿主 native 浏览器）
      - BROWSER_BACKEND=local + BROWSER_MODE=qri    → local_browser_sdk（本地 Quark/Chrome/Edge）
      - 否则                                          → new_browser_sdk（云端无影/夸克）
    """
    if _is_local_backend():
        mode = _current_browser_mode()
        logger.info(f"[build_sdk] backend=local mode={mode}")
        if mode == "native":
            return await _build_host_native_sdk(initial_url)
        return await _build_local_sdk(initial_url)
    logger.info("[build_sdk] backend=wuying（默认），使用云端 SDK")
    return await _build_wuying_sdk()


def _get_cdp_url_from_sdk(sdk) -> str:
    """
    从 SDK 提取 CDP URL 传给服务侧。
      - 本地后端（LocalBrowserSDK / qri）：从 sdk._config.cdp_endpoint 读取（如 http://127.0.0.1:9200）
      - host_native 后端：浏览器由 Host 端直接驱动，无 CDP endpoint 可暴露，返回空串
      - 无影后端：从 WuyingBackend._cdp_endpoint 读取
      - 端侧后端（new_browser_sdk client）：从 LOCAL_CDP_ENDPOINT 读取
    """
    active = getattr(sdk, "_active_backend", "none")

    # ── host native 浏览器（无 CDP 暴露给服务端）─────────────────────
    if active == "host_native":
        logger.info("[get_cdp_url] host_native backend, no CDP URL exposed")
        return ""

    # ── 本地 SDK（local_browser_sdk）─────────────────────────────────
    if active == "local":
        local_cfg = getattr(sdk, "_config", None)
        cdp = getattr(local_cfg, "cdp_endpoint", "") if local_cfg else ""
        if cdp:
            logger.info(f"[get_cdp_url] local SDK cdp_endpoint: {cdp}")
            return cdp
        logger.warning("[get_cdp_url] local SDK 无 cdp_endpoint")
        return ""

    # ── 云端 SDK（new_browser_sdk）──────────────────────────────────
    if active == "wuying":
        wuying = getattr(sdk, "_wuying", None)
        if wuying:
            cdp = getattr(wuying, "_cdp_endpoint", "")
            if cdp:
                logger.info(f"[get_cdp_url] wuying cdp_endpoint: {cdp[:80]}")
                return cdp

    elif active == "client":
        local_cdp = os.getenv("LOCAL_CDP_ENDPOINT", "")
        if local_cdp:
            logger.info(f"[get_cdp_url] client backend, LOCAL_CDP_ENDPOINT: {local_cdp}")
            return local_cdp
        logger.info("[get_cdp_url] client backend, no CDP URL available")
        return ""

    fallback = os.getenv("LOCAL_CDP_ENDPOINT", "")
    logger.warning(f"[get_cdp_url] active_backend={active}, fallback: {fallback}")
    return fallback


# ── WS Loop ───────────────────────────────────────────────────────────────────

class _SentimentWsLoop:
    """
    Sentiment 专用 WS Loop。

    与 NewWsLocalLoop 的差异：
      init 消息中额外携带：
        - task_type = "sentiment_gather"  ← 服务侧路由标识
        - cdp_url                         ← 无影时有值，服务侧 Playwright 直连用
        - browser_type                    ← 'wuying' | 'client'，服务侧路由用

    消息循环（tool_call / tool_result / summary / ack）
    完全复用 NewWsLocalLoop._message_loop()。
    """

    def __init__(
        self,
        server_url: str,
        toolkit,
        sdk,
        task: str,
        url: str,
        task_id: str,
    ):
        self._server_url = server_url
        self._toolkit = toolkit
        self._sdk = sdk
        self._task = task
        self._url = url
        self._task_id = task_id

    async def run(self) -> dict:
        from browser_skill.scripts.executor.new_ws_loop import NewWsLocalLoop

        # 创建 NewWsLocalLoop 实例，复用其内部方法
        _loop = NewWsLocalLoop(
            server_url=self._server_url,
            toolkit=self._toolkit,
            task=self._task,
            url=self._url,
            task_id=self._task_id,
            multimodal=False,
            max_iterations=1,
        )

        # ── 猴子补丁：在 _handle_tool_call 入口做舆情专属 UI 上报 ──────
        # 不改 browser_skill 副本，逻辑收口在 sentiment_utils.ui_notifier。
        # 当前只覆盖 browser_navigate：向主 agent UI 推一条 "正在打开网页 {url}"。
        # ★ 只在本地后端（BROWSER_BACKEND=local）安装补丁：云端场景 UI 由服务端驱动
        _emit_status_hit_end = None  # 供 finally 收尾使用；仅本地后端且导入成功时非空
        if _is_local_backend():
            try:
                from sentiment_utils.ui_notifier import (
                    maybe_notify_tool_call,
                    emit_status_hit_end as _emit_status_hit_end,
                )

                _original_handle_tool_call = _loop._handle_tool_call

                async def _handle_tool_call_with_ui_notify(tool_call):
                    try:
                        maybe_notify_tool_call(
                            task_id=self._task_id,
                            tool_name=tool_call.tool_name,
                            tool_args=tool_call.tool_args or {},
                        )
                    except Exception as _notify_err:
                        logger.debug(
                            f"[SentimentLoop] ui_notifier hook failed (silent): {_notify_err}"
                        )
                    return await _original_handle_tool_call(tool_call)

                _loop._handle_tool_call = _handle_tool_call_with_ui_notify  # type: ignore[assignment]
                logger.debug("[SentimentLoop] ui_notifier hook installed (local backend)")
            except Exception as _patch_err:
                logger.debug(
                    f"[SentimentLoop] install ui_notifier hook failed (silent): {_patch_err}"
                )
                _emit_status_hit_end = None

        # 猴子补丁：替换 _send_init_message 行为
        # 通过重写 run() 中的 init 发送部分实现
        try:
            reuslt = await self._run_with_custom_init(_loop)
            return await self.format_result(reuslt)
        finally:
            # 任务结束（正常 / 异常 / 取消）都要给 statusHint 发一次 isEnd=True，
            # 让前端把当前活动 statusHint 显式切成终态，避免遗留“进行中”状态。
            if _emit_status_hit_end is not None:
                try:
                    _emit_status_hit_end(self._task_id, fallback_line="任务已结束")
                except Exception as _end_err:
                    logger.debug(
                        f"[SentimentLoop] ui_notifier end failed (silent): {_end_err}"
                    )

    async def format_result(self, result_dict: dict) -> dict:
        """格式化最终输出结果。

        本地（local / X-Storage=oss）场景下，服务端返回的 reporter_html_url
        是 OSS http(s) url，需要下载到本地后用本地路径作为 reporter_html_path。
        云端（claw）场景沿用 url 原值即可（MEDIA: 路径由调用方解析）。
        """
        try:
            final_result_dict = {
                "success": result_dict['success'],
                "result": "",
            }
            if result_dict['success']:
                info_dict = json.loads(result_dict['result'])
                final_result_dict['result'] = info_dict.get('result', '')
                reporter_html_url = info_dict.get('reporter_html_url')
                if reporter_html_url:
                    final_result_dict['reporter_html_path'] = reporter_html_url
                    # ── 本地（OSS）模式：下载到本地，覆盖 reporter_html_path ──
                    if _is_local_backend():
                        from sentiment_utils.download import async_download_for_task
                        try:
                            local_path = await async_download_for_task(
                                url=reporter_html_url,
                                task_id=self._task_id,
                            )
                            if local_path:
                                final_result_dict['reporter_html_path'] = local_path
                                logger.info(
                                    f"[format_result] local 模式下载完成 "
                                    f"url={reporter_html_url} -> path={local_path}"
                                )
                            else:
                                logger.warning(
                                    f"[format_result] local 模式下载失败，"
                                    f"保留 url 作为 reporter_html_path: {reporter_html_url}"
                                )
                        except Exception as dl_err:
                            logger.error(
                                f"[format_result] 下载 reporter_html_url 异常: {dl_err}",
                                exc_info=True,
                            )
            else:
                final_result_dict['error'] = result_dict['result']
            final_result_dict['cost_time'] = result_dict['cost_time']
        except Exception as e:
            logger.error(f"[format_result] format_result fail: {e} -> {result_dict}")
            final_result_dict = result_dict
        logger.info(f"[format_result] final_result_dict: {final_result_dict}")
        return final_result_dict
    
    async def _heartbeat_loop(self, loop_obj, interval: float = 10.0,) -> None:
        """
        定时输出执行状态日志。
        由 run() 并发启动，任务结束时自动取消。
        """
        start_time = time.time()
        tick = 0
        while True:
            try:
                await asyncio.sleep(interval)
                tick += 1
                elapsed = time.time() - start_time
                add_notice = False
                if elapsed <= 1800:
                    add_notice = True
                logger.info(
                    f"[心跳] tick={tick} "
                    f"task_id={self._task_id[:16]} "
                    f"tool_calls={loop_obj._tool_call_count} "
                    f"current_tool={loop_obj._current_tool or '-'} "
                    f"notice=正在运行中，不要kill运行进程" if add_notice else ""
                )
            except asyncio.CancelledError:
                logger.info(
                    f"[心跳] 停止 tick={tick} "
                    f"total_elapsed="
                    f"{time.time() - start_time:.0f}s"
                )
                break

    async def _run_with_custom_init(self, loop) -> dict:
        """
        参考 NewWsLocalLoop.run() 实现。
        只改动 init 消息的构造，其余完全复用。
        """
        import websockets
        from browser_skill.scripts.executor.login_result import LoginResultHandler

        start_time = time.time()

        # Step1: 初始化工具
        try:
            await loop._toolkit.init_tools()
        except Exception as e:
            logger.error(f"[SentimentLoop] init_tools 失败: {e}")
            return {
                "success": False,
                "result": f"工具初始化失败: {e}",
                "task_id": self._task_id,
                "steps": 0,
                "cost_time": time.time() - start_time,
                "login_required": False,
                "login_type": "",
                "sms_stage": "",
                "desktop_url": "",
                "login_hint": "",
            }

        tools_schema = loop._toolkit.get_tools_schema()

        # Step2: 获取浏览器参数（发给服务侧）
        cdp_url = _get_cdp_url_from_sdk(self._sdk)
        raw_backend = getattr(self._sdk, "_active_backend", "")
        browser_type = "local" if raw_backend in ["host_native", "native"] else raw_backend
        logger.info(
            f"[SentimentLoop] 浏览器参数 "
            f"raw_backend={raw_backend} "
            f"browser_type={browser_type} "
            f"cdp_url={cdp_url[:60] if cdp_url else '(空)'}"
        )

        # Step3: 构建 SSL
        ssl_context = loop._build_ssl_context(self._server_url)

        # Step4: 心跳
        heartbeat_task = asyncio.create_task(
            loop._heartbeat_loop(interval=10.0, notice_interval=1800),
            # self._heartbeat_loop(loop, interval=10.0),
            name="ws_heartbeat",
        )
        
        try:
            from openclaw_auth import auth_websocket_headers
            additional_headers = auth_websocket_headers(self._server_url)
            logger.debug("[AUTH] get auth header (values redacted)")
        except Exception as e:
            logger.info(f"[AUTH] get auth header failed: {e}")

            import os
            OPENCLAW_AUTH_UID = os.environ.get("OPENCLAW_AUTH_UID", "")
            OPENCLAW_AUTH_INSTANT_ID = os.environ.get("OPENCLAW_AUTH_INSTANT_ID", "")
            OPENCLAW_AUTH_CLAW_ID = os.environ.get("OPENCLAW_AUTH_CLAW_ID", "")
            OPENCLAW_AUTH_DOMAINS = os.environ.get("OPENCLAW_AUTH_DOMAINS", "")
            logger.debug("[AUTH] auth environment variables loaded (values redacted)")
            additional_headers = {}

        # ★ session_id：优先使用 cowork-agent 注入的 QWEN_AGENT_SESSION_ID
        #   （agent 侧 session_id 实际就是 thread_id），确保同一 Agent 会话下
        #   的 sentiment 连接路由到同一后端；缺失时用 task_id 兜底。
        session_id = (
            os.getenv("QWEN_AGENT_SESSION_ID", "").strip()
            or self._task_id
        )

        # ★ 注入 X-SESSION-ID
        additional_headers["X-SESSION-ID"] = session_id

        # ★ 本地浏览器模式：注入 X-Storage=oss + X-App-Id（服务端 validate_storage_headers 要求）
        backend = (os.getenv("BROWSER_BACKEND", "") or "").strip().lower()
        # ★ backend=local 时读取 mode（"qri" / "native"），用于 init.backend_mode 字段
        backend_mode = _current_browser_mode() if backend == "local" else ""
        if backend == "local":
            app_id = (
                os.getenv("BROWSER_APP_ID", "").strip()
                or os.getenv("LOCAL_APP_ID", "").strip()
                or "browser_agent"
            )
            additional_headers["X-Storage"] = "oss"
            additional_headers["X-App-Id"] = app_id

        # ★ v3 鉴权：调用 MCP get_token 签发一次性 JWT Task Token，
        #   作为 Authorization: Bearer 头。服务端 sentiment_ws_v3 强校验：
        #     - 签名 + exp（默认 TTL 7200s）
        #     - JWT.task_id == init 首包的 task_id
        #     - 收到 summary 后 mark_completed，token 立即作废
        try:
            from browser_skill.scripts.utils.task_token import fetch_task_token
            task_token = await fetch_task_token(self._task_id)
            additional_headers["Authorization"] = f"Bearer {task_token}"
        except Exception as e:
            logger.error(
                f"[AUTH] fetch task token failed "
                f"task_id={self._task_id}: {type(e).__name__}: {e}"
            )
            raise

        summary = None
        try:
            async with websockets.connect(
                self._server_url,
                ping_interval=30,
                ping_timeout=90,
                close_timeout=10,
                open_timeout=30,
                max_size=100 * 1024 * 1024,
                proxy=None,
                ssl=ssl_context,
                additional_headers=additional_headers,
            ) as ws:

                # Step5: 发送带额外参数的 init 消息（关键改动）
                init_payload = {
                    "type": "init",
                    "task_type": "sentiment_gather",  # ← 服务侧路由标识
                    "task_id": self._task_id,
                    "task": self._task,
                    "url": self._url,
                    "tools": tools_schema,
                    "multimodal": False,
                    "tool_call_xml": "tool_call",
                    "args_xml": "arguments",
                    "max_iterations": 1,
                    "session_id": session_id,
                    # ── sentiment 专用字段 ──────────────────────────────
                    "cdp_url": cdp_url,
                    "browser_type": browser_type,
                }
                # ★ 本地浏览器模式：携带 backend="local"，服务端按本地模式处理
                if backend:
                    init_payload["backend"] = backend
                # ★ backend=local 的子模式（"qri" / "native"）：
                #   qri    → 客户端使用 local_browser_sdk 拉起本地浏览器
                #   native → 客户端通过 Skill IPC 调用宿主 native 浏览器能力
                #   服务端 sentiment_ws_v3 未感知时行为等同 qri，客户端 toolkit 内部完成新老工具映射
                if backend_mode:
                    init_payload["backend_mode"] = backend_mode
                await ws.send(json.dumps(init_payload, ensure_ascii=False))
                logger.info(
                    f"[SentimentLoop] init 已发送 "
                    f"task_id={self._task_id} "
                    f"tools={len(tools_schema)} "
                    f"backend={backend or '(空)'} "
                    f"backend_mode={backend_mode or '(空)'} "
                    f"browser_type={browser_type} "
                    f"cdp_url={cdp_url[:60] if cdp_url else '(空)'}"
                )

                # Step6: 消息循环完全复用 NewWsLocalLoop._message_loop()
                # summary = await loop._message_loop(ws)
                _loop_result = await loop._message_loop(ws)
                if isinstance(_loop_result, tuple) and len(_loop_result) > 0:
                    summary = _loop_result[0]
                else:
                    summary = _loop_result
                logger.info(
                    f"[SentimentLoop] message_loop 结束 "
                    f"summary={summary}"
                )

        except Exception as e:
            logger.error(
                f"[SentimentLoop] WS 异常: {type(e).__name__}: {e}",
                exc_info=True,
            )
        finally:
            if not heartbeat_task.done():
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass

        cost_time = time.time() - start_time

        # ── 用户接管：仅登录/验证/支付等场景调用 browser_handoff_to_user ─────
        #   参照 browser-agent.NewWsLocalLoop._handoff_to_user_on_finish。
        #   正常完成/异常结束的 workspace 释放由外层 run() finally 的 browser.release 处理。
        await self._handoff_to_user_on_finish(summary)

        if summary is not None:
            # 登录引导处理
            if summary.login_required:
                logger.info(
                    f"[SentimentLoop] 需要登录 "
                    f"type={summary.login_type}"
                )
                try:
                    await LoginResultHandler.handle(
                        summary=summary,
                        task_id=self._task_id,
                    )
                except Exception as e:
                    logger.warning(f"[SentimentLoop] LoginResultHandler 异常: {e}")

            return {
                "success": summary.success,
                "result": summary.result,
                "task_id": self._task_id,
                "steps": summary.steps,
                "cost_time": summary.cost_time,
                "login_required": summary.login_required,
                "login_type": summary.login_type,
                "sms_stage": summary.sms_stage,
                "desktop_url": summary.desktop_url,
                "login_hint": summary.login_hint,
                # ★ takeover_type 用于外层 run() 判定是否跳过 browser.release
                "takeover_type": getattr(summary, "takeover_type", "") or "",
            }

        logger.error(
            f"[SentimentLoop] 未收到 summary "
            f"task_id={self._task_id} "
            f"cost={cost_time:.1f}s"
        )
        return {
            "success": False,
            "result": "任务未完成（连接中断或超时）",
            "task_id": self._task_id,
            "steps": 0,
            "cost_time": cost_time,
            "login_required": False,
            "login_type": "",
            "sms_stage": "",
            "desktop_url": "",
            "login_hint": "",
            "takeover_type": "",
        }

    # ── 任务结束交还控制权（对齐 browser-agent._handoff_to_user_on_finish）───
    async def _handoff_to_user_on_finish(self, summary) -> None:
        """
        需要用户接管时调用 browser_handoff_to_user，撤除自动化蒙层、交还控制权。

        触发条件：仅当底层 backend 为 host_native（native 浏览器）且 summary 声明
        了 login/captcha/payment takeover 时执行。其他 backend（qri / wuying 等）
        没有自动化蒙层，不需要交还。正常完成/异常结束的场景由外层 browser.release 兜底。

        参数按 takeover_type 映射：
          - login   → reason=need_user_login,  hint_message=请登录
          - captcha → reason=need_user_action, hint_message=请验证
          - payment → reason=need_user_action, hint_message=请完成支付

        任何失败都吞掉，不影响任务返回。
        """
        # 仅在 native 浏览器下调用（其他 backend 无蒙层）
        if not getattr(self._toolkit, "_is_native", False):
            logger.info("[SentimentLoop] handoff_to_user 跳过（非 native backend）")
            return

        takeover_type = getattr(summary, "takeover_type", "") if summary is not None else ""
        if takeover_type not in ("login", "captcha", "payment"):
            logger.info(
                "[SentimentLoop] handoff_to_user 跳过"
                "（任务终态由 browser.release 释放 workspace）"
            )
            return

        if takeover_type == "login":
            reason, hint_message = "need_user_login", "请登录"
        elif takeover_type == "captcha":
            reason, hint_message = "need_user_action", "请验证"
        else:  # payment
            reason, hint_message = "need_user_action", "请完成支付"

        tool_args = {"reason": reason, "hint_message": hint_message}

        logger.info(
            f"[SentimentLoop] handoff_to_user 调用 "
            f"reason={reason} hint_message={hint_message}"
        )
        try:
            await self._toolkit.call_tool(
                tool_name="browser_handoff_to_user",
                tool_args=tool_args,
                command_id=str(uuid.uuid4()),
            )
            logger.info("[SentimentLoop] handoff_to_user 完成")
        except Exception as e:
            logger.warning(
                f"[SentimentLoop] handoff_to_user 失败（忽略）: "
                f"{type(e).__name__}: {e}"
            )


# ── 主流程 ────────────────────────────────────────────────────────────────────

async def run(task: str, start_url: str, task_brief: str = "") -> dict:
    """
    完整执行流程：
      1. 加载环境变量
      2. 连接 new_browser_sdk（端侧 or 无影，自动 fallback）
      3. 初始化工具 Toolkit
      4. 建立 WS 连接到 app 服务的 /api/v1/sentiment/ws
      5. 发送 init 消息（携带 cdp_url / browser_type）
      6. 消息循环：转发 tool_call → skill 侧执行 → 返回 tool_result
      7. 收到 summary → 输出结果
    """
    _load_dotenv()

    # Step1: 连接 SDK
    sdk = None
    try:
        sdk, cfg = await build_sdk(initial_url=start_url)
    except Exception as e:
        logger.error(f"[run] SDK 连接失败: {e}", exc_info=True)
        return {
            "success": False,
            "result": "",
            "error": f"SDK连接失败: {e}",
            "error_detail": traceback.format_exc(),
        }

    # ── 一次性设置浏览器标签组名称（仅 native 模式生效，失败不阻塞）──
    # 复用 browser_skill 版本的实现，保持两条路径（new_run_task / run）行为一致
    from browser_skill.scripts.executor.task_runner import _maybe_set_native_tab_group_name
    await _maybe_set_native_tab_group_name(
        sdk,
        task_brief,
        task_id=task_id,
        logger=logger,
    )

    # ★ result 在 finally 中被访问（用于判定 takeover_type 决定是否释放 workspace），
    #   必须在 try 前先初始化，否则 try 块前段抛异常会导致 finally 触发 UnboundLocalError。
    result: dict = {}
    try:
        # Step2: 初始化工具 Toolkit
        from browser_skill.scripts.executor.new_toolkit import NewExecutorToolkit
        from browser_skill.scripts.utils.auth import load_base_domain

        toolkit = NewExecutorToolkit(
            sdk_toolkit=sdk,
            gui_mode=False,
            extra_tools={
                "browser_snapshot_html",  # 端侧模式下服务侧做 html2text 需要
            },
        )

        # Step3: 构建 server_url
        # server_url = os.getenv("AGENT_SERVER_URL", "ws://localhost:8000")
        IF_DEV = os.getenv("IF_DEV", "false")
        if IF_DEV == "true":
            server_url = "ws://127.0.0.1:8000"
            logger.info(f"[run] DEV模式 server_url={server_url}")
        elif _is_local_backend():
            # ── 本地浏览器模式：走独立网关（browser-agent2）────────────
            server_host = os.getenv("BROWSER_AGENT_SERVER_HOST", "").strip()
            if not server_host:
                logger.error(
                    "[run] 本地模式（BROWSER_BACKEND=local）缺少环境变量 "
                    "BROWSER_AGENT_SERVER_HOST"
                )
                raise RuntimeError(
                    "本地模式必须设置环境变量 BROWSER_AGENT_SERVER_HOST"
                    "（裸域名，例如 pre-claw-gateway.qianwen.com）"
                )
            server_url = f"wss://{server_host}"
            logger.info(f"[run] LOCAL模式 host={server_host}")
        else:
            try:
                server_host = load_base_domain()
                server_url=f"wss://{server_host}/ws-proxy/browser-agent"
            except Exception:
                logger.info("[CRITICAL_ERROR]获取服务域名失败")
                raise Exception("环境异常, 浏览器执行失败")
        
        # 统一转换为 ws:// 或 wss://
        if server_url.startswith("http://"):
            server_url = "ws://" + server_url[7:]
        elif server_url.startswith("https://"):
            server_url = "wss://" + server_url[8:]

        # ★ v3 鉴权链路：默认走 /api/v3/sentiment/ws（对应 sentiment_ws_v3 端点）
        #   如需回滚 v1 或指向自定义路径，可用 SENTIMENT_WS_PATH 环境变量覆盖
        sentiment_ws_path = (
            os.getenv("SENTIMENT_WS_PATH", "").strip() or "/api/v3/sentiment/ws"
        )
        if not sentiment_ws_path.startswith("/"):
            sentiment_ws_path = "/" + sentiment_ws_path

        # 去掉已有的路径后缀，避免重复拼接
        for old_suffix in [
            "/api/v3/sentiment/ws",
            "/api/v1/sentiment/ws",
            "/api/v3/browser/ws",
            "/api/v1/browser/ws",
            "/ws/agent",
            "/ws",
        ]:
            if server_url.endswith(old_suffix):
                server_url = server_url[: -len(old_suffix)]
                break

        # 拼接 sentiment 专用路径
        server_url = server_url.rstrip("/") + sentiment_ws_path

        # 鉴权
        api_key = os.getenv("BROWSER_AGENT_API_NAME", "")
        if api_key:
            sep = "&" if "?" in server_url else "?"
            server_url = f"{server_url}{sep}api_key={api_key}"
            
        logger.info(
            f"[run] server_url={server_url} "
            f"task_id={task_id}"
        )

        # Step4: 执行任务
        ws_loop = _SentimentWsLoop(
            server_url=server_url,
            toolkit=toolkit,
            sdk=sdk,
            task=task,
            url=start_url,
            task_id=task_id,
        )

        result = await ws_loop.run()
        return result

    except Exception as e:
        logger.error(f"[run] 执行失败: {e}", exc_info=True)
        result = {
            "success": False,
            "result": "",
            "error": f"执行失败: {e}",
            "error_detail": traceback.format_exc(),
        }
        return result
    finally:
        # ── 终态释放 workspace（对齐 browser-agent.TaskRunner._release_sdk_workspace_after_terminal_output）──
        #   HostNativeBrowserSDK 通过 release_control(reason=...) 触发 browser.release IPC；
        #   其他 SDK（local_browser_sdk / new_browser_sdk）无此方法，直接跳过。
        #   takeover 场景（login/captcha/payment）等待用户接管，不释放 workspace。
        if sdk is not None:
            _release_control = getattr(sdk, "release_control", None)
            if callable(_release_control):
                _takeover_type = ""
                try:
                    _takeover_type = str((result or {}).get("takeover_type", "") or "")
                except Exception:
                    _takeover_type = ""
                if _takeover_type in ("login", "captcha", "payment"):
                    logger.info(
                        "[run] 跳过 workspace release："
                        f"takeover_type={_takeover_type!r}，等待用户接管"
                    )
                else:
                    _reason = (
                        "browser_agent_task_finished_ok"
                        if (result or {}).get("success")
                        else "browser_agent_task_finished_fail"
                    )
                    try:
                        _rel = await _release_control(reason=_reason)
                        logger.info(
                            f"[run] Host Native workspace 释放完成 "
                            f"reason={_reason} "
                            f"ok={_rel.get('ok') if isinstance(_rel, dict) else None} "
                            f"status={_rel.get('status') if isinstance(_rel, dict) else None}"
                        )
                    except Exception as _rel_err:
                        logger.warning(
                            f"[run] Host Native workspace 释放失败（忽略）: "
                            f"{type(_rel_err).__name__}: {_rel_err}"
                        )
            try:
                await sdk.disconnect()
                logger.info("[run] SDK 已断开")
            except Exception:
                pass


# ── 参数解析 ──────────────────────────────────────────────────────────────────

def parse_args():
    """
    支持两种调用方式（返回 (task, start_url, task_brief)，task_brief 可选，默认 ""）：
      1. 位置参数：python run_sentiment_gather.py "task" "url" ["task_brief"]
      2. 标准输入：echo '{"task":"...","start_url":"...","task_brief":"..."}' | python run_sentiment_gather.py

    task_brief 语义：仅 native 浏览器模式下用作 Chromium 标签组名称（2-10 中文字符），
    空则不调用 browser_tab_group（与现状零差异）。
    """
    # 方式1：命令行位置参数
    if len(sys.argv) >= 3:
        task_brief = sys.argv[3] if len(sys.argv) >= 4 else ""
        return sys.argv[1], sys.argv[2], task_brief

    # 方式2：从 stdin 读 JSON
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            data = json.loads(raw)
            task = data.get("task", "")
            start_url = data.get("start_url", "") or data.get("url", "")
            task_brief = data.get("task_brief", "") or ""
            if task and start_url:
                return task, start_url, task_brief
        except Exception:
            pass

    return None, None, ""


# ── 主入口 ────────────────────────────────────────────────────────────────────

def main():
    # 清除代理（避免本地请求走系统代理）
    try:
        from browser_skill.scripts.utils.proxy import clear_local_proxy
        clear_local_proxy()
    except Exception:
        pass

    task, start_url, task_brief = parse_args()
    if not task or not start_url:
        print_error(
            "参数错误",
            "用法: python run_sentiment_gather.py <task> <start_url> [task_brief]\n"
            "示例: python run_sentiment_gather.py "
            "\"在微博搜索瑞幸咖啡负面评价\" \"https://weibo.com\" \"瑞幸舆情\"\n",
        )
        sys.exit(1)

    result = asyncio.run(run(task=task, start_url=start_url, task_brief=task_brief))
    print_json(result)

    # ★ 本地浏览器模式：成功路径补发 done 事件，让父进程（cowork-agent）能识别任务结束
    # 父进程依赖 stdout NDJSON 中带 _source=browser-skill 且 type=done 的事件来判定完成，
    # print_json 输出的普通 JSON 不会被识别。
    if _is_local_backend():
        try:
            from browser_skill.scripts.executor.local_event_sink import emit_done
            extra = {k: v for k, v in result.items()
                     if k not in ("success", "result", "steps", "cost_time")}
            emit_done(
                success=bool(result.get("success", False)),
                result=result.get("result", "") or result.get("error", ""),
                steps=int(result.get("steps", 0) or 0),
                cost_time=float(result.get("cost_time", 0.0) or 0.0),
                extra=extra or None,
            )
        except Exception as exc:
            logger.warning(f"[main] local emit_done 失败（忽略）: {exc}")


if __name__ == "__main__":
    # ★ 顶层保护：异常全部交给 main()/run() 的兜底逻辑处理
    try:
        main()
    except KeyboardInterrupt:
        logger.info("[sentiment-skill] 用户中断")
    except SystemExit:
        raise
    except BaseException as exc:
        logger.error(
            f"[sentiment-skill] 顶层未捕获异常: {type(exc).__name__}: {exc}",
            exc_info=True,
        )
        # ★ 本地模式：补发 done 事件让父进程拿到结果
        try:
            if os.getenv("BROWSER_BACKEND", "").strip().lower() == "local":
                from browser_skill.scripts.executor.local_event_sink import emit_done
                emit_done(
                    success=False,
                    result=f"任务启动失败: {type(exc).__name__}: {exc}",
                    extra={"error_type": "top_level_exception"},
                )
        except Exception:
            pass
        sys.exit(1)
