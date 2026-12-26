from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass


class AdbError(RuntimeError):
    pass


@dataclass(frozen=True)
class DeviceInfo:
    serial: str
    release: str
    package: str
    activity: str
    pid: int | None
    width: int
    height: int


class AndroidDevice:
    def __init__(self, serial: str | None = None, adb: str | None = None):
        self.serial = serial or os.getenv("ANDROID_SERIAL", "emulator-5556")
        self.adb = adb or self._find_adb()

    @staticmethod
    def _find_adb() -> str:
        candidates = []
        for env_name in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
            root = os.getenv(env_name)
            if root:
                candidates.append(os.path.join(root, "platform-tools", "adb.exe"))
        found = shutil.which("adb")
        if found:
            candidates.append(found)
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            candidates.append(os.path.join(local_app_data, "Android", "Sdk", "platform-tools", "adb.exe"))
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        raise AdbError("adb.exe not found; set ANDROID_HOME or ANDROID_SDK_ROOT")

    def _run(self, args: list[str], *, binary: bool = False, timeout: int = 30) -> bytes | str:
        command = [self.adb]
        if self.serial:
            command.extend(["-s", self.serial])
        command.extend(args)
        kwargs = {"capture_output": True, "timeout": timeout, "check": False}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            completed = subprocess.run(command, **kwargs)
        except subprocess.TimeoutExpired as exc:
            raise AdbError(f"adb command timed out after {timeout} seconds") from exc
        if completed.returncode != 0:
            message = completed.stderr.decode("utf-8", errors="replace").strip()
            if not message:
                message = completed.stdout.decode("utf-8", errors="replace").strip()
            raise AdbError(message or f"adb exited with code {completed.returncode}")
        return completed.stdout if binary else completed.stdout.decode("utf-8", errors="replace")

    def devices(self) -> list[str]:
        output = self._run(["devices"]).strip()
        return [line.split()[0] for line in output.splitlines()[1:] if line.strip().endswith("\tdevice")]

    def wait_for_device(self, timeout: int = 60) -> None:
        self._run(["wait-for-device"], timeout=timeout)
        if self.serial not in self.devices():
            raise AdbError(f"device {self.serial} is not online")

    def getprop(self, name: str) -> str:
        return self._run(["shell", "getprop", name]).strip()

    def screenshot(self) -> bytes:
        return self._run(["exec-out", "screencap", "-p"], binary=True, timeout=45)

    def tap(self, x: int, y: int) -> None:
        self._validate_point(x, y)
        self._run(["shell", "input", "tap", str(x), str(y)])

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 400) -> None:
        self._validate_point(x1, y1)
        self._validate_point(x2, y2)
        if not 1 <= duration_ms <= 10000:
            raise ValueError("duration_ms must be between 1 and 10000")
        self._run(["shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(duration_ms)])

    def keycode(self, keycode: int) -> None:
        if keycode < 0:
            raise ValueError("keycode must be non-negative")
        self._run(["shell", "input", "keyevent", str(keycode)])

    def open_app(self, package: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.]+", package):
            raise ValueError("invalid package name")
        output = self._run(["shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"])
        if "No activities found" in output:
            raise AdbError(f"no launcher activity found for {package}")

    def force_stop(self, package: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.]+", package):
            raise ValueError("invalid package name")
        self._run(["shell", "am", "force-stop", package])

    def package_pid(self, package: str) -> int | None:
        output = self._run(["shell", "pidof", package]).strip()
        if not output:
            return None
        try:
            return int(output.split()[0])
        except ValueError:
            return None

    def current_activity(self) -> str:
        commands = (
            ["shell", "dumpsys", "window", "displays"],
            ["shell", "dumpsys", "window", "windows"],
            ["shell", "dumpsys", "input"],
        )
        for args in commands:
            try:
                output = self._run(args, timeout=10)
            except AdbError:
                continue
            for line in output.splitlines():
                if any(marker in line for marker in ("mCurrentFocus", "mFocusedApp", "mFocusedApplication")):
                    match = re.search(r"([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)", line)
                    if match:
                        return match.group(1)
        return ""

    def window_size(self) -> tuple[int, int]:
        output = self._run(["shell", "wm", "size"]).strip()
        match = re.search(r"(\d+)x(\d+)", output)
        if not match:
            raise AdbError(f"cannot parse window size from: {output}")
        return int(match.group(1)), int(match.group(2))

    def install_apk(self, apk_path: str, *, replace: bool = True, downgrade: bool = False) -> None:
        if not os.path.isfile(apk_path):
            raise FileNotFoundError(apk_path)
        args = ["install", "-r" if replace else ""]
        args = [arg for arg in args if arg]
        if downgrade:
            args.append("-d")
        args.append(apk_path)
        self._run(args, timeout=300)

    def info(self) -> DeviceInfo:
        width, height = self.window_size()
        activity = self.current_activity()
        package = activity.split("/", 1)[0] if activity else ""
        return DeviceInfo(
            serial=self.serial,
            release=self.getprop("ro.build.version.release"),
            package=package,
            activity=activity,
            pid=self.package_pid(package) if package else None,
            width=width,
            height=height,
        )

    @staticmethod
    def _validate_point(x: int, y: int) -> None:
        if x < 0 or y < 0:
            raise ValueError("coordinates must be non-negative")
