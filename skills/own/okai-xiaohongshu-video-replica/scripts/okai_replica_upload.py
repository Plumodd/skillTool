"""WorkBuddy 可读取的图片附件直接传到欧咔签发的对象地址。"""

import http.client
import os
import secrets
import stat
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from okai_transport import SkillError

# 最大文件和网络分片属于固定客户端规则，文件内容不通过 MCP 消息或本地临时副本。
MAX_IMAGE_BYTES = 50 * 1024 * 1024
CHUNK_BYTES = 128 * 1024
IMAGE_SUFFIXES = {"jpg": {".jpg", ".jpeg"}, "png": {".png"}, "webp": {".webp"}}
_UNREADABLE = "当前对话里的图片文件暂时无法读取。请用本对话的附件按钮添加图片，或把图片文件拖进本对话，已有任务会继续。"


def _attachment_path(filename: str, workspace: str | None) -> Path:
    """仅接收宿主交付的原文件或指定工作空间内的文件，不按文件名搜索。"""
    path = Path(filename)
    if workspace is None:
        if not path.is_absolute():
            raise SkillError("ATTACHMENT_UNREADABLE", _UNREADABLE)
        return path
    root = Path(workspace)
    try:
        if not root.is_absolute():
            raise ValueError
        root = root.resolve(strict=True)
        path = (root / path).resolve(strict=True)
        if not root.is_dir() or not path.is_relative_to(root):
            raise ValueError
    except (OSError, ValueError, RuntimeError):
        raise SkillError("ATTACHMENT_UNREADABLE", _UNREADABLE) from None
    return path


def _image_name(source, name: str) -> str:
    """按图片头识别文件类型，兼容 WorkBuddy 无后缀的附件缓存；完整解码留给素材登记。"""
    header = source.read(12)
    source.seek(0)
    if header.startswith(b"\xff\xd8\xff"):
        image_type = "jpg"
    elif header.startswith(b"\x89PNG\r\n\x1a\n"):
        image_type = "png"
    elif header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        image_type = "webp"
    else:
        raise SkillError("INVALID_ATTACHMENT", "请选择 JPG、PNG 或 WebP 图片原文件。")
    display = PurePosixPath(name.replace("\\", "/")).name.strip()
    suffix = PurePosixPath(display).suffix
    extension = suffix if suffix.lower() in IMAGE_SUFFIXES[image_type] else f".{image_type}"
    title = (display[:-len(suffix)] if suffix else display) or "参考图"
    return title[:255 - len(extension)] + extension


@contextmanager
def _open_attachment(filename: str, *, workspace: str | None = None, display_name: str | None = None):
    """在申请直传策略前确认原文件、大小及图片格式。"""
    path = _attachment_path(filename, workspace)
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        descriptor = os.open(path, flags)
    except (OSError, ValueError):
        raise SkillError("ATTACHMENT_UNREADABLE", _UNREADABLE) from None
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_IMAGE_BYTES:
            raise SkillError("INVALID_ATTACHMENT", "请选择不超过 50 MiB 且内容完整的参考图文件。")
        source = os.fdopen(descriptor, "rb")
    except BaseException:
        os.close(descriptor)
        raise
    with source:
        try:
            name = _image_name(source, display_name or path.name)
        except OSError:
            raise SkillError("ATTACHMENT_UNREADABLE", _UNREADABLE) from None
        yield source, name, info.st_size


def upload_image(client, filename: str, *, workspace: str | None = None, display_name: str | None = None) -> dict:
    """使用用户指定的附件占位、直传 OSS 并登记，供对象替换使用。"""
    with _open_attachment(filename, workspace=workspace, display_name=display_name) as (source, name, size):
        reply = client.call("begin_replica_image_upload", {"filename": name, "size": size})
        if not reply["ok"]:
            return reply
        policy = reply["data"]
        try:
            _send(source, size, policy)
        except (OSError, http.client.HTTPException, SkillError):
            # 网络中断时对象可能已保存，保留同一个上传身份供后续核验。
            return {"ok": False, "data": {"code": "UPLOAD_UNCONFIRMED", "asset_id": policy["asset_id"],
                                          "message": "暂时无法确认图片上传，请先核对这次上传结果。"}}
    try:
        result = finish_image(client, policy["asset_id"])
    except SkillError as exc:
        result = {"ok": False, "data": {"code": exc.code, "message": exc.message}}
    if not result["ok"]:
        result["data"]["asset_id"] = policy["asset_id"]
    return result


def finish_image(client, asset_id: int) -> dict:
    """已上传的原记录可再次登记，成功后只返回图片身份与规格。"""
    return client.call("finish_replica_image_upload", {"asset_id": asset_id})


def _send(source, size: int, policy: dict) -> None:
    """只向服务签发的 HTTPS 存储地址发送 multipart，不转发欧咔授权或跟随跳转。"""
    endpoint = urlsplit(policy["upload_url"])
    if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.password
            or endpoint.port not in (None, 443) or endpoint.path not in ("", "/")
            or endpoint.query or endpoint.fragment or policy["max_size"] != size):
        raise SkillError("INVALID_UPLOAD_POLICY", "参考图上传地址无法使用，请重新打开本次复刻。")
    fields = {
        "key": policy["object_key"], "policy": policy["policy"],
        "OSSAccessKeyId": policy["access_key_id"], "Signature": policy["signature"],
        **policy["form_fields"],
    }
    boundary = "okai-" + secrets.token_hex(16)
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
             for name, value in fields.items()]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="image"\r\n'
                 f'Content-Type: {policy["mime_type"]}\r\n\r\n')
    first = "".join(parts).encode("utf-8")
    last = f"\r\n--{boundary}--\r\n".encode("ascii")
    connection = http.client.HTTPSConnection(endpoint.hostname, timeout=30)
    try:
        connection.putrequest("POST", "/")
        connection.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
        connection.putheader("Content-Length", str(len(first) + size + len(last)))
        connection.endheaders()
        connection.send(first)
        remaining = size
        while remaining:
            block = source.read(min(remaining, CHUNK_BYTES))
            if not block:
                raise SkillError("ATTACHMENT_CHANGED", "参考图在上传期间发生变化，请重新选择。")
            connection.send(block)
            remaining -= len(block)
        connection.send(last)
        with connection.getresponse() as response:
            if response.status not in {200, 201, 204}:
                raise SkillError("UPLOAD_REJECTED", "参考图未能上传，请重新检查所选文件。")
    finally:
        connection.close()
