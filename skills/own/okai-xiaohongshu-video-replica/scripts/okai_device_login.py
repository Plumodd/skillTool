"""RFC8628设备授权：共享申请协议；下载Skill以独立命令轮询，不依赖常驻子进程。"""

import math
import time
from urllib.parse import urlsplit

from okai_transport import DEVICE_GRANT_TYPE, HTTPFailure, SkillError

# 网站固定授权范围与十分钟授权窗口，属于现有产品协议，不从环境变量读取。
ACCOUNT_SCOPE = "account"
LOGIN_TTL = 600
# 持久化流程标记区别于历史后台轮询，禁止把历史丢失的设备秘密猜测恢复。
COMMAND_LOGIN_FLOW = "device-command"


def request_device_authorization(client):
    """命令/历史后台共用：发现端点 -> 注册公共客户端 -> 申请并校验设备授权。"""
    transport = client.transport
    metadata = transport.discover()
    registration = transport.request(metadata["registration_endpoint"], headers={"X-OKAI-Entry-Source": "skill"}, payload={
        "client_name": client.client_name, "token_endpoint_auth_method": "none",
        "grant_types": [DEVICE_GRANT_TYPE, "refresh_token"], "response_types": [], "scope": ACCOUNT_SCOPE,
    })
    if not registration or not isinstance(registration.get("client_id"), str) or not registration["client_id"]:
        raise SkillError("INVALID_REGISTRATION", "网站返回了无效客户端注册结果。")
    client_id = registration["client_id"]
    issued_at = time.time()
    device = transport.request(metadata["device_authorization_endpoint"], form={
        "client_id": client_id, "scope": ACCOUNT_SCOPE, "resource": transport.resource,
    })
    if not device or not isinstance(device.get("device_code"), str) or len(device["device_code"]) != 43 or not isinstance(device.get("user_code"), str):
        raise SkillError("INVALID_DEVICE_RESPONSE", "设备授权响应缺少有效凭证或核对码。")
    for key in ("expires_in", "interval"):
        if not isinstance(device.get(key), int) or isinstance(device[key], bool) or device[key] <= 0:
            raise SkillError("INVALID_DEVICE_RESPONSE", "设备授权时效或轮询间隔无效。")
    url = device.get("verification_uri_complete")
    parsed = urlsplit(url) if isinstance(url, str) else None
    if parsed is None or parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or not parsed.fragment.startswith("/connections/device?"):
        raise SkillError("INVALID_DEVICE_RESPONSE", "设备授权没有返回有效网站确认链接。")
    return metadata, client_id, device, issued_at


class CommandDeviceLogin:
    """login只申请授权；login-status在协议间隔后兑换一次；秘密仅存在0600用户文件。"""

    def __init__(self, client):
        self.client = client
        self.store = client.store

    def finish(self, status, message, **extra):
        """公开状态与设备秘密分开保存，返回值绝不包含设备码或访问/刷新令牌。"""
        value = {"origin": self.client.transport.origin, "flow": COMMAND_LOGIN_FLOW,
                 "status": status, "message": message, **extra}
        self.store.write("login", value)
        return {"ok": status in {"waiting", "connected"}, **value}

    def begin(self):
        """申请完成即退出；重复login复用有效请求，不重复注册或改变用户核对码。"""
        with self.store.lock("login", busy_code="LOGIN_BUSY"), self.store.lock("credentials"):
            if self.store.read("session"):
                self.client.session()
                return {"ok": True, "status": "already_connected", "message": "已有网站授权，请运行account检查当前状态。"}
            pending = self.store.read("login")
            if pending and pending.get("flow") == COMMAND_LOGIN_FLOW and pending.get("status") == "waiting":
                # 只查询已有请求，不因重复命令发起新一轮授权。
                return self.status_locked(pending)
            self.store.delete("device")
            self.finish("starting", "正在准备网站授权。")
            try:
                metadata, client_id, device, issued_at = request_device_authorization(self.client)
                expires_at = issued_at + min(device["expires_in"], LOGIN_TTL)
                self.store.write("device", {
                    "origin": self.client.transport.origin, "client_id": client_id,
                    "device_code": device["device_code"], "token_endpoint": metadata["token_endpoint"],
                    "revocation_endpoint": metadata["revocation_endpoint"], "expires_at": expires_at,
                    "interval": device["interval"], "next_poll_at": issued_at + device["interval"],
                })
                return self.finish("waiting", "请打开授权链接，登录网站并核对授权码后确认；完成后运行login-status。",
                                   authorization_url=device["verification_uri_complete"], user_code=device["user_code"],
                                   expires_at=expires_at, retry_after=device["interval"])
            except SkillError as exc:
                self.store.delete("device")
                return self.finish("failed", exc.message, code=exc.code)

    def status(self):
        """短命令之间使用相同OS锁与持久化时刻，不能并发兑换或提前触发服务端轮询。"""
        with self.store.lock("login", busy_code="LOGIN_BUSY"), self.store.lock("credentials"):
            pending = self.store.read("login")
            if pending is None:
                return {"ok": True, "status": "not_started"}
            return self.status_locked(pending)

    def status_locked(self, pending):
        """调用方已持有两把锁；先核对账号与检查点，再决定等待、兑换或终止。"""
        if pending.get("origin") != self.client.transport.origin:
            raise SkillError("ORIGIN_MISMATCH", "登录请求属于其他服务地址。")
        if pending.get("status") != "waiting":
            return {"ok": pending.get("status") == "connected", **pending}
        # 凭证已原子落盘但公开状态尚未更新时，以真实凭证为准，绝不再次消费设备码。
        if self.store.read("session"):
            self.client.session()
            self.store.delete("device")
            return self.finish("connected", "网站授权完成，可以继续使用欧咔服务。")
        device = self.store.read("device")
        if not device or device.get("exchange_pending"):
            self.store.delete("device")
            return self.finish("failed", "上次授权兑换结果未知或设备授权记录缺失，请重新运行login；不会重放旧设备码。", code="LOGIN_RESULT_UNKNOWN")
        if device.get("origin") != self.client.transport.origin:
            raise SkillError("ORIGIN_MISMATCH", "设备授权属于其他服务地址。")
        now = time.time()
        if now >= device["expires_at"]:
            self.store.delete("device")
            return self.finish("expired", "授权请求已过期，请重新运行login。", code="LOGIN_EXPIRED")
        if now < device["next_poll_at"]:
            return {"ok": True, **pending, "retry_after": math.ceil(device["next_poll_at"] - now)}
        # 先保存兑换检查点；进程退出或响应丢失后禁止再次使用可能已消费的设备码。
        self.store.write("device", {**device, "exchange_pending": True})
        try:
            tokens = self.client.transport.request(device["token_endpoint"], form={
                "grant_type": DEVICE_GRANT_TYPE, "client_id": device["client_id"],
                "device_code": device["device_code"], "resource": self.client.transport.resource,
            })
            self.client.save_tokens(tokens, device, now)
        except HTTPFailure as exc:
            if exc.oauth_error in {"authorization_pending", "slow_down"}:
                # RFC8628只允许这两个明确未兑换的响应继续；slow_down永久增加5秒间隔。
                interval = device["interval"] + (5 if exc.oauth_error == "slow_down" else 0)
                self.store.write("device", {**device, "interval": interval, "next_poll_at": time.time() + interval})
                return {"ok": True, **pending, "retry_after": interval}
            self.store.delete("device")
            if exc.oauth_error == "expired_token":
                return self.finish("expired", "授权请求已过期，请重新运行login。", code="LOGIN_EXPIRED")
            if exc.oauth_error == "access_denied":
                return self.finish("failed", "用户未批准本次网站授权。", code="AUTHORIZATION_DENIED")
            return self.finish("failed", exc.message, code=exc.code)
        except SkillError as exc:
            self.store.delete("device")
            return self.finish("failed", exc.message, code=exc.code)
        self.store.delete("device")
        return self.finish("connected", "网站授权完成，可以继续使用欧咔服务。")
