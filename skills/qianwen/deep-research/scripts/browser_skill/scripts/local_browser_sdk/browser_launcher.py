"""
BrowserLauncher - Python 版浏览器启动器

设计目标：与 cowork-agent BrowserLauncher.ts 对齐：
- CDP 端口固定 9200（cdp_endpoint 中的 port）
- 启动前先 probe /json/version，活的就 attach（不 spawn 第二个进程）
- 死的就 spawn：自动发现 Quark/Chrome/Edge 可执行文件
- 启动参数对齐：--remote-debugging-port / --disable-native-agent / --no-first-run /
  --no-default-browser-check / --disable-features=IsolateOrigins,site-per-process /
  --window-size / --user-data-dir（仅 Chrome/Edge）/ about:blank
- 优雅关闭：先 CDP Browser.close（让 Chromium 写 exit_type=Normal），再 SIGTERM
- 只关闭自己 spawn 的浏览器，attach 的不动
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
from urllib.request import urlopen, Request
from urllib.error import URLError

from .app_profiles import (
    auto_discover_browser,
    find_browser_executable,
    get_profile,
    DEFAULT_BROWSER_PRIORITY,
)
from .config import LocalBrowserSDKConfig

logger = logging.getLogger(__name__)


class BrowserLaunchError(RuntimeError):
    """浏览器启动失败（包括找不到可执行文件、CDP 未就绪）"""


class BrowserLauncher:
    """
    本地浏览器启动 / attach / 关闭。

    生命周期：
      1. ensure_ready() —— 探测 CDP 端口
         - 活：记 _attached=True，直接返回（不 spawn）
         - 死：spawn 浏览器，轮询 /json/version 就绪
      2. close() —— 关闭浏览器（仅当 _attached=False 时）
         - 先 CDP Browser.close，让 Chromium 优雅退出
         - 失败则 SIGTERM
    """

    def __init__(self, config: LocalBrowserSDKConfig):
        self._config = config
        self._process: Optional[subprocess.Popen] = None
        self._attached: bool = False
        self._browser_type: str = config.browser_type
        self._executable_path: str = ""
        self._endpoint: str = config.cdp_endpoint

        # 解析 endpoint 拿到 host/port
        parsed = urlparse(config.cdp_endpoint)
        self._host = parsed.hostname or "127.0.0.1"
        self._port = parsed.port or 9200

    # ── 对外属性 ─────────────────────────────────────────────────────

    @property
    def endpoint(self) -> str:
        """CDP HTTP 根，如 http://127.0.0.1:9200"""
        return self._endpoint

    @property
    def browser_type(self) -> str:
        return self._browser_type

    @property
    def is_attached(self) -> bool:
        """True 表示 attach 到已有进程，False 表示自己 spawn 的"""
        return self._attached

    @property
    def pid(self) -> Optional[int]:
        return self._process.pid if self._process else None

    # ── 主流程 ──────────────────────────────────────────────────────

    async def ensure_ready(self) -> str:
        """
        确保 CDP 端口可用，返回 endpoint。

        策略（对齐 cowork-agent BrowserLauncher.launch）：
          1. probe 现有 CDP 端口 → 活的直接 attach
          2. 死的就找浏览器可执行文件 → spawn → 等 CDP 就绪
        """
        existing = await self._probe_cdp(self._endpoint, self._config.cdp_probe_timeout)
        if existing:
            self._attached = True
            # ★ 探测对面到底是哪个浏览器（Quark / Qwen / Edge / Chrome），
            # 记下 executable 路径 —— 万一后续触发 force_kill_and_respawn，
            # 可以起同款浏览器，避免用户开的是 Quark 却被换成 Chrome。
            await self._identify_attached_browser()
            logger.info(
                "[BrowserLauncher] attach 已有 CDP 端点 endpoint=%s type=%s exec=%s",
                existing, self._browser_type, self._executable_path or "(unknown)",
            )
            return existing

        # 需要自己启动浏览器
        if self._config.browser_executable:
            executable = self._config.browser_executable
            if not Path(executable).exists():
                raise BrowserLaunchError(
                    f"配置的浏览器可执行文件不存在: {executable}"
                )
        elif self._config.browser_type:
            executable = find_browser_executable(self._config.browser_type)
            if not executable:
                # 按优先级 fallback
                fallback_type, fallback_exec = auto_discover_browser()
                if not fallback_exec:
                    raise BrowserLaunchError(
                        f"未找到浏览器 (尝试 {self._config.browser_type} 及 "
                        f"{DEFAULT_BROWSER_PRIORITY})，请安装 Quark/Chrome/Edge 任一，"
                        f"或设置环境变量 LOCAL_SDK_BROWSER_EXECUTABLE 指定路径"
                    )
                self._browser_type = fallback_type
                executable = fallback_exec
        else:
            browser_type, executable = auto_discover_browser()
            if not executable:
                raise BrowserLaunchError(
                    f"未找到浏览器，请安装 {DEFAULT_BROWSER_PRIORITY} 任一，"
                    f"或设置环境变量 LOCAL_SDK_BROWSER_EXECUTABLE"
                )
            self._browser_type = browser_type

        self._executable_path = executable
        await self._spawn(executable, self._browser_type)
        return self._endpoint

    async def close(self) -> None:
        """
        关闭浏览器（仅当自己 spawn 时）。
        """
        if self._attached:
            logger.info("[BrowserLauncher] attach 模式，跳过关闭")
            return
        if not self._config.close_browser_on_exit:
            logger.info("[BrowserLauncher] close_browser_on_exit=False，跳过关闭")
            return
        if not self._process:
            return

        # ★ 对齐 cowork-agent attemptGracefulClose
        await self._graceful_close()

        if self._process and self._process.poll() is None:
            try:
                self._process.terminate()
                await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self._process.wait(timeout=5)
                )
            except (subprocess.TimeoutExpired, Exception) as exc:
                logger.warning(
                    "[BrowserLauncher] terminate 失败，SIGKILL: %s", exc
                )
                try:
                    self._process.kill()
                except Exception:
                    pass
        self._process = None
        logger.info("[BrowserLauncher] 浏览器已关闭")

    async def force_kill_and_respawn(self) -> str:
        """
        强杀 CDP 端口上的僵尸浏览器进程 + 重新 spawn 一个干净实例。

        使用场景：attach 到复用 Chrome 后发现 BrowserContext 已不可用
        （Playwright MCP 返回 "Browser context management is not supported."）。
        此时无论当前是 attach 还是 spawn 模式，都必须端掉旧进程从零重来。

        - macOS/Linux: lsof -ti tcp:PORT | xargs kill -9
        - Windows: netstat -ano | findstr :PORT + taskkill /F /PID

        Returns:
            新的 endpoint（与旧 endpoint 相同 URL，但背后是新进程）
        Raises:
            BrowserLaunchError: 找不到可执行文件或 CDP 未就绪
        """
        logger.warning(
            "[BrowserLauncher] force_kill_and_respawn: 强杀端口 %s 上的进程并重启",
            self._port,
        )

        # 1) 先尽力优雅关闭我们自己 spawn 的进程（如果有）
        if self._process and self._process.poll() is None:
            try:
                await self._graceful_close()
            except Exception as exc:
                logger.debug(
                    "[BrowserLauncher] respawn 前 graceful_close 忽略: %s", exc
                )
            if self._process and self._process.poll() is None:
                try:
                    self._process.terminate()
                except Exception:
                    pass
        self._process = None

        # 2) 用系统命令端掉占用 CDP 端口的所有进程（含 attach 场景的外部 Chrome）
        await self._kill_processes_on_port(self._port)

        # 3) 等端口彻底释放
        await self._wait_port_free(self._port, timeout=10.0)

        # 4) 定位可执行文件，走 spawn 流程
        if self._config.browser_executable:
            executable = self._config.browser_executable
            if not Path(executable).exists():
                raise BrowserLaunchError(
                    f"配置的浏览器可执行文件不存在: {executable}"
                )
        elif self._executable_path and Path(self._executable_path).exists():
            executable = self._executable_path
        else:
            browser_type = self._browser_type or ""
            executable = (
                find_browser_executable(browser_type) if browser_type else ""
            )
            if not executable:
                fb_type, fb_exec = auto_discover_browser()
                if not fb_exec:
                    raise BrowserLaunchError(
                        "respawn 时未找到浏览器可执行文件"
                    )
                self._browser_type = fb_type
                executable = fb_exec

        self._executable_path = executable
        self._attached = False  # 重建后一律视作 spawn
        await self._spawn(executable, self._browser_type)
        logger.info(
            "[BrowserLauncher] respawn 完成 endpoint=%s pid=%s",
            self._endpoint, self.pid,
        )
        return self._endpoint

    async def _kill_processes_on_port(self, port: int) -> None:
        """
        端掉监听指定端口的所有进程。
        平台差异：
          - Windows: netstat -ano + taskkill /F /PID
          - macOS/Linux: lsof -ti tcp:PORT | xargs kill -9
        任何异常都吞掉：宁可 respawn 时 CDP 起不来抛错，也不能因为杀进程
        失败让整个流程崩溃。
        """
        loop = asyncio.get_event_loop()

        def _sync_kill() -> None:
            try:
                if sys.platform == "win32":
                    # netstat 输出格式: "  TCP    0.0.0.0:9200   ...  LISTENING  1234"
                    out = subprocess.run(
                        ["netstat", "-ano", "-p", "TCP"],
                        capture_output=True, text=True, timeout=5,
                    )
                    pids: set[int] = set()
                    for line in (out.stdout or "").splitlines():
                        if f":{port}" not in line:
                            continue
                        if "LISTENING" not in line.upper():
                            continue
                        parts = line.split()
                        try:
                            pids.add(int(parts[-1]))
                        except (ValueError, IndexError):
                            continue
                    for pid in pids:
                        try:
                            subprocess.run(
                                ["taskkill", "/F", "/PID", str(pid)],
                                capture_output=True, timeout=5,
                            )
                            logger.info(
                                "[BrowserLauncher] taskkill /F /PID %s", pid,
                            )
                        except Exception as exc:
                            logger.warning(
                                "[BrowserLauncher] taskkill pid=%s 失败: %s",
                                pid, exc,
                            )
                else:
                    # lsof -ti 只输出 PID，方便直接 kill
                    try:
                        out = subprocess.run(
                            ["lsof", "-ti", f"tcp:{port}"],
                            capture_output=True, text=True, timeout=5,
                        )
                    except FileNotFoundError:
                        logger.warning(
                            "[BrowserLauncher] 系统缺少 lsof，无法定位端口 %s 上的进程",
                            port,
                        )
                        return
                    pid_lines = [
                        ln.strip() for ln in (out.stdout or "").splitlines()
                        if ln.strip().isdigit()
                    ]
                    for pid_str in pid_lines:
                        pid = int(pid_str)
                        try:
                            os.kill(pid, signal.SIGKILL)
                            logger.info(
                                "[BrowserLauncher] SIGKILL pid=%s (端口 %s)",
                                pid, port,
                            )
                        except ProcessLookupError:
                            pass
                        except Exception as exc:
                            logger.warning(
                                "[BrowserLauncher] kill pid=%s 失败: %s",
                                pid, exc,
                            )
            except Exception as exc:
                logger.warning(
                    "[BrowserLauncher] _kill_processes_on_port 异常（忽略）: %s",
                    exc,
                )

        await loop.run_in_executor(None, _sync_kill)

    async def _wait_port_free(self, port: int, timeout: float) -> None:
        """
        轮询端口，直到 /json/version 探测失败（表示端口已彻底释放）。
        超时不抛错，交给后续 _wait_for_cdp 兜底。
        """
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout
        while loop.time() < deadline:
            probed = await self._probe_cdp(self._endpoint, timeout=0.5)
            if not probed:
                logger.debug(
                    "[BrowserLauncher] 端口 %s 已释放", port,
                )
                return
            await asyncio.sleep(0.3)
        logger.warning(
            "[BrowserLauncher] 等待端口 %s 释放超时 %.1fs（继续尝试 spawn）",
            port, timeout,
        )

    # ── 内部：spawn ─────────────────────────────────────────────────

    async def _spawn(self, executable: str, browser_type: str) -> None:
        """启动浏览器，等待 CDP 就绪。"""
        profile = get_profile(browser_type)

        # ★ 对齐 cowork-agent BrowserLauncher.launch 的参数
        # 参数顺序对齐 TS：defaultExtraArgs + qriExtraArgs + --disable-native-agent
        args: list[str] = [
            executable,
            f"--remote-debugging-port={self._port}",
            *profile.default_extra_args,
            *profile.qri_extra_args,
            "--disable-native-agent",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-features=IsolateOrigins,site-per-process",
            f"--window-size={self._config.viewport_width},{self._config.viewport_height}",
        ]

        # 仅 Chrome/Edge 传 --user-data-dir，Quark/Qwen 自管理 profile
        if profile.supports_user_data_dir:
            user_data_dir = self._user_data_dir(browser_type)
            user_data_dir.mkdir(parents=True, exist_ok=True)
            args.append(f"--user-data-dir={user_data_dir}")

        # 起始页固定 about:blank（任务实际 URL 由 MCP browser_navigate 处理）
        args.append("about:blank")

        if self._config.headless:
            args.append("--headless=new")

        logger.info(
            "[BrowserLauncher] 启动浏览器 type=%s executable=%s args=%s",
            browser_type, executable, args[1:],
        )

        # 平台相关 spawn 选项
        popen_kwargs: dict = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = (
                subprocess.CREATE_NO_WINDOW
                | subprocess.CREATE_NEW_PROCESS_GROUP
            )
        else:
            # 新进程组，便于后续 killpg
            popen_kwargs["start_new_session"] = True

        try:
            self._process = subprocess.Popen(args, **popen_kwargs)
        except FileNotFoundError as exc:
            raise BrowserLaunchError(
                f"启动浏览器失败 executable={executable}: {exc}"
            ) from exc

        # 等待 CDP 就绪
        try:
            await self._wait_for_cdp(self._config.launch_timeout)
            logger.info(
                "[BrowserLauncher] CDP 就绪 endpoint=%s pid=%s",
                self._endpoint, self._process.pid,
            )
        except Exception:
            # 启动失败要清理子进程，避免泄漏
            if self._process and self._process.poll() is None:
                try:
                    self._process.terminate()
                except Exception:
                    pass
            self._process = None
            raise

    # ── 内部：CDP 探测 ──────────────────────────────────────────────

    async def _probe_cdp(self, endpoint: str, timeout: float) -> Optional[str]:
        """探测 CDP /json/version 是否可用，返回 endpoint 或 None"""
        loop = asyncio.get_event_loop()

        def _sync_probe() -> Optional[str]:
            try:
                req = Request(f"{endpoint}/json/version")
                with urlopen(req, timeout=timeout) as resp:
                    if resp.status != 200:
                        return None
                    body = json.loads(resp.read().decode("utf-8", errors="replace"))
                    if body.get("webSocketDebuggerUrl"):
                        return endpoint
                    return None
            except (URLError, OSError, ValueError):
                return None
            except Exception:
                return None

        return await loop.run_in_executor(None, _sync_probe)

    async def _wait_for_cdp(self, timeout: float) -> None:
        """轮询 /json/version 直到就绪，超时抛 BrowserLaunchError"""
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout
        last_exc: Optional[Exception] = None
        while loop.time() < deadline:
            # 浏览器进程退出 → 启动失败，立即抛错
            if self._process and self._process.poll() is not None:
                raise BrowserLaunchError(
                    f"浏览器退出 code={self._process.returncode} CDP 未就绪 "
                    f"endpoint={self._endpoint}"
                )
            try:
                result = await self._probe_cdp(self._endpoint, timeout=1.0)
                if result:
                    return
            except Exception as exc:
                last_exc = exc
            await asyncio.sleep(0.1)

        raise BrowserLaunchError(
            f"等待 CDP 就绪超时 {timeout}s endpoint={self._endpoint}"
            + (f" last_error={last_exc}" if last_exc else "")
        )

    # ── 内部：优雅关闭 ─────────────────────────────────────────────

    async def _graceful_close(self) -> None:
        """
        发送 CDP Browser.close 让 Chromium 写 exit_type=Normal 后退出。
        失败/超时静默返回，由 caller SIGTERM 兜底。
        """
        if not self._process or self._process.poll() is not None:
            return
        try:
            ws_url = await self._fetch_browser_ws_url()
            if not ws_url:
                return
            try:
                import websockets
            except ImportError:
                logger.debug("[BrowserLauncher] websockets 未安装，跳过优雅关闭")
                return

            try:
                async with websockets.connect(ws_url, open_timeout=1.0) as ws:
                    await ws.send(json.dumps({
                        "id": 1, "method": "Browser.close"
                    }))
                # 等浏览器自然退出（最多 3s）
                loop = asyncio.get_event_loop()
                deadline = loop.time() + 3.0
                while loop.time() < deadline:
                    if self._process.poll() is not None:
                        return
                    await asyncio.sleep(0.1)
            except Exception as exc:
                logger.debug(
                    "[BrowserLauncher] 优雅关闭失败（将走 SIGTERM）: %s", exc
                )
        except Exception as exc:
            logger.debug("[BrowserLauncher] _graceful_close 异常（忽略）: %s", exc)

    async def _fetch_browser_ws_url(self) -> Optional[str]:
        """从 /json/version 拿 webSocketDebuggerUrl（浏览器级 WS）"""
        loop = asyncio.get_event_loop()

        def _sync_fetch() -> Optional[str]:
            try:
                req = Request(f"{self._endpoint}/json/version")
                with urlopen(req, timeout=1.0) as resp:
                    if resp.status != 200:
                        return None
                    body = json.loads(resp.read().decode("utf-8", errors="replace"))
                    return body.get("webSocketDebuggerUrl")
            except Exception:
                return None

        return await loop.run_in_executor(None, _sync_fetch)

    async def _identify_attached_browser(self) -> None:
        """
        attach 场景下，尽力识别对面浏览器类型并记下 executable 路径。

        判断依据：/json/version 的 User-Agent 与 Browser 字段。
        Chromium 系浏览器的 UA 里通常同时含多个标识，识别顺序必须严格：
          1. "Quark"    → quark   （Quark UA 会带 Quark/xxx）
          2. "Qianwen"  → qwen
          3. "Edg/"     → edge    （★ Edge UA 同时含 Chrome 和 Edg/，必须先判 Edg/）
          4. "Chrome"   → chrome

        识别失败时 _browser_type / _executable_path 保持原值（一般来自 config），
        由后续 force_kill_and_respawn 的 auto_discover_browser 兜底。
        """
        version = await self._fetch_version_info()
        if not version:
            return
        ua = str(version.get("User-Agent", ""))
        browser_str = str(version.get("Browser", ""))
        haystack = f"{ua} {browser_str}"

        # 顺序敏感：Edge UA 里也有 Chrome，quark/qwen 内核也是 Chromium
        if "Quark" in haystack:
            detected = "quark"
        elif "Qianwen" in haystack:
            detected = "qwen"
        elif "Edg/" in haystack:
            detected = "edge"
        elif "Chrome" in haystack:
            detected = "chrome"
        else:
            logger.info(
                "[BrowserLauncher] 无法从 /json/version 识别浏览器类型 "
                "UA=%r Browser=%r", ua, browser_str,
            )
            return

        self._browser_type = detected
        try:
            executable = find_browser_executable(detected) or ""
        except Exception as exc:
            logger.debug(
                "[BrowserLauncher] find_browser_executable(%s) 异常: %s",
                detected, exc,
            )
            executable = ""
        if executable:
            self._executable_path = executable
        logger.info(
            "[BrowserLauncher] 识别 attach 目标: type=%s exec=%s (UA=%r)",
            detected, executable or "(未在本机找到路径)", ua,
        )

    async def _fetch_version_info(self) -> Optional[dict]:
        """读 /json/version 全部字段，用于识别浏览器类型。"""
        loop = asyncio.get_event_loop()

        def _sync_fetch() -> Optional[dict]:
            try:
                req = Request(f"{self._endpoint}/json/version")
                with urlopen(req, timeout=1.0) as resp:
                    if resp.status != 200:
                        return None
                    body = json.loads(resp.read().decode("utf-8", errors="replace"))
                    return body if isinstance(body, dict) else None
            except Exception:
                return None

        return await loop.run_in_executor(None, _sync_fetch)

    # ── 内部：profile 目录 ─────────────────────────────────────────

    def _user_data_dir(self, browser_type: str) -> Path:
        """
        每浏览器一个共享 profile 目录（让登录态持久化）。

        路径优先级：
          1. 环境变量 LOCAL_SDK_PROFILE_ROOT（显式指定）
          2. 库内 output/deep-research/browser-profiles/<type>/（默认持久目录）

        注意：不要再用 tempfile.gettempdir()——系统临时目录会被定期清理，
        重启后登录态可能丢失；profile 目录落在库内 output 下以保留持久化。
        """
        root_env = os.getenv("LOCAL_SDK_PROFILE_ROOT", "").strip()
        if root_env:
            base = Path(root_env)
        else:
            cur = Path(__file__).resolve()
            lib = next((p for p in cur.parents if (p / "skills").is_dir()),
                        Path(__file__).resolve().parents[4])
            base = lib / "output" / "deep-research" / "browser-profiles"
        return base / browser_type
