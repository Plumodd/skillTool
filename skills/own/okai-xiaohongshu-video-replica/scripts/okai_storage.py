"""本机凭证存储：用户私有目录、原子写入与操作系统进程锁。"""

import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from okai_transport import SkillError


def default_directory():
    """按操作系统用户数据目录保存秘密，独立于技能目录和项目工作区。"""
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "OKAI" / "copy-extraction"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "OKAI" / "copy-extraction"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "okai" / "copy-extraction"


class Store:
    """调用链：命令 -> OS锁 -> 凭证读取/轮换/撤销；锁文件永不删除。"""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else default_directory()
        if self.directory.is_symlink():
            raise SkillError("UNSAFE_STORAGE", "凭证目录不能是符号链接。")
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt":
            self.directory.chmod(0o700)

    @contextmanager
    def lock(self, name, *, busy_code="CLIENT_BUSY"):
        """使用flock/Windows字节锁；进程退出自动释放，不根据时间或PID猜测锁失效。"""
        path = self.directory / (name + ".lock")
        if path.is_symlink():
            raise SkillError("UNSAFE_STORAGE", "锁文件不能是符号链接。")
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        locked = False
        try:
            if os.name == "nt":
                import msvcrt
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                except OSError:
                    raise SkillError(busy_code, "本机已有操作正在执行，请等待完成后再调用。") from None
            else:
                import fcntl
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise SkillError(busy_code, "本机已有操作正在执行，请等待完成后再调用。") from None
            locked = True
            yield
        finally:
            if locked:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def read(self, name):
        """缺少凭证表示未登录；损坏文件显式报错，不隐式切换匿名账号。"""
        path = self.directory / (name + ".json")
        if path.is_symlink():
            raise SkillError("UNSAFE_STORAGE", "凭证文件不能是符号链接。")
        if not path.exists():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError):
            raise SkillError("INVALID_STORAGE", "本机凭证文件已损坏，请退出登录后重新授权。") from None
        if not isinstance(value, dict):
            raise SkillError("INVALID_STORAGE", "本机凭证格式不正确。")
        return value

    def write(self, name, value):
        """0600临时文件+fsync+原子替换，刷新令牌明文不进入日志或技能包。"""
        fd, temporary = tempfile.mkstemp(prefix=".credential-", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(value, stream, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.directory / (name + ".json"))
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def delete(self, name):
        """删除本机秘密不删除锁文件，避免不同进程锁住不同inode。"""
        (self.directory / (name + ".json")).unlink(missing_ok=True)
