"""Word 任务归属、跨进程串行化和限时资源回收；仅使用 Python 标准库。"""

import ctypes
import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

WORD_TIMEOUT = 30
CLEANUP_TIMEOUT = 8
_THREAD_LOCK = threading.Lock()


class WordCleanupError(RuntimeError):
    """无法证明上一次 Word 任务已清理，不允许继续创建 Word 任务。"""


def _state_root():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    else:
        base = Path.home() / "Library" / "Caches"
    return base / "qwen-docx-word"


def _task_root(state_root):
    # macOS Word 是沙盒应用：在其自身临时目录导出，再由 Python 复制到最终输出目录。
    # 避免 Word 为任意输出目录弹出访问授权窗；状态锁仍保存在稳定的用户缓存目录。
    container = Path.home() / "Library" / "Containers" / "com.microsoft.Word" / "Data"
    if platform.system() == "Darwin" and container.is_dir():
        root = container / "tmp" / "qwen-docx-word"
        root.mkdir(parents=True, exist_ok=True)
        return root
    return state_root


def _write_state(path, state):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(state, stream, ensure_ascii=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def _stop_script(proc):
    """仅终止自动化脚本；输出使用文件而非管道，不等待孙进程关闭管道。"""
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=CLEANUP_TIMEOUT)


def _mac_cleanup(state):
    # 只匹配随机任务目录内的两条完整路径；绝不使用 active document、close all 或 quit。
    paths = [state["input"], state["output"]]
    literals = [json.dumps(p, ensure_ascii=False) for p in paths]
    script = '''
if application "Microsoft Word" is not running then return "clean"
with timeout of 5 seconds
    tell application "Microsoft Word"
        set taskPaths to {%s}
        repeat with candidate in (get documents)
            if (posix full name of candidate) is in taskPaths then
                close candidate saving no
            end if
        end repeat
        repeat with candidate in (get documents)
            if (posix full name of candidate) is in taskPaths then return "pending"
        end repeat
    end tell
end timeout
return "clean"
''' % ", ".join(literals)
    try:
        result = subprocess.run(["osascript", "-e", script], capture_output=True,
                                text=True, timeout=CLEANUP_TIMEOUT)
        return result.returncode == 0 and result.stdout.strip() == "clean"
    except (OSError, subprocess.SubprocessError):
        return False


class _WindowsAPI:
    """为 HWND/PID 和 Job Object 显式声明 64 位安全的 Win32 签名。"""

    def __init__(self):
        from ctypes import wintypes as w
        self.w = w
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        definitions = {
            "CreateToolhelp32Snapshot": ([w.DWORD, w.DWORD], w.HANDLE),
            "Process32FirstW": ([w.HANDLE, ctypes.c_void_p], w.BOOL),
            "Process32NextW": ([w.HANDLE, ctypes.c_void_p], w.BOOL),
            "OpenProcess": ([w.DWORD, w.BOOL, w.DWORD], w.HANDLE),
            "CloseHandle": ([w.HANDLE], w.BOOL),
            "QueryFullProcessImageNameW": ([w.HANDLE, w.DWORD, w.LPWSTR,
                                           ctypes.POINTER(w.DWORD)], w.BOOL),
            "GetProcessTimes": ([w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4, w.BOOL),
            "CreateJobObjectW": ([ctypes.c_void_p, w.LPCWSTR], w.HANDLE),
            "SetInformationJobObject": ([w.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                         w.DWORD], w.BOOL),
            "AssignProcessToJobObject": ([w.HANDLE, w.HANDLE], w.BOOL),
            "TerminateProcess": ([w.HANDLE, w.UINT], w.BOOL),
            "WaitForSingleObject": ([w.HANDLE, w.DWORD], w.DWORD),
        }
        for name, (arguments, result) in definitions.items():
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = arguments, result
        self.user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        self.user.GetWindowThreadProcessId.restype = w.DWORD

    def check(self, result):
        if not result:
            raise ctypes.WinError(ctypes.get_last_error())
        return result

    def word_pids(self):
        w = self.w

        class Entry(ctypes.Structure):
            _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                        ("heap", ctypes.c_size_t), ("module", w.DWORD),
                        ("threads", w.DWORD), ("parent", w.DWORD),
                        ("priority", w.LONG), ("flags", w.DWORD),
                        ("exe", w.WCHAR * 260)]

        snapshot = self.kernel.CreateToolhelp32Snapshot(2, 0)
        if snapshot == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = Entry()
            entry.size = ctypes.sizeof(entry)
            found = self.kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            if not found and ctypes.get_last_error() != 18:
                raise ctypes.WinError(ctypes.get_last_error())
            pids = set()
            while found:
                if entry.exe.upper() == "WINWORD.EXE":
                    pids.add(entry.pid)
                found = self.kernel.Process32NextW(snapshot, ctypes.byref(entry))
            if ctypes.get_last_error() != 18:
                raise ctypes.WinError(ctypes.get_last_error())
            return pids
        finally:
            self.kernel.CloseHandle(snapshot)

    def open_word(self, pid):
        # 持有进程句柄，后续清理不会因 PID 被复用而指向另一个进程。
        handle = self.check(self.kernel.OpenProcess(0x1000 | 0x100 | 0x1 | 0x100000,
                                                   False, pid))
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            length = self.w.DWORD(len(buffer))
            self.check(self.kernel.QueryFullProcessImageNameW(handle, 0, buffer,
                                                              ctypes.byref(length)))
            if Path(buffer.value).name.upper() != "WINWORD.EXE":
                raise WordCleanupError("HWND 对应的进程不是 WINWORD.EXE")
            times = [self.w.FILETIME() for _ in range(4)]
            self.check(self.kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)))
            birth = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return handle, birth
        except BaseException:
            self.kernel.CloseHandle(handle)
            raise

    def create_job(self, process):
        w = self.w

        class Limits(ctypes.Structure):
            _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                        ("flags", w.DWORD), ("min_working", ctypes.c_size_t),
                        ("max_working", ctypes.c_size_t), ("active", w.DWORD),
                        ("affinity", ctypes.c_size_t), ("priority", w.DWORD),
                        ("scheduling", w.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Limits), ("io", ctypes.c_uint64 * 6),
                        ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                        ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

        job = self.check(self.kernel.CreateJobObjectW(None, None))
        try:
            limits = Extended()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            self.check(self.kernel.SetInformationJobObject(job, 9, ctypes.byref(limits),
                                                           ctypes.sizeof(limits)))
            self.check(self.kernel.AssignProcessToJobObject(job, process))
            return job
        except BaseException:
            self.kernel.CloseHandle(job)
            raise


class _WindowsOwner:
    def __init__(self):
        self.api = _WindowsAPI()
        self.process = self.job = None
        self.record = None

    def claim(self, hwnd, baseline, document_count):
        pid = self.api.w.DWORD()
        self.api.check(self.api.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)))
        if pid.value in baseline or document_count != 0:
            raise WordCleanupError("拒绝接管用户已有 Word 实例或含已有文档的实例")
        self.process, birth = self.api.open_word(pid.value)
        self.record = {"pid": pid.value, "birth": birth}
        self.job = self.api.create_job(self.process)
        return self.record

    def close(self):
        if self.process is None:
            return True
        try:
            # 给脚本的 Close/Quit 留一点时间；超时才终止已核验归属的专属实例。
            if self.api.kernel.WaitForSingleObject(self.process, 1000) != 0:
                if self.job:
                    self.api.kernel.CloseHandle(self.job)
                    self.job = None
                else:
                    self.api.check(self.api.kernel.TerminateProcess(self.process, 1))
            return self.api.kernel.WaitForSingleObject(self.process, 5000) == 0
        finally:
            if self.job:
                self.api.kernel.CloseHandle(self.job)
                self.job = None
            self.api.kernel.CloseHandle(self.process)
            self.process = None


def _windows_recover(state):
    api = _WindowsAPI()
    owned = state.get("owned")
    if owned:
        if owned["pid"] not in api.word_pids():
            return True
        handle, birth = api.open_word(owned["pid"])
        try:
            if birth != owned["birth"]:
                return True  # 原实例已退出；新实例即使 PID 相同也不能结束。
            api.check(api.kernel.TerminateProcess(handle, 1))
            return api.kernel.WaitForSingleObject(handle, 5000) == 0
        finally:
            api.kernel.CloseHandle(handle)
    # 未拿到 HWND 的启动失败只能证明没有新增 Word 时放行，不猜测新增进程的归属。
    return not (api.word_pids() - set(state.get("baseline", [])))


def _recover(state):
    try:
        if state["platform"] != platform.system():
            return False
        if state["platform"] == "Darwin":
            return _mac_cleanup(state)
        return _windows_recover(state)
    except (OSError, ValueError, KeyError, WordCleanupError):
        return False


class WordTask:
    """在锁内记录任务身份；回收不确定时保留状态和副本，阻止后续 Word 调用。"""

    def __init__(self, input_path, output_format):
        self.source = Path(input_path).resolve()
        self.format = output_format
        self.lock = self.state = self.owner = self.proc = None
        self.root = _state_root()
        self.state_path = self.root / "pending.json"
        self.thread_locked = False
        self.file_locked = False
        self.authorized = False
        self.rejected_shared = False
        self.cleanup_attempted = False
        self.clean = False

    def __enter__(self):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            if not _THREAD_LOCK.acquire(timeout=5):
                raise WordCleanupError("另一个 Word 任务尚未结束")
            self.thread_locked = True
            self.lock = (self.root / "word.lock").open("a+b")
            self.lock.seek(0, 2)
            if self.lock.tell() == 0:
                self.lock.write(b"0")
                self.lock.flush()
            self.lock.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.file_locked = True
            if self.state_path.exists():
                pending = json.loads(self.state_path.read_text(encoding="utf-8"))
                if pending:
                    if not _recover(pending):
                        raise WordCleanupError(f"上次 Word 资源未回收，暂停 Word 转换：{self.state_path}")
                    shutil.rmtree(pending["directory"], ignore_errors=True)
                    _write_state(self.state_path, None)
            directory = Path(tempfile.mkdtemp(prefix="word_task_", dir=_task_root(self.root))).resolve()
            self.input = directory / "source" / self.source.name
            self.input.parent.mkdir()
            self.output = directory / (self.source.stem + "." + self.format)
            shutil.copy2(self.source, self.input)
            self.identity = directory / "identity.txt"
            self.allow = directory / "allow.txt"
            baseline = []
            if os.name == "nt":
                self.owner = _WindowsOwner()
                baseline = sorted(self.owner.api.word_pids())
            self.state = {"platform": platform.system(), "directory": str(directory),
                          "input": str(self.input), "output": str(self.output),
                          "baseline": baseline}
            # 自动化脚本启动前持久化；Python 被强杀后，下一次调用仍能看到未结束任务。
            _write_state(self.state_path, self.state)
            return self
        except BaseException:
            self._unlock()
            raise

    def run(self, command, timeout=WORD_TIMEOUT, **kwargs):
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            self.proc = subprocess.Popen(command, stdout=out, stderr=err, **kwargs)
            deadline = time.monotonic() + timeout
            while self.proc.poll() is None:
                if self.owner and not self.authorized and self.identity.exists():
                    fields = self.identity.read_text(encoding="ascii").strip().split(",")
                    if len(fields) == 2 and all(v.lstrip("-").isdigit() for v in fields):
                        hwnd, count = map(int, fields)
                        try:
                            record = self.owner.claim(hwnd, self.state["baseline"], count)
                        except BaseException as claim_error:
                            if self.owner.record is not None:
                                self.state["owned"] = self.owner.record
                                _write_state(self.state_path, self.state)
                            else:
                                self.rejected_shared = isinstance(claim_error, WordCleanupError)
                            raise
                        self.state["owned"] = record
                        _write_state(self.state_path, self.state)
                        self.allow.write_text("owned", encoding="ascii")
                        self.authorized = True
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    self.proc.wait(timeout=min(0.05, remaining))
                except subprocess.TimeoutExpired:
                    pass
            out.seek(0)
            err.seek(0)
            return (out.read().decode("utf-8", errors="replace").strip(),
                    err.read().decode("utf-8", errors="replace").strip(), self.proc.returncode)

    def finish(self):
        """发布产物前先回收资源；失败状态不可被第二次空句柄检查误判为成功。"""
        if self.cleanup_attempted:
            if not self.clean:
                raise WordCleanupError(f"Word 清理未完成：{self.state_path}")
            return
        self.cleanup_attempted = True
        try:
            if self.proc is not None:
                _stop_script(self.proc)
            if self.owner is not None:
                tracked = self.owner.record is not None
                clean = self.owner.close()
                if not tracked and not self.rejected_shared:
                    clean = clean and _recover(self.state)
            else:
                clean = _recover(self.state)
            self.clean = clean
        except Exception as exc:
            raise WordCleanupError(f"Word 清理失败：{self.state_path}") from exc
        if not self.clean:
            raise WordCleanupError(f"Word 资源仍未回收：{self.state_path}")

    def __exit__(self, kind, error, traceback):
        try:
            try:
                self.finish()
            except WordCleanupError as cleanup_error:
                detail = f"；原始错误：{error}" if error else ""
                raise WordCleanupError(f"Word 清理未完成，后续 Word 转换已暂停：{self.state_path}"
                                       f"{detail}") from cleanup_error
            if self.clean:
                _write_state(self.state_path, None)
                shutil.rmtree(self.state["directory"], ignore_errors=True)
        finally:
            self._unlock()
        return False

    def _unlock(self):
        try:
            if self.lock:
                try:
                    if self.file_locked:
                        if os.name == "nt":
                            import msvcrt
                            self.lock.seek(0)
                            msvcrt.locking(self.lock.fileno(), msvcrt.LK_UNLCK, 1)
                        else:
                            import fcntl
                            fcntl.flock(self.lock.fileno(), fcntl.LOCK_UN)
                finally:
                    self.lock.close()
                    self.lock = None
        finally:
            if self.thread_locked:
                _THREAD_LOCK.release()
                self.thread_locked = False
