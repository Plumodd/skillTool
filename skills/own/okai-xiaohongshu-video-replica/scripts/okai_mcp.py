"""欧咔无状态JSON MCP客户端，执行标准初始化与工具调用生命周期。"""

from okai_transport import MCP_VERSION, SkillError


class MCPClient:
    """一条调用链先初始化，再发送initialized通知，最后调用唯一指定工具。"""

    def __init__(self, transport, access_token, *, client_info=None):
        self.transport = transport
        self.headers = {"Authorization": "Bearer " + access_token, "Accept": "application/json, text/event-stream"}
        self.sequence = 0
        # 默认保留文案提取发布契约，其他 Skill 仅覆盖客户端身份元信息。
        self.client_info = client_info or {"name": "okai-copy-extraction-skill", "version": "2.0.4"}

    def rpc(self, method, params, *, notification=False):
        """核对JSON-RPC请求ID和错误；不把协议失败当成成功业务结果。"""
        body = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            self.sequence += 1
            body["id"] = self.sequence
        response = self.transport.request(self.transport.resource, payload=body, headers=self.headers)
        if notification:
            if response is not None:
                raise SkillError("MCP_PROTOCOL_ERROR", "暂时无法连接欧咔服务，请稍后再试。")
            return None
        if not response or response.get("jsonrpc") != "2.0" or response.get("id") != self.sequence or "error" in response or not isinstance(response.get("result"), dict):
            raise SkillError("MCP_PROTOCOL_ERROR", "暂时无法确认欧咔服务的处理结果，请先在网站查看原记录。")
        return response["result"]

    def require_tool_variant(self, name, argument, value):
        """只读检查服务实际公布的枚举能力，付费调用前拒绝旧版服务。"""
        cursor = None
        visited = set()
        while True:
            page = self.rpc("tools/list", {"cursor": cursor} if cursor else {})
            tools = page.get("tools")
            if not isinstance(tools, list) or not all(isinstance(tool, dict) for tool in tools):
                raise SkillError("MCP_PROTOCOL_ERROR", "暂时无法确认欧咔服务支持的功能，请稍后再试。")
            for tool in tools:
                if tool.get("name") == name:
                    schema = tool.get("inputSchema")
                    properties = schema.get("properties") if isinstance(schema, dict) else None
                    parameter = properties.get(argument) if isinstance(properties, dict) else None
                    values = parameter.get("enum") if isinstance(parameter, dict) else None
                    if isinstance(values, list) and value in values:
                        return
                    raise SkillError("MCP_FEATURE_UNAVAILABLE", "当前欧咔服务暂未开放此操作。")
            cursor = page.get("nextCursor")
            if cursor is None:
                raise SkillError("MCP_FEATURE_UNAVAILABLE", "当前欧咔服务暂未开放此操作。")
            if not isinstance(cursor, str) or not cursor or cursor in visited:
                raise SkillError("MCP_PROTOCOL_ERROR", "暂时无法确认欧咔服务支持的功能，请稍后再试。")
            visited.add(cursor)

    def call(self, name, arguments, *, required_variant=None):
        """先完成约定的协议握手；有新增能力要求时验证目录，再执行原工具。"""
        initialized = self.rpc("initialize", {"protocolVersion": MCP_VERSION, "capabilities": {}, "clientInfo": self.client_info})
        if initialized.get("protocolVersion") != MCP_VERSION:
            raise SkillError("MCP_VERSION_UNSUPPORTED", "服务协议版本与本Skill不匹配，请更新部署或Skill。")
        self.headers["MCP-Protocol-Version"] = MCP_VERSION
        self.rpc("notifications/initialized", {}, notification=True)
        if required_variant is not None:
            self.require_tool_variant(*required_variant)
        result = self.rpc("tools/call", {"name": name, "arguments": arguments})
        data = result.get("structuredContent")
        if not isinstance(data, dict):
            # SDK 可在业务函数执行前拒绝参数并只返回文本；不透出底层异常或盲目换链接重试。
            if result.get("isError") is True:
                raise SkillError("MCP_TOOL_REJECTED", "欧咔未能处理本次请求，请核对填写内容，并先在网站查看是否已有对应记录。")
            raise SkillError("MCP_RESULT_UNAVAILABLE", "暂时无法确认本次操作的结果，请先在欧咔网站查看原记录。")
        return {"ok": not result.get("isError", False), "data": data}
