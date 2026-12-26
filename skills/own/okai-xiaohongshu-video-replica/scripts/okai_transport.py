"""Skill平铺模块的JSON HTTP边界，仅访问已配置服务，不向重定向地址转发凭证。"""

import http.client
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# API地址随部署变化；发布到其他部署时同步修改此处与连接器mcp.json。
API_ORIGIN = "https://vapi.okai888.com"
# 超时、响应大小与协议版本是客户端固定规则，不作为环境变量。
HTTP_TIMEOUT = 10
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MCP_VERSION = "2025-11-25"
DEVICE_GRANT_TYPE = "urn:ietf:params:oauth:grant-type:device_code"
# 认证能力必须重新验证；标准HTTP缓存指令防止云端代理复用部署前的发现结果。
DISCOVERY_HEADERS = {"Cache-Control": "no-cache", "Pragma": "no-cache"}


class SkillError(Exception):
    """面向模型的稳定错误；不把HTTP请求、秘密凭证或堆栈写入输出。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class HTTPFailure(SkillError):
    """只保留HTTP状态及OAuth标准错误码，用于明确的认证状态转换。"""

    def __init__(self, status, oauth_error=""):
        super().__init__("HTTP_ERROR", f"欧咔服务返回HTTP {status}，本次请求已停止。")
        self.status = status
        self.oauth_error = oauth_error


class NoRedirect(HTTPRedirectHandler):
    """协议端点不允许重定向，避免访问/刷新令牌离开指定服务。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Transport:
    """Skill -> 固定origin的发现/OAuth/MCP；本机HTTP只用于集成验证。"""

    def __init__(self, origin=API_ORIGIN, *, timeout=HTTP_TIMEOUT):
        parsed = urlsplit(origin)
        local = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        if not parsed.netloc or (parsed.scheme != "https" and not local) or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise SkillError("INVALID_ORIGIN", "服务地址必须为HTTPS origin或本机回环HTTP origin。")
        self.origin = origin.rstrip("/")
        self.resource = self.origin + "/mcp"
        self.opener = build_opener(NoRedirect())
        self.timeout = timeout

    def endpoint(self, url):
        """发现得到的端点也必须与发布包指定服务同源。"""
        parsed = urlsplit(url)
        if f"{parsed.scheme}://{parsed.netloc}" != self.origin or parsed.username or parsed.password or parsed.fragment or parsed.query:
            raise SkillError("INVALID_METADATA", "服务发现返回了不属于欧咔服务的端点。")
        return url

    def request(self, url, *, payload=None, form=None, headers=None):
        """HTTP不做网络重试；提交响应不确定时不能自动重复启动付费任务。"""
        self.endpoint(url)
        request_headers = {"Accept": "application/json"}
        request_headers.update(headers or {})
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        if form is not None:
            data = urlencode(form).encode("ascii")
            request_headers["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            try:
                response = self.opener.open(Request(url, data=data, headers=request_headers), timeout=self.timeout)
            except HTTPError as exc:
                # HTTP错误正文同样可能截断；只有完整响应才能用于判断OAuth状态。
                with exc:
                    body = self.read_body(exc)
                try:
                    error = json.loads(body).get("error", "")
                    error = error if isinstance(error, str) else ""
                except (ValueError, AttributeError):
                    error = ""
                raise HTTPFailure(exc.code, error) from None
            with response:
                body = self.read_body(response)
                content_type = response.headers.get_content_type()
        except (http.client.HTTPException, URLError, TimeoutError, OSError):
            # 包括分块传输中断；付费创建或凭证兑换的结果未知，交给调用链停止而非重试。
            raise SkillError("NETWORK_ERROR", "服务响应未完整接收，结果可能未知；不要自动重新提交任务。") from None
        if not body:
            return None
        if content_type != "application/json":
            raise SkillError("UNEXPECTED_TRANSPORT", "欧咔服务必须使用已部署的无状态JSON MCP传输。")
        try:
            result = json.loads(body)
        except ValueError:
            raise SkillError("INVALID_RESPONSE", "欧咔服务返回无效JSON。") from None
        if not isinstance(result, dict):
            raise SkillError("INVALID_RESPONSE", "欧咔服务返回无效协议对象。")
        return result

    def read_body(self, response):
        """有界读取完整HTTP正文，避免定长响应提前断开后将局部JSON当成完整回执。"""
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise SkillError("RESPONSE_TOO_LARGE", "响应超过客户端限制，请到网站查看完整结果。")
        length = response.headers.get("Content-Length")
        if length is not None and (not length.isascii() or not length.isdecimal() or int(length) != len(body)):
            raise SkillError("NETWORK_ERROR", "服务响应长度不完整或无效，结果可能未知；不要自动重新提交任务。")
        return body

    def discover(self):
        """通过资源元数据发现本服务OAuth端点，并校验设备授权公共客户端能力。"""
        resource = self.request(self.origin + "/.well-known/oauth-protected-resource/mcp", headers=DISCOVERY_HEADERS)
        if not resource or resource.get("resource") != self.resource or resource.get("authorization_servers") != [self.origin]:
            raise SkillError("INVALID_METADATA", "资源与授权服务地址不匹配。")
        metadata = self.request(self.origin + "/.well-known/oauth-authorization-server", headers=DISCOVERY_HEADERS)
        if not metadata:
            raise SkillError("INVALID_METADATA", "授权服务发现信息为空。")
        if not isinstance(metadata.get("issuer"), str) or metadata["issuer"].rstrip("/") != self.origin:
            raise SkillError("INVALID_METADATA", "授权服务发现信息的issuer与已配置服务不一致。")
        grants = metadata.get("grant_types_supported")
        if not isinstance(grants, list) or DEVICE_GRANT_TYPE not in grants:
            raise SkillError("INVALID_METADATA", "授权服务发现信息未声明设备授权类型。")
        methods = metadata.get("token_endpoint_auth_methods_supported")
        if not isinstance(methods, list) or "none" not in methods:
            raise SkillError("INVALID_METADATA", "授权服务发现信息未声明公共客户端认证方式none。")
        for name in ("device_authorization_endpoint", "token_endpoint", "registration_endpoint", "revocation_endpoint"):
            if not isinstance(metadata.get(name), str):
                raise SkillError("INVALID_METADATA", f"授权服务发现信息缺少必要端点：{name}。")
            self.endpoint(metadata[name])
        return metadata
