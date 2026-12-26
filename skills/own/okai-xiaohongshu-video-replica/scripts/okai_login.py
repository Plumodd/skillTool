"""Skill 公共登录进程；两个独立发布包复用同一 RFC8628 设备授权生命周期。"""

import json
import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from okai_auth import LoginWorker
from okai_device_login import CommandDeviceLogin
from okai_transport import SkillError


def output(value):
    """命令统一返回一行JSON；只有非秘密状态和业务数据进入模型上下文。"""
    print(json.dumps(value, ensure_ascii=False), flush=True)


def run_login_worker(client):
    """后台进程仅向父进程发送一次就绪消息，后续状态写入用户私有目录。"""
    sent = False

    def ready(value):
        nonlocal sent
        output(value)
        sent = True

    try:
        LoginWorker(client).run(ready)
    except SkillError as exc:
        if not sent:
            if exc.code == "LOGIN_BUSY":
                output(client.login_status())
            else:
                output({"ok": False, "code": exc.code, "message": exc.message})
        return 2
    return 0


def start_login(client, no_browser, *, command_polling=False):
    """下载Skill跨命令轮询；既有调用方保留后台模式，两种模式共用设备授权协议。"""
    if command_polling:
        result = CommandDeviceLogin(client).begin()
        if result.get("status") == "waiting" and not no_browser:
            result["browser_opened"] = webbrowser.open(result["authorization_url"])
        return result
    command = [
        sys.executable,
        str(Path(sys.argv[0]).resolve()),
        "--api-origin",
        client.transport.origin,
        "--state-dir",
        str(client.store.directory.resolve()),
        "--login-worker",
    ]
    options = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        options["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        options["start_new_session"] = True
    worker = subprocess.Popen(command, **options)
    received = queue.Queue(maxsize=1)

    def receive():
        received.put(worker.stdout.readline())

    threading.Thread(target=receive, daemon=True).start()
    try:
        line = received.get(timeout=60)
    except queue.Empty:
        worker.terminate()
        worker.wait(timeout=5)
        raise SkillError(
            "LOGIN_START_TIMEOUT", "登录进程启动超时，请检查服务部署后重新登录。"
        ) from None
    finally:
        # 就绪后后台进程不再输出，只处理设备授权轮询与状态。
        if worker.stdout:
            worker.stdout.close()
    try:
        result = json.loads(line)
    except ValueError:
        raise SkillError(
            "LOGIN_START_FAILED", "登录进程未启动，请检查Python运行环境。"
        ) from None
    if result.get("status") == "waiting" and not no_browser:
        result["browser_opened"] = webbrowser.open(result["authorization_url"])
    return result
