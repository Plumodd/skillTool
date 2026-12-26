# scripts/utils/logging_setup.py

import os
import sys
import queue
import logging
import threading
import time
from pathlib import Path
from typing import Optional
from logging.handlers import BaseRotatingHandler

_console_ready = False
_log_file: Optional[str] = None
# scripts/utils/logging_setup.py

# ── 格式 ──────────────────────────────────────────────────────────────────────

# 控制台格式：不带行号
_CONSOLE_FORMATTER = logging.Formatter(
    fmt="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# 文件格式：带文件名 + 行号，方便审计定位
_FILE_FORMATTER = logging.Formatter(
    fmt="%(asctime)s [%(name)s] %(levelname)s %(filename)s:%(lineno)d: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def _parse_size(size_str: str) -> int:
    """解析大小字符串为字节数，支持 100M / 1G / 500K"""
    size_str = size_str.strip().upper()
    units = {
        "GB": 1024 ** 3,
        "MB": 1024 ** 2,
        "G": 1024 ** 3,
        "M": 1024 ** 2,
        "KB": 1024,
        "K": 1024,
    }
    for suffix, multiplier in units.items():
        if size_str.endswith(suffix):
            number = size_str[:-len(suffix)].strip()
            return int(float(number) * multiplier)
    return int(size_str)


class SizeAndTimeRotatingFileHandler(BaseRotatingHandler):
    """
    同时按大小和时间切分的 Handler。
    任一条件满足即触发切分：
      - 文件超过 max_bytes
      - 距上次切分超过 interval_seconds

    切分文件命名：{filename}.{YYYY-MM-DD_HH-MM-SS}.{序号}
    超过 backup_count 的旧文件自动删除。
    """

    def __init__(
            self,
            filename: str,
            max_bytes: int = 100 * 1024 * 1024,  # 100MB
            interval_seconds: int = 86400,  # 1天
            backup_count: int = 10,
            encoding: str = "utf-8",
    ):
        self.max_bytes = max_bytes
        self.interval_seconds = interval_seconds
        self.backup_count = backup_count
        self._last_rollover = time.time()
        self._lock = threading.Lock()

        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        super().__init__(filename, mode="a", encoding=encoding, delay=False)

    def shouldRollover(self, record: logging.LogRecord) -> bool:
        # 按大小
        if self.max_bytes > 0 and self.stream:
            self.stream.seek(0, 2)  # 移到末尾
            if self.stream.tell() >= self.max_bytes:
                return True

        # 按时间
        if time.time() - self._last_rollover >= self.interval_seconds:
            return True

        return False

    def doRollover(self) -> None:
        with self._lock:
            # 关闭当前文件
            if self.stream:
                self.stream.close()
                self.stream = None

            # 新文件名：原文件名 + 时间戳
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            rotated = f"{self.baseFilename}.{timestamp}"

            # 如果同一秒内多次切分，加序号避免覆盖
            if Path(rotated).exists():
                idx = 1
                while Path(f"{rotated}.{idx}").exists():
                    idx += 1
                rotated = f"{rotated}.{idx}"

            Path(self.baseFilename).rename(rotated)
            self._last_rollover = time.time()

            # 删除多余旧文件
            self._cleanup_old_files()

            # 重新打开当前文件
            self.stream = self._open()

    def _cleanup_old_files(self) -> None:
        """保留最近 backup_count 个切分文件，其余删除"""
        base = Path(self.baseFilename)
        pattern = f"{base.name}.*"

        # 找到所有切分文件，按修改时间排序
        old_files = sorted(
            base.parent.glob(pattern),
            key=lambda f: f.stat().st_mtime,
        )

        # 超出数量的删掉最老的
        while len(old_files) > self.backup_count:
            to_delete = old_files.pop(0)
            try:
                to_delete.unlink()
            except Exception:
                pass

# ── 异步 Handler ──────────────────────────────────────────────────────────────

class _AsyncHandler(logging.Handler):
    """
    异步日志 Handler。
    emit() 只做入队（内存操作），后台线程负责实际写入和 flush。

    特性：
      - emit() 非阻塞，不影响主线程性能
      - 后台线程批量写入，减少系统调用
      - 进程退出时自动 flush 剩余日志
    """

    _SENTINEL = None  # 停止信号

    def __init__(
        self,
        target: logging.Handler,
        batch_size: int = 20,
        flush_interval: float = 0.1,
    ):
        """
        Args:
            target:         实际执行写入的 Handler（StreamHandler/FileHandler）
            batch_size:     积累多少条后批量写入
            flush_interval: 最长等待多少秒强制 flush（保证实时性）
        """
        super().__init__()
        self._target = target
        self._batch_size = batch_size
        self._flush_interval = flush_interval
        self._queue: queue.Queue = queue.Queue()
        # 让本 Handler 自身的级别对齐 target。Python logging 的级别过滤是
        # 在 Logger.callHandlers → Handler.handle() 里根据 self.level 完成的；
        # 如果这里保持默认 NOTSET(0)，则不论 target 设成什么级别，所有 record
        # 都会被入队并经 target.emit() 直接写出，导致 setLevel() 形同虚设。
        # 见 https://docs.python.org/3/library/logging.html#logging.Handler.handle
        self.setLevel(target.level)

        self._thread = threading.Thread(
            target=self._worker,
            name=f"log-async-{id(self)}",
            daemon=True,  # 主进程退出时自动结束
        )
        self._thread.start()

        # 注册进程退出时的 flush
        import atexit
        atexit.register(self._shutdown)

    def emit(self, record: logging.LogRecord) -> None:
        """只入队，不阻塞。"""
        try:
            self._queue.put_nowait(record)
        except queue.Full:
            pass  # 队列满时丢弃，避免阻塞

    def _worker(self) -> None:
        """后台线程：批量写入 + 定时 flush。"""
        batch = []
        while True:
            try:
                # 等待第一条日志，最多等 flush_interval 秒
                record = self._queue.get(timeout=self._flush_interval)

                if record is self._SENTINEL:
                    break

                batch.append(record)

                # 趁热打铁：把队列里已有的都取出来（不等待）
                while len(batch) < self._batch_size:
                    try:
                        record = self._queue.get_nowait()
                        if record is self._SENTINEL:
                            self._flush_batch(batch)
                            return
                        batch.append(record)
                    except queue.Empty:
                        break

                self._flush_batch(batch)
                batch = []

            except queue.Empty:
                # 超时：把已有的批量写出去，保证实时性
                if batch:
                    self._flush_batch(batch)
                    batch = []

    def _flush_batch(self, batch: list) -> None:
        """批量写入 + 一次 flush。"""
        for record in batch:
            try:
                self._target.emit(record)
            except Exception:
                pass
        try:
            self._target.flush()
        except Exception:
            pass

    def _shutdown(self) -> None:
        """进程退出时：写完剩余日志。"""
        self._queue.put(self._SENTINEL)
        self._thread.join(timeout=3.0)
        # 剩余的直接同步写
        while not self._queue.empty():
            try:
                record = self._queue.get_nowait()
                if record is not self._SENTINEL:
                    self._target.emit(record)
            except queue.Empty:
                break
        self._target.flush()

    def close(self) -> None:
        self._shutdown()
        self._target.close()
        super().close()


# ── 格式 ──────────────────────────────────────────────────────────────────────

_FORMATTER = logging.Formatter(
    fmt="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ── 内部初始化 ────────────────────────────────────────────────────────────────

def _make_stream_handler(level: int) -> _AsyncHandler:
    """创建控制台异步 Handler。"""
    if sys.platform == "win32":
        import io
        # ★ 用 sys.__stdout__ 而不是 sys.stdout
        # sys.stdout 可能已被重定向为自定义对象（无 buffer 属性）
        real_stdout = sys.__stdout__
        if hasattr(real_stdout, 'buffer'):
            stream = io.TextIOWrapper(
                real_stdout.buffer,
                encoding="utf-8",
                errors="replace",
                line_buffering=True,
            )
        else:
            stream = real_stdout
    else:
        stream = sys.__stdout__  # ★ 同样改为 sys.__stdout__

    target = logging.StreamHandler(stream=stream)
    target.setLevel(level)
    target.setFormatter(_CONSOLE_FORMATTER)

    return _AsyncHandler(target, batch_size=10, flush_interval=0.05)


def _make_file_handler(log_file: str, level: int) -> _AsyncHandler:
    """按大小+时间同时切分"""

    max_bytes = _parse_size(
        os.getenv("LOG_MAX_SIZE", "100M")
    )
    interval_seconds = int(
        os.getenv("LOG_ROTATE_INTERVAL_SECONDS", "86400")
    )
    backup_count = int(
        os.getenv("LOG_BACKUP_COUNT", "10")
    )

    try:
        target = SizeAndTimeRotatingFileHandler(
            filename=log_file,
            max_bytes=max_bytes,
            interval_seconds=interval_seconds,
            backup_count=backup_count,
            encoding="utf-8",
        )
    except (OSError, PermissionError):
        # 日志文件打不开时（Windows 上常见于被占用 / ACL 不足），降级为 NullHandler，
        # 避免 get_logger() 调用方直接崩溃；主流程日志本轮丢失，进程存活。
        target = logging.NullHandler()
        target.setLevel(level)
        return _AsyncHandler(target, batch_size=50, flush_interval=0.2)

    target.setLevel(level)
    # ★ 文件使用带行号的格式
    target.setFormatter(_FILE_FORMATTER)

    return _AsyncHandler(target, batch_size=50, flush_interval=0.2)


def get_task_logger(task_id: str, log_dir: str) -> logging.Logger:
    _ensure_console()

    logger_name = f"task.{task_id}"
    logger = logging.getLogger(logger_name)

    if logger.handlers:
        return logger

    log_path = Path(log_dir) / task_id / "agent.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)

        target = logging.FileHandler(log_path, encoding="utf-8", mode="a")
        target.setLevel(logging.DEBUG)
        # ★ 任务专属文件也带行号
        target.setFormatter(_FILE_FORMATTER)
    except (OSError, PermissionError):
        # 与 _make_file_handler 保持一致：文件打不开则降级为 NullHandler，
        # 该 task logger 不落盘，但调用链不受影响。
        target = logging.NullHandler()
        target.setLevel(logging.DEBUG)

    logger.addHandler(
        _AsyncHandler(target, batch_size=20, flush_interval=0.1)
    )
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    return logger


# scripts/utils/logging_setup.py

def _ensure_console() -> None:
    global _console_ready
    if _console_ready:
        return
    _console_ready = True

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.INFO)
    # stdout 在本 skill 里被父进程 (cowork-agent) 作为 NDJSON 事件协议通道消费
    # （见 executor/local_event_sink.py），因此 root 冒泡到 stdout 的日志一律
    # 降级为 WARNING+，避免 INFO 噪音污染协议流导致 60000 chars 截断。
    # 需要出现在 stdout 的 logger 必须显式调用 enable_terminal_output(...) 挂
    # terminal handler + propagate=False（如 browser.heartbeat）。
    root.addHandler(_make_stream_handler(logging.WARNING))

    # 压制第三方库噪音（这些库走 root 传播，用 level 控制即可）
    _SUPPRESS_LOGGERS = {
        "httpx"          : logging.WARNING,
        "websockets"     : logging.WARNING,
        "asyncio"        : logging.WARNING,
        "uvicorn.access" : logging.WARNING,
        "urllib3"        : logging.ERROR,
        # agentbay 会被 ensure_browser_sdk_file_logging 单独处理
        # 这里先压制，防止 ensure_browser_sdk_file_logging 未调用时漏出
        "agentbay"       : logging.ERROR,
        # executor 内部细节保留控制台 WARNING 级别
        "executor.toolkit": logging.WARNING,
        "executor.new_toolkit": logging.WARNING,  # ← 新增
    }
    for name, level in _SUPPRESS_LOGGERS.items():
        logging.getLogger(name).setLevel(level)

    # 注意：browser_sdk.* 的控制台压制
    # 不在这里用 setLevel 处理，而是在 ensure_browser_sdk_file_logging()
    # 中通过 propagate=False 彻底隔离，避免干扰文件日志级别


def _ensure_file(logger: logging.Logger) -> None:
    if not _log_file:
        return

    log_path = Path(_log_file).resolve()
    for h in logger.handlers:
        inner = getattr(h, "_target", None)
        if (
            isinstance(inner, logging.FileHandler)
            and Path(getattr(inner, "baseFilename", "")).resolve() == log_path
        ):
            return

    logger.addHandler(_make_file_handler(_log_file, logging.DEBUG))


# ── 公开 API ──────────────────────────────────────────────────────────────────

def set_log_file(path: str) -> None:
    global _log_file
    _log_file = path


def get_logger(name: str) -> logging.Logger:
    _ensure_console()
    logger = logging.getLogger(name)
    _ensure_file(logger)
    return logger

#
# def get_task_logger(task_id: str, log_dir: str) -> logging.Logger:
#     _ensure_console()
#
#     logger_name = f"task.{task_id}"
#     logger = logging.getLogger(logger_name)
#
#     if logger.handlers:
#         return logger
#
#     log_path = Path(log_dir) / task_id / "agent.log"
#     log_path.parent.mkdir(parents=True, exist_ok=True)
#
#     target = logging.FileHandler(log_path, encoding="utf-8", mode="a")
#     target.setLevel(logging.DEBUG)
#     target.setFormatter(_FORMATTER)
#
#     logger.addHandler(
#         _AsyncHandler(target, batch_size=20, flush_interval=0.1)
#     )
#     logger.setLevel(logging.DEBUG)
#     logger.propagate = False
#     return logger

def set_log_file_by_name(filename: str) -> None:
    """
    简化版 set_log_file，自动使用 get_log_dir()。
    用法：set_log_file_by_name("test_e2e.log")
    """
    from utils.paths import get_log_dir
    set_log_file(str(get_log_dir() / filename))


def ensure_extra_sdk_file_logging(extra_logger_names: list[str]) -> None:
    """
    为额外的第三方库 logger 挂载文件 handler 并关闭控制台传播。
    用途：调用方可以按需传入自己需要处理的 logger 名列表。

    与 ensure_browser_sdk_file_logging 的区别：
      - 该函数处理调用方显式声明的 logger
      - 不修改 logger 的 level（保持 NOTSET，继承父级或默认 WARNING）
      - 只做：setLevel(DEBUG) + propagate=False + 挂文件 handler
    """
    if not _log_file:
        return

    log_path = Path(_log_file).resolve()

    for name in extra_logger_names:
        lg = logging.getLogger(name)
        lg.setLevel(logging.DEBUG)
        lg.propagate = False

        already_has = False
        for h in lg.handlers:
            inner = getattr(h, "_target", None)
            target_path = getattr(inner, "baseFilename", None)
            if target_path and Path(target_path).resolve() == log_path:
                already_has = True
                break

        if not already_has:
            lg.addHandler(_make_file_handler(_log_file, logging.DEBUG))


def ensure_browser_sdk_file_logging() -> None:
    """
    为 browser_sdk 相关 logger 单独挂载文件 handler，
    并关闭向 root logger 的传播（propagate=False），
    确保这些日志：
      - 只写文件（DEBUG 及以上）
      - 不出现在控制台

    必须在 set_log_file() 之后调用才能生效。
    """
    if not _log_file:
        return

    _SDK_LOGGERS = [
        # 原有
        "browser_sdk.factory",
        "browser_sdk.mcp_client",
        "browser_sdk.service.server",
        "browser_sdk.service.registry",
        "browser_sdk.client",
        "browser_sdk.toolkit",
        "browser_sdk._service_runner",
        "agentbay",
        # 新增 ↓
        "new_browser_sdk",   # 顶层 logger，捕获所有子 logger 冒泡
        # 注：host_browser_sdk 不在这里，它走跟其它普通 logger 一样的
        # 冒泡路径 —— INFO 会被 root console handler (WARNING) 过滤只落文件，
        # WARNING/ERROR 仍会输出到 stdout 供模型感知。
    ]

    log_path = Path(_log_file).resolve()

    for name in _SDK_LOGGERS:
        lg = logging.getLogger(name)

        # ① 设置 logger 自身级别为 DEBUG，确保细节日志不被丢弃
        lg.setLevel(logging.DEBUG)

        # ② 关闭向 root 的传播 —— 这是关键
        #    没有这一行，消息会冒泡到 root logger 的控制台 handler
        lg.propagate = False

        # ③ 检查是否已经挂载了指向同一文件的 handler，避免重复添加
        already_has_file_handler = False
        for h in lg.handlers:
            inner = getattr(h, "_target", None)
            target_path = getattr(inner, "baseFilename", None)
            if target_path and Path(target_path).resolve() == log_path:
                already_has_file_handler = True
                break

        if not already_has_file_handler:
            lg.addHandler(_make_file_handler(_log_file, logging.DEBUG))


# 新增：终端专用 Handler，只给特定 logger 用
_terminal_handler: Optional[logging.Handler] = None


def _make_terminal_handler(level: int) -> logging.Handler:
    """
    直接写 sys.__stdout__ 的 Handler。
    sys.stdout 被重定向后，这个 handler 仍能输出到真实终端。
    """

    class _RealStdoutHandler(logging.StreamHandler):
        def emit(self, record: logging.LogRecord) -> None:
            try:
                msg = self.format(record)
                sys.__stdout__.write(msg + "\n")
                sys.__stdout__.flush()
            except Exception:
                pass

    h = _RealStdoutHandler()
    h.setLevel(level)
    h.setFormatter(_CONSOLE_FORMATTER)
    return h


def get_terminal_logger(name: str) -> logging.Logger:
    """
    获取一个会同时输出到终端和文件的 logger。
    用于需要让用户在终端看到的关键信息。
    """
    global _terminal_handler

    _ensure_console()
    logger = logging.getLogger(name)
    _ensure_file(logger)

    # 挂载终端 handler（只挂一次）
    if _terminal_handler is None:
        _terminal_handler = _make_terminal_handler(logging.INFO)

    # 检查是否已经有终端 handler
    for h in logger.handlers:
        if isinstance(h, _AsyncHandler):
            inner = getattr(h, "_target", None)
            if hasattr(inner, "emit") and "RealStdoutHandler" in type(inner).__name__:
                return logger

    logger.addHandler(_terminal_handler)
    logger.propagate = False  # 阻止冒泡到父 logger，避免重复输出
    return logger


def _get_or_create_terminal_handler() -> logging.Handler:
    """获取或创建终端 handler（单例）"""
    global _terminal_handler
    if _terminal_handler is not None:
        return _terminal_handler

    class _RealStdoutHandler(logging.StreamHandler):
        """直接写 sys.__stdout__，不受 sys.stdout 重定向影响"""
        def emit(self, record: logging.LogRecord) -> None:
            try:
                msg = self.format(record)
                sys.__stdout__.write(msg + "\n")
                sys.__stdout__.flush()
            except Exception:
                pass

    h = _RealStdoutHandler()
    h.setLevel(logging.INFO)
    h.setFormatter(_CONSOLE_FORMATTER)
    _terminal_handler = h
    return _terminal_handler


def enable_terminal_output(*logger_names: str) -> None:
    """
    让指定的 logger 输出到真实终端（sys.__stdout__）。
    sys.stdout 被重定向后仍然有效。

    用法：
        enable_terminal_output(
            "new_run_task",
            "executor.new_ws_loop",
            "executor.new_toolkit",
        )
    """
    h = _get_or_create_terminal_handler()

    for name in logger_names:
        lg = logging.getLogger(name)
        # 避免重复挂载
        if h not in lg.handlers:
            lg.addHandler(h)
            lg.propagate = False  # 不再冒泡到 root，避免重复输出
        _ensure_file(lg)  # 同时保证文件也写


class RotatingStreamToFile:
    """
    将流（stdout 或 stderr）写入支持切分的文件。

    切分策略与 SizeAndTimeRotatingFileHandler 一致：
      - 超过 max_bytes 触发切分
      - 超过 interval_seconds 触发切分
      - 保留最近 backup_count 个切分文件

    可选择是否将内容同时透传到原始流（passthrough_filter）。
    """

    def __init__(
            self,
            original,
            log_file_path: Path,
            passthrough_filter=None,  # callable(line) -> bool
            max_bytes: int = 100 * 1024 * 1024,  # 100MB
            interval_seconds: int = 86400,  # 1天
            backup_count: int = 10,
    ):
        self._original = original
        self._log_file_path = Path(log_file_path)
        self._passthrough_filter = passthrough_filter
        self._max_bytes = max_bytes
        self._interval_seconds = interval_seconds
        self._backup_count = backup_count

        # 打开日志文件失败时（Windows 上常见于文件被占用 / ACL 不足 / 只读属性），
        # 降级为"只 passthrough，不落盘"，避免劫持 stderr/stdout 的入口脚本直接崩。
        self._file = self._safe_open()
        self._lock = threading.Lock()
        self._last_rollover = time.time()
        self._buf = ""  # 行缓冲，用于 passthrough_filter

    def _safe_open(self):
        """尝试打开日志文件；失败返回 None（进入降级模式）。"""
        try:
            self._log_file_path.parent.mkdir(parents=True, exist_ok=True)
            return open(
                self._log_file_path, "a",
                encoding="utf-8", errors="replace", buffering=1,
            )
        except (OSError, PermissionError):
            return None

    def _should_rollover(self) -> bool:
        if self._file is None:
            return False
        # 按大小
        if self._max_bytes > 0:
            try:
                self._file.seek(0, 2)
                if self._file.tell() >= self._max_bytes:
                    return True
            except Exception:
                pass
        # 按时间
        if time.time() - self._last_rollover >= self._interval_seconds:
            return True
        return False

    def _do_rollover(self) -> None:
        if self._file is None:
            return
        try:
            self._file.flush()
            self._file.close()
        except Exception:
            pass

        timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        rotated = f"{self._log_file_path}.{timestamp}"

        # 同一秒内多次切分加序号
        if Path(rotated).exists():
            idx = 1
            while Path(f"{rotated}.{idx}").exists():
                idx += 1
            rotated = f"{rotated}.{idx}"

        try:
            self._log_file_path.rename(rotated)
        except Exception:
            pass

        self._last_rollover = time.time()
        self._cleanup_old_files()

        # rotate 后重开文件；再次失败则降级
        self._file = self._safe_open()

    def _cleanup_old_files(self) -> None:
        base = self._log_file_path
        try:
            old_files = sorted(
                base.parent.glob(f"{base.name}.*"),
                key=lambda f: f.stat().st_mtime,
            )
        except OSError:
            return
        while len(old_files) > self._backup_count:
            try:
                old_files.pop(0).unlink()
            except Exception:
                pass

    def write(self, msg: str) -> int:
        with self._lock:
            if self._file is not None:
                if self._should_rollover():
                    self._do_rollover()
                # 写盘失败一次就永久降级，避免每行都抛异常
                try:
                    self._file.write(msg)
                    self._file.flush()
                except (OSError, ValueError):
                    try:
                        self._file.close()
                    except Exception:
                        pass
                    self._file = None

        # passthrough 与是否落盘无关，独立于文件状态
        if self._passthrough_filter is not None:
            self._buf += msg
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                if self._passthrough_filter(line):
                    try:
                        self._original.write(line + "\n")
                        self._original.flush()
                    except Exception:
                        pass

        return len(msg)

    def flush(self):
        with self._lock:
            if self._file is None:
                return
            try:
                self._file.flush()
            except Exception:
                pass

    def fileno(self):
        # 降级模式下转发给原始流的 fd（通常是 sys.__stderr__ / sys.__stdout__），
        # 让 subprocess / dup2 等调用方拿到真实 stderr/stdout，避免级联失败。
        if self._file is None:
            return self._original.fileno()
        return self._file.fileno()

    def isatty(self):
        return False

    @property
    def name(self):
        return str(self._log_file_path)

    @property
    def encoding(self):
        return "utf-8"

    @property
    def errors(self):
        return "replace"

    def readable(self):
        return False

    def writable(self):
        return True

    def seekable(self):
        return False

    def __del__(self):
        if self._file is None:
            return
        try:
            self._file.close()
        except Exception:
            pass
