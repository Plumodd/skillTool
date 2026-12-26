"""独立Skill OAuth设备客户端：域名网站确认、HTTPS轮询、刷新轮换和撤销。"""

import math
import time

from okai_device_login import (
    ACCOUNT_SCOPE, COMMAND_LOGIN_FLOW, LOGIN_TTL,
    CommandDeviceLogin, request_device_authorization,
)
from okai_mcp import MCPClient
from okai_transport import DEVICE_GRANT_TYPE, HTTPFailure, SkillError


class AuthClient:
    """命令 -> 凭证锁 -> 认证 -> 现有MCP；任何业务操作仍由网站实时鉴权。"""

    def __init__(self, transport, store, *, client_name="欧咔文案提取 Skill", client_info=None):
        self.transport = transport
        self.store = store
        # 同一设备授权客户端供多个 Skill 复用；名称仅用于网站授权展示，不扩大权限。
        self.client_name = client_name
        self.client_info = client_info

    def session(self):
        """本机记录绑定服务origin，拒绝不同部署之间混用凭证。"""
        record = self.store.read("session")
        if record is None:
            raise SkillError("AUTH_REQUIRED", "请先运行login，通过网站注册、登录并授权。")
        if record.get("origin") != self.transport.origin:
            raise SkillError("ORIGIN_MISMATCH", "本机已连接其他服务地址，请先退出原账号授权。")
        if record.get("refresh_pending"):
            # 刷新期间进程退出时结果未知，不能再次消费可能已使用的旧刷新令牌。
            self.store.delete("session")
            raise SkillError("AUTH_REQUIRED", "上次刷新在完成持久化前中断，请重新登录授权。")
        if not all(isinstance(record.get(key), str) and record[key] for key in ("access_token", "refresh_token", "client_id", "token_endpoint", "revocation_endpoint")) or not isinstance(record.get("expires_at"), (float, int)) or not math.isfinite(record["expires_at"]):
            raise SkillError("INVALID_STORAGE", "本机授权记录不完整，请退出后重新登录。")
        self.transport.endpoint(record["token_endpoint"])
        self.transport.endpoint(record["revocation_endpoint"])
        return record

    def save_tokens(self, tokens, context, issued_at):
        """令牌仅持久化，不输出给模型；到期时间从请求发送前计时避免网络延迟高估。"""
        if not isinstance(tokens, dict) or str(tokens.get("token_type", "")).lower() != "bearer" or tokens.get("scope") != ACCOUNT_SCOPE or not all(isinstance(tokens.get(key), str) and tokens[key] for key in ("access_token", "refresh_token")) or not isinstance(tokens.get("expires_in"), (int, float)) or isinstance(tokens["expires_in"], bool) or not math.isfinite(tokens["expires_in"]) or tokens["expires_in"] <= 0:
            raise SkillError("INVALID_TOKEN_RESPONSE", "授权服务返回的凭证不符合协议，请重新授权。")
        record = {key: context[key] for key in ("origin", "client_id", "token_endpoint", "revocation_endpoint")}
        record.update(access_token=tokens["access_token"], refresh_token=tokens["refresh_token"], expires_at=issued_at + tokens["expires_in"])
        self.store.write("session", record)
        return record

    def refresh(self, record):
        """在OS互斥锁内单次兑换刷新凭证，防止并发重放撤销网站授权。"""
        # 先持久化兑换中的状态；崩溃恢复依据明确状态，不猜测请求是否到达服务端。
        self.store.write("session", dict(record, refresh_pending=True))
        issued_at = time.time()
        try:
            tokens = self.transport.request(record["token_endpoint"], form={"grant_type": "refresh_token", "client_id": record["client_id"], "refresh_token": record["refresh_token"], "resource": self.transport.resource})
            return self.save_tokens(tokens, record, issued_at)
        except HTTPFailure as exc:
            if exc.oauth_error == "invalid_grant":
                self.store.delete("session")
                raise SkillError("AUTH_REQUIRED", "网站授权已失效，请重新登录授权。") from None
            if exc.status == 429 or exc.oauth_error in {"invalid_request", "invalid_client", "unsupported_grant_type", "invalid_scope", "invalid_target"}:
                # 明确拒绝兑换的标准响应没有消费凭证，可以保留原记录。
                self.store.write("session", record)
                raise
            self.store.delete("session")
            raise SkillError("AUTH_REQUIRED", "刷新凭证兑换结果不确定，请重新登录授权。") from None
        except SkillError as exc:
            if exc.code in {"NETWORK_ERROR", "INVALID_TOKEN_RESPONSE", "INVALID_RESPONSE", "UNEXPECTED_TRANSPORT", "RESPONSE_TOO_LARGE"}:
                # 刷新响应未知时旧凭证可能已消费，禁止再次使用造成重放撤销。
                self.store.delete("session")
                raise SkillError("AUTH_REQUIRED", "刷新凭证兑换结果不确定，已停止使用旧凭证，请重新授权。") from None
            raise

    def call(self, name, arguments=None, *, required_variant=None):
        """HTTP401仅在鉴权未通过时续期一次；网络错误和付费业务错误均不自动重试。"""
        with self.store.lock("credentials"):
            record = self.session()
            if record["expires_at"] <= time.time():
                record = self.refresh(record)
            try:
                return MCPClient(self.transport, record["access_token"], client_info=self.client_info).call(
                    name, arguments or {}, required_variant=required_variant,
                )
            except HTTPFailure as exc:
                if exc.status != 401:
                    raise
            record = self.refresh(record)
            try:
                return MCPClient(self.transport, record["access_token"], client_info=self.client_info).call(
                    name, arguments or {}, required_variant=required_variant,
                )
            except HTTPFailure as exc:
                if exc.status != 401:
                    raise
                self.store.delete("session")
                raise SkillError("AUTH_REQUIRED", "网站账号或授权已失效，请重新登录授权。") from None

    def login_status(self):
        """只返回登录状态和临时授权地址，不读取或输出秘密凭证。"""
        pending = self.store.read("login")
        if pending is None:
            return {"ok": True, "status": "not_started"}
        if pending.get("origin") != self.transport.origin:
            raise SkillError("ORIGIN_MISMATCH", "登录请求属于其他服务地址。")
        if pending.get("flow") == COMMAND_LOGIN_FLOW:
            return CommandDeviceLogin(self).status()
        if pending.get("status") in {"starting", "waiting"}:
            try:
                with self.store.lock("login", busy_code="LOGIN_BUSY"):
                    return {"ok": False, "status": "interrupted", "code": "LOGIN_INTERRUPTED", "message": "登录进程已结束，请重新运行login。"}
            except SkillError as exc:
                if exc.code != "LOGIN_BUSY":
                    raise
        return {"ok": pending.get("status") in {"waiting", "connected"}, **pending}

    def logout(self):
        """先取消未完成登录，再撤销网站授权；无论远端结果如何均删除本机秘密。"""
        with self.store.lock("credentials"):
            self.store.write("login", {"origin": self.transport.origin, "status": "cancelled", "message": "用户已取消登录或退出账号。"})
            try:
                if self.store.read("session") is None:
                    return {"ok": True, "status": "logged_out"}
                record = self.session()
                self.transport.request(record["revocation_endpoint"], form={"client_id": record["client_id"], "token": record["refresh_token"], "token_type_hint": "refresh_token"})
            except SkillError:
                raise SkillError("LOGOUT_REMOTE_FAILED", "本机凭证已删除；网站撤销未完成，请在网站个人中心的外部连接中撤销。") from None
            finally:
                self.store.delete("device")
                self.store.delete("session")
            return {"ok": True, "status": "logged_out"}


class LoginWorker:
    """后台设备授权进程；浏览器可位于其他设备，只通过HTTPS获取一次性批准结果。"""

    def __init__(self, client):
        self.client = client

    def finish(self, status, message, **extra):
        """持久化公开状态；设备秘密只在进程内存中，不输出到模型或浏览器。"""
        self.client.store.write("login", {"origin": self.client.transport.origin, "flow": "device", "status": status, "message": message, **extra})

    def poll(self, metadata, client_id, device_code):
        """凭证锁内确认请求未取消，单次兑换；响应不确定时停止，不重放设备秘密。"""
        with self.client.store.lock("credentials"):
            pending = self.client.store.read("login")
            if not pending or pending.get("status") != "waiting":
                raise SkillError("LOGIN_CANCELLED", "本次登录已取消。")
            issued_at = time.time()
            tokens = self.client.transport.request(metadata["token_endpoint"], form={
                "grant_type": DEVICE_GRANT_TYPE, "client_id": client_id,
                "device_code": device_code, "resource": self.client.transport.resource,
            })
            self.client.save_tokens(tokens, {"origin": self.client.transport.origin, "client_id": client_id,
                "token_endpoint": metadata["token_endpoint"], "revocation_endpoint": metadata["revocation_endpoint"]}, issued_at)
            self.finish("connected", "网站授权完成，可以继续使用欧咔服务。")

    def run(self, ready):
        """RFC8628轮询：等待interval，pending继续，slow_down增加5秒，其余错误明确结束。"""
        with self.client.store.lock("login", busy_code="LOGIN_BUSY"):
            with self.client.store.lock("credentials"):
                if self.client.store.read("session"):
                    self.client.session()
                    ready({"ok": True, "status": "already_connected", "message": "已有网站授权，请运行account检查当前状态。"})
                    return
                self.client.store.delete("device")
                self.finish("starting", "正在准备网站授权。")
            try:
                metadata, client_id, device, issued_at = request_device_authorization(self.client)
                url = device["verification_uri_complete"]
                with self.client.store.lock("credentials"):
                    pending = self.client.store.read("login")
                    if not pending or pending.get("status") != "starting":
                        raise SkillError("LOGIN_CANCELLED", "本次登录已取消。")
                    self.finish("waiting", "请打开授权链接，登录网站并核对授权码后确认。",
                        authorization_url=url, user_code=device["user_code"], expires_at=issued_at + device["expires_in"])
                    ready({"ok": True, **self.client.store.read("login")})
                deadline = time.monotonic() + min(device["expires_in"], LOGIN_TTL)
                interval = device["interval"]
                next_poll = time.monotonic() + interval
                while time.monotonic() < deadline:
                    pending = self.client.store.read("login")
                    if not pending or pending.get("status") == "cancelled":
                        return
                    if time.monotonic() < next_poll:
                        time.sleep(min(1, next_poll - time.monotonic()))
                        continue
                    try:
                        self.poll(metadata, client_id, device["device_code"])
                        return
                    except HTTPFailure as exc:
                        if exc.oauth_error == "authorization_pending":
                            pass
                        elif exc.oauth_error == "slow_down":
                            interval += 5
                        elif exc.oauth_error == "access_denied":
                            raise SkillError("AUTHORIZATION_DENIED", "用户未批准本次网站授权。") from None
                        elif exc.oauth_error == "expired_token":
                            self.finish("expired", "授权请求已过期，请重新运行login。", code="LOGIN_EXPIRED")
                            return
                        else:
                            raise
                    next_poll = time.monotonic() + interval
                self.finish("expired", "授权等待已超过十分钟，请重新运行login。", code="LOGIN_EXPIRED")
            except SkillError as exc:
                if exc.code == "LOGIN_CANCELLED":
                    return
                self.finish("failed", exc.message, code=exc.code)
                raise
