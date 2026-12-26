"""
ManagedStdioMcpProcess - 任务级隔离的 quark-use-mcp stdio 进程管理器

参考自 local_sdk_v2/mcp_process.py，主要差异：
- 改用 LocalBrowserSDKConfig（字段名对齐）
- _build_cmd 从 config.cdp_endpoint / config.caps / config.viewport_* 读
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import tarfile
import time
from pathlib import Path
from typing import Any, Optional

from .config import LocalBrowserSDKConfig
from .health import McpLogHealthMonitor

_STREAM_LIMIT = 32 * 1024 * 1024

# ── 离线 vendor QRI 布局 ─────────────────────────────────────────────
# 打包（内网机器一次性）：
#   1) npm pack @public/browser-remote-interface@<ver> --registry=<内网>
#   2) 用 tarball + package.json 在临时目录 npm install --omit=dev
#   3) tar -czf qri-node-modules.tar.gz quark-remote-interface/
#      其中 quark-remote-interface/node_modules/@public/browser-remote-interface/dist/mcp.cjs
#      是运行入口
#   4) 把 qri-node-modules.tar.gz 提交进 skill 的 vendor/ 目录
#
# 运行时（本文件 _resolve_vendor_entry）：
#   1) 若已解压好的 dist/mcp.cjs 存在 → 直接 node <入口>
#   2) 若只有 tar.gz → 先解压到 vendor/ 再返回入口
#   3) 找不到 → 返回 None，回落到 quark-use-mcp / npx 兜底
_VENDOR_DIR_NAME = "vendor"
_VENDOR_TARBALL_NAME = "qri-node-modules.tar.gz"
_VENDOR_ENTRY_RELPATH = Path(
    "quark-remote-interface/node_modules/@public/browser-remote-interface/dist/mcp.cjs"
)


class ManagedStdioMcpProcess:
    """任务级隔离的 quark-use-mcp stdio 进程管理器。"""

    def __init__(self, config: LocalBrowserSDKConfig, output_dir: Path):
        self.config = config
        self.output_dir = Path(output_dir)
        self.log_file = self.output_dir / "logs" / "mcp-server.log"
        self.health = McpLogHealthMonitor(
            self.log_file,
            window_seconds=config.degrade_window_seconds,
            cdp_timeout_threshold=config.degrade_cdp_timeout_threshold,
        )
        self.logger = logging.getLogger(__name__)

        self._process: Optional[asyncio.subprocess.Process] = None
        self._write_lock = asyncio.Lock()
        self._tool_lock = asyncio.Lock()
        self._restart_lock = asyncio.Lock()
        self._pending: dict[int, asyncio.Future] = {}
        self._next_id = 1
        self._reader_task: Optional[asyncio.Task] = None
        self._stderr_task: Optional[asyncio.Task] = None
        self._started = False
        self._stopping = False
        self._degraded_reason = ""

        self.restart_count = 0
        self.late_response_count = 0
        self.last_tool_timeout = 0.0

    @property
    def pid(self) -> int | None:
        return self._process.pid if self._process else None

    @property
    def is_alive(self) -> bool:
        return (
            self._started
            and self._process is not None
            and self._process.returncode is None
            and self._reader_task is not None
            and not self._reader_task.done()
        )

    @property
    def degraded_reason(self) -> str:
        return self._degraded_reason or self.health.last_reason

    async def start(self) -> None:
        if self._started:
            return
        self._stopping = False
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "logs").mkdir(parents=True, exist_ok=True)
        # 自适应挂 FileHandler：确保 [LocalBrowserSDK] 系列日志一定落盘
        _ensure_local_browser_sdk_file_handler(self.output_dir / "logs")
        self.health.reset(seek_to_end=True)

        cmd = self._build_cmd()
        env = os.environ.copy()
        env.update({
            "PLAYWRIGHT_MCP_OUTPUT_DIR": str(self.output_dir),
            "TMPDIR": str(self.output_dir),
            "TEMP": str(self.output_dir),
            "TMP": str(self.output_dir),
        })

        kwargs: dict[str, Any] = {
            "stdin": asyncio.subprocess.PIPE,
            "stdout": asyncio.subprocess.PIPE,
            "stderr": asyncio.subprocess.PIPE,
            "limit": _STREAM_LIMIT,
            "env": env,
            "cwd": str(self.output_dir),
        }
        if sys.platform == "win32":
            import subprocess
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True

        self.logger.info(
            "[LocalBrowserSDK] 启动 quark-use-mcp cmd=%s cwd=%s",
            cmd,
            self.output_dir,
        )
        self._process = await asyncio.create_subprocess_exec(*cmd, **kwargs)
        await self._handshake()
        self._reader_task = asyncio.create_task(
            self._reader_loop(), name="local-browser-sdk-reader"
        )
        self._stderr_task = asyncio.create_task(
            self._stderr_loop(), name="local-browser-sdk-stderr"
        )
        self._started = True
        self._degraded_reason = ""
        self.logger.info("[LocalBrowserSDK] MCP ready pid=%s", self.pid)

    async def stop(self) -> None:
        self._stopping = True
        self._started = False

        for task in (self._reader_task, self._stderr_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._reader_task = None
        self._stderr_task = None

        for fut in self._pending.values():
            if not fut.done():
                fut.cancel()
        self._pending.clear()
        await self._kill_process()

    async def restart(self, reason: str) -> None:
        async with self._restart_lock:
            if self.restart_count >= self.config.max_restarts_per_task:
                limit_reason = self._format_restart_limit_reason(reason)
                self._degraded_reason = limit_reason
                await self.stop()
                raise RuntimeError(limit_reason)

            self.restart_count += 1
            self._degraded_reason = reason
            self.logger.warning(
                "[LocalBrowserSDK] MCP degraded，准备重启 count=%s reason=%s",
                self.restart_count,
                reason,
            )
            await self.stop()
            await self.start()

    async def list_tools(self) -> list[dict]:
        await self._restart_if_log_degraded()
        resp = await self._request("tools/list", {}, timeout=15.0)
        return resp.get("result", {}).get("tools", [])

    async def call_tool(
        self, name: str, arguments: dict, timeout: float | None = None
    ) -> str:
        async with self._tool_lock:
            # ── 入口：仅当 log 出现 CDP hard signal（场景 ④）才 restart ───
            await self._restart_if_log_degraded()
            call_timeout = self._resolve_timeout(name, timeout)
            self.last_tool_timeout = call_timeout
            try:
                resp = await self._request(
                    "tools/call",
                    {"name": name, "arguments": arguments},
                    timeout=call_timeout,
                )
            except asyncio.TimeoutError:
                # 场景 ①：单次工具超时 ≠ MCP 坏了，不 restart，直接抛给上层
                # 由模型自己决定重试或换工具
                raise
            except Exception as exc:
                # 场景 ③：调用抛错 + 已 degraded → 真坏了，restart
                if self.degraded_reason:
                    return await self._restart_and_return_notice(self.degraded_reason)
                raise exc

            text, _empty_image = self._extract_content(resp)
            # 场景 ②（截图返回空 / QRI 自报超时）不再 restart：单次失败
            # 让模型看到错误文本自己决定 retry

            # 场景 ④：调用完再扫一次 log，命中 hard signal 才 restart
            reason = self.health.scan()
            if reason:
                await self.restart(reason)
            return text

    async def _restart_and_return_notice(self, reason: str) -> str:
        if self.restart_count >= self.config.max_restarts_per_task:
            limit_reason = self._format_restart_limit_reason(reason)
            self._degraded_reason = limit_reason
            await self.stop()
            return f"[mcp_degraded] {limit_reason}"
        try:
            await self.restart(reason)
            return (
                f"[mcp_restarted] {reason}，"
                f"已重启本地浏览器 MCP，请重试当前操作"
            )
        except Exception as exc:
            return (
                f"[mcp_degraded] {self._format_restart_limit_reason(reason)}，"
                f"MCP重启失败: {type(exc).__name__}: {exc}"
            )

    def _format_restart_limit_reason(self, reason: str) -> str:
        prefix = f"重启次数超过限制({self.config.max_restarts_per_task})"
        if reason.startswith(prefix):
            return reason
        return f"{prefix}: {reason}"

    async def _restart_if_log_degraded(self) -> None:
        reason = self.health.scan()
        if reason:
            await self.restart(reason)

    def _resolve_timeout(self, name: str, timeout: float | None) -> float:
        base = timeout if timeout is not None else self.config.tool_timeout
        if name == "browser_take_screenshot":
            base = min(base, self.config.screenshot_timeout)
        else:
            base = min(base, self.config.tool_timeout)
        return max(1.0, float(base))

    def _is_screenshot_degraded(self, name: str, text: str, empty_image: bool) -> bool:
        lower = text.lower()
        return (
            name == "browser_take_screenshot"
            and (
                empty_image
                or "taking screenshot timed out after 30 seconds" in lower
            )
        )

    def _extract_content(self, resp: dict) -> tuple[str, bool]:
        if resp.get("error"):
            return f"Error: {resp['error']}", False

        content = resp.get("result", {}).get("content", [])
        if not isinstance(content, list):
            return str(content), False

        parts: list[str] = []
        empty_image = False
        for item in content:
            if not isinstance(item, dict):
                continue
            item_type = item.get("type", "")
            if item_type == "text":
                parts.append(str(item.get("text", "") or ""))
            elif item_type == "image":
                data = item.get("data")
                if data:
                    parts.append(str(data))
                else:
                    empty_image = True
        return "\n".join(parts), empty_image

    async def _request(self, method: str, params: dict, timeout: float) -> dict:
        if not self._started and method != "initialize":
            raise RuntimeError("MCP process not started")
        req_id = self._next_id
        self._next_id += 1
        fut = asyncio.get_event_loop().create_future()
        self._pending[req_id] = fut
        await self._write({
            "jsonrpc": "2.0", "id": req_id, "method": method, "params": params,
        })
        try:
            return await asyncio.wait_for(asyncio.shield(fut), timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(req_id, None)
            raise
        except asyncio.CancelledError:
            self._pending.pop(req_id, None)
            raise

    async def _write(self, msg: dict) -> None:
        if not self._process or not self._process.stdin:
            raise RuntimeError("MCP stdin is not available")
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        async with self._write_lock:
            self._process.stdin.write(data)
            await self._process.stdin.drain()

    async def _handshake(self) -> None:
        await self._write({
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "local-browser-sdk", "version": "1.0.0"},
            },
        })
        raw = await asyncio.wait_for(self._process.stdout.readline(), timeout=30.0)
        if not raw:
            raise RuntimeError("MCP initialize returned EOF")
        json.loads(raw.decode("utf-8", errors="replace"))
        await self._write({
            "jsonrpc": "2.0", "method": "notifications/initialized", "params": {}
        })

    async def _reader_loop(self) -> None:
        try:
            while True:
                raw = await self._process.stdout.readuntil(b"\n")
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    self.logger.warning(
                        "[LocalBrowserSDK] MCP非JSON响应: %s", line[:200]
                    )
                    continue
                msg_id = msg.get("id")
                if msg_id is None:
                    continue
                fut = self._pending.pop(msg_id, None)
                if fut and not fut.done():
                    fut.set_result(msg)
                else:
                    self.late_response_count += 1
                    if not self._stopping:
                        self.logger.warning(
                            "[LocalBrowserSDK] 收到孤儿MCP响应 id=%s late_count=%s",
                            msg_id, self.late_response_count,
                        )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._stopping:
                self.logger.error(
                    "[LocalBrowserSDK] reader_loop异常: %s", exc, exc_info=True
                )
                for fut in self._pending.values():
                    if not fut.done():
                        fut.set_exception(RuntimeError(f"MCP reader died: {exc}"))
                self._pending.clear()

    async def _stderr_loop(self) -> None:
        try:
            while True:
                raw = await self._process.stderr.readline()
                if not raw:
                    return
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    self.logger.debug("[LocalBrowserSDK:MCP:stderr] %s", line[:500])
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._stopping:
                self.logger.debug("[LocalBrowserSDK] stderr_loop异常: %s", exc)

    async def _kill_process(self) -> None:
        if not self._process:
            return
        pid = self._process.pid
        try:
            if self._process.returncode is None:
                if sys.platform == "win32":
                    await _kill_process_tree_windows(pid)
                else:
                    await _kill_process_tree_unix(pid)
                await asyncio.wait_for(self._process.wait(), timeout=5.0)
        except Exception as exc:
            self.logger.warning(
                "[LocalBrowserSDK] 强制终止MCP异常 pid=%s error=%s", pid, exc
            )
        finally:
            self._process = None

    def _build_cmd(self) -> list[str]:
        args = [
            f"--cdp-endpoint={self.config.cdp_endpoint}",
            f"--caps={self.config.caps}",
        ]
        viewport = f"{self.config.viewport_width}x{self.config.viewport_height}"
        if viewport:
            args.append(f"--viewport-size={viewport}")

        # ── 优先级 1：skill 内置离线 vendor（公网环境走这条）─────────
        vendor_entry = self._resolve_vendor_entry()
        if vendor_entry is not None:
            node_cmd = shutil.which("node")
            if not node_cmd:
                raise RuntimeError(
                    "找到离线 vendor QRI 入口，但 PATH 里没有 node，"
                    "请先安装 Node.js"
                )
            self.logger.info(
                "[LocalBrowserSDK] 使用离线 vendor QRI entry=%s", vendor_entry
            )
            return [node_cmd, str(vendor_entry), *args]

        # ── 优先级 2：全局安装的 quark-use-mcp 二进制 ───────────────
        bin_path = shutil.which("quark-use-mcp")
        if bin_path:
            return [bin_path, *args]

        # ── 优先级 3：npx 拉取（内网环境兜底）──────────────────────
        npx_cmd = shutil.which("npx.cmd") or shutil.which("npx")
        if not npx_cmd:
            raise RuntimeError(
                "未找到 QRI 入口：vendor tarball、quark-use-mcp、npx 均不可用"
            )
        return [
            npx_cmd,
            "-y",
            f"--registry={self.config.npx_registry}",
            self.config.npx_package,
            *args,
        ]

    def _resolve_vendor_entry(self) -> Path | None:
        """
        定位 skill 内置的离线 QRI 入口。约定布局：
          <本文件同级>/vendor/qri-node-modules.tar.gz          （提交进 git 的 tarball）
          <本文件同级>/vendor/quark-remote-interface/...       （首次运行时解压产物）

        若已解压 → 直接返回入口路径
        若只有 tarball → 加文件锁解压后返回
        若都没有 → 返回 None（回落到上层的 quark-use-mcp / npx）
        """
        vendor_dir = Path(__file__).resolve().parent / _VENDOR_DIR_NAME
        entry_path = vendor_dir / _VENDOR_ENTRY_RELPATH
        if entry_path.is_file():
            return entry_path

        tarball = vendor_dir / _VENDOR_TARBALL_NAME
        if not tarball.is_file():
            return None

        # 加锁避免多进程 / 多线程同时解压
        lock_path = vendor_dir / ".qri_extract.lock"
        vendor_dir.mkdir(parents=True, exist_ok=True)
        _acquire_extract_lock(lock_path, timeout=120.0)
        try:
            # 二次检查：等锁期间可能已被其他进程解开
            if entry_path.is_file():
                return entry_path
            self.logger.info(
                "[LocalBrowserSDK] 首次运行，解压离线 vendor QRI: %s -> %s",
                tarball,
                vendor_dir,
            )
            _safe_extract_tarball(tarball, vendor_dir)
        finally:
            try:
                lock_path.unlink()
            except FileNotFoundError:
                pass

        if entry_path.is_file():
            return entry_path
        self.logger.warning(
            "[LocalBrowserSDK] 解压完 vendor tarball 后仍找不到入口: %s", entry_path
        )
        return None


def _acquire_extract_lock(lock_path: Path, timeout: float) -> None:
    """跨平台简易文件锁：以独占方式创建 lock 文件；已存在则轮询等待。"""
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("utf-8"))
            os.close(fd)
            return
        except FileExistsError:
            # 若锁文件是"陈旧"的（超过 timeout 仍未清理），主动接管
            try:
                mtime = lock_path.stat().st_mtime
                if time.time() - mtime > timeout:
                    lock_path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"等待 QRI vendor 解压锁超时: {lock_path}"
                )
            time.sleep(0.2)


def _safe_extract_tarball(tarball: Path, dest_dir: Path) -> None:
    """
    使用 tarfile 解压，拒绝跨目录逃逸的成员（防御 tar-slip）。
    先解压到 dest_dir/.tmp_extract，再原子性 rename，避免半解压状态被误当成功。
    """
    dest_dir = dest_dir.resolve()
    tmp_dir = dest_dir / ".tmp_extract"
    if tmp_dir.exists():
        import shutil as _shutil
        _shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    with tarfile.open(tarball, "r:gz") as tf:
        members = []
        for m in tf.getmembers():
            member_path = (tmp_dir / m.name).resolve()
            if not str(member_path).startswith(str(tmp_dir) + os.sep) and \
               member_path != tmp_dir:
                raise RuntimeError(f"tar 成员越界，拒绝解压: {m.name}")
            members.append(m)
        # Python 3.12+ 支持 filter='data'，更早版本用默认
        try:
            tf.extractall(tmp_dir, members=members, filter="data")  # type: ignore[arg-type]
        except TypeError:
            tf.extractall(tmp_dir, members=members)

    # 将 tmp_extract 下的内容合并进 dest_dir
    for child in tmp_dir.iterdir():
        target = dest_dir / child.name
        if target.exists():
            import shutil as _shutil
            if target.is_dir():
                _shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink()
        child.rename(target)
    tmp_dir.rmdir()


# ── 自适应 FileHandler：把 __name__ logger 的 INFO+ 输出落到 output_dir/logs/local_browser_sdk.log
# 幂等：全局标记 + logger 属性双重去重，多任务/多实例共存时不会重复挂
_LBS_HANDLER_MARK_ATTR = "_lbs_file_handler_bound"
_LBS_LOG_FILENAME = "local_browser_sdk.log"

def _ensure_local_browser_sdk_file_handler(log_dir: Path) -> None:
    """
    给 local_browser_sdk 系列 logger 挂一个 RotatingFileHandler。
    - 只挂一次（logger 属性做标记）
    - 独立于外部 logging 配置，不影响 root / 其他 handler
    - 目标路径：<log_dir>/local_browser_sdk.log
    """
    lbs_logger = logging.getLogger("local_browser_sdk")
    # 覆盖本包所有子 logger（local_browser_sdk.mcp_process 等）
    if getattr(lbs_logger, _LBS_HANDLER_MARK_ATTR, False):
        return
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        target = log_dir / _LBS_LOG_FILENAME
        from logging.handlers import RotatingFileHandler
        handler = RotatingFileHandler(
            target,
            maxBytes=10 * 1024 * 1024,   # 10 MB rotate
            backupCount=5,
            encoding="utf-8",
            delay=True,
        )
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s [pid=%(process)d] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        lbs_logger.addHandler(handler)
        # 保底：即使 root 未配置，也让 INFO 通过（不影响外层已有配置）
        if lbs_logger.level > logging.INFO or lbs_logger.level == logging.NOTSET:
            lbs_logger.setLevel(logging.INFO)
        setattr(lbs_logger, _LBS_HANDLER_MARK_ATTR, True)
    except Exception:
        # 落盘失败不能影响主流程，静默降级到已有 handler（可能只有 stderr）
        pass


async def _kill_process_tree_windows(pid: int) -> None:
    import subprocess

    loop = asyncio.get_event_loop()

    def _sync_kill() -> None:
        try:
            import psutil
            try:
                parent = psutil.Process(pid)
                children = parent.children(recursive=True)
                all_processes = children + [parent]
                for child in children:
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                try:
                    parent.kill()
                except psutil.NoSuchProcess:
                    pass
                _, alive = psutil.wait_procs(all_processes, timeout=5)
                for process in alive:
                    try:
                        process.kill()
                    except psutil.NoSuchProcess:
                        pass
            except psutil.NoSuchProcess:
                return
            return
        except ImportError:
            pass

        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True,
        )

    await loop.run_in_executor(None, _sync_kill)


async def _kill_process_tree_unix(pid: int) -> None:
    import signal as _signal

    loop = asyncio.get_event_loop()

    def _sync_kill() -> None:
        try:
            import psutil
            try:
                parent = psutil.Process(pid)
                children = parent.children(recursive=True)
                for child in children:
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                parent.kill()
            except psutil.NoSuchProcess:
                return
            return
        except ImportError:
            pass

        try:
            os.killpg(os.getpgid(pid), _signal.SIGKILL)
        except ProcessLookupError:
            pass
        except Exception:
            try:
                os.kill(pid, _signal.SIGKILL)
            except ProcessLookupError:
                pass

    await loop.run_in_executor(None, _sync_kill)
