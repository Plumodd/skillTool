# scripts/utils/updata_message.py
import os
import json
import time
from dataclasses import dataclass

import requests
import uuid
from typing import List, Optional, Dict, Any
from abc import ABC, abstractmethod

from utils.logging_setup import get_logger

logger = get_logger("send_message")


# ==========================
# 1. 消息组件定义 (Components)
# ==========================
class MessageComponent(ABC):
    _type_counters: Dict[str, int] = {}

    @classmethod
    def _next_seq(cls, type_prefix: str) -> str:
        cls._type_counters[type_prefix] = cls._type_counters.get(type_prefix, -1) + 1
        return f"{type_prefix}_{cls._type_counters[type_prefix]}"

    def __init__(self, type_prefix: str):
        self.source_seq = self._next_seq(type_prefix)
        self.placeholder = f"[[{self.source_seq}]]"

    @abstractmethod
    def get_meta_data_block(self) -> Dict[str, Any]:
        pass

    def need_ra_doc(self) -> bool:
        return True

    def is_raw_ra_doc(self) -> bool:
        """
        返回 True 表示 get_meta_data_block() 返回的是完整 ra_doc 结构
        （已含 type/is_valid/data），_build_part_body 直接放入 ra_doc_list，
        不再包一层。

        返回 False（默认）表示 get_meta_data_block() 返回的是 ra_doc.data
        内容，_build_part_body 会包装成完整 ra_doc 结构。
        """
        return False

    @abstractmethod
    def get_content_placeholder(self) -> str:
        return self.placeholder
    def is_tool_call_step(self) -> bool:
        """
        返回 True 表示该组件是新协议的 tool_call_step 类型。
        get_meta_data_block() 返回的元素应放入 multi_load 数组。
        默认 False，只有 ToolCallStepComponent 覆盖为 True。
        """
        return False

class RawRaDocComponent(MessageComponent):
    """
    接收外部已构建好的完整 ra_doc 和占位符。
    用于 execution_card 等自行构建 ra_doc 的场景，
    使其进入 MessageBuilder 复用全部渲染和发送链路。
    """

    def __init__(self, content_placeholder: str, ra_doc: dict):
        # 跳过父类 __init__，source_seq 在外部已确定
        self.source_seq = ""
        self.placeholder = content_placeholder
        self._ra_doc = ra_doc

    def get_meta_data_block(self) -> dict:
        # 返回完整 ra_doc 结构
        return self._ra_doc

    def need_ra_doc(self) -> bool:
        return True

    def is_raw_ra_doc(self) -> bool:
        return True  # ← 告知 _build_part_body 不要再包一层

    def get_content_placeholder(self) -> str:
        return self.placeholder


class TextComponent(MessageComponent):
    def __init__(self, text: str):
        super().__init__("text")
        self.text = text
        self.placeholder = ""

    def get_meta_data_block(self) -> Optional[Dict[str, Any]]:
        return None

    def need_ra_doc(self) -> bool:
        return False

    def get_content_placeholder(self) -> str:
        return self.text


class ImageComponent(MessageComponent):
    def __init__(self, image_url: str, title: str = "", description: str = "",
                 width: int = 0, height: int = 0, label_type: str = "image_size/title",
                 loading_type: str = "correct", refer_id: str = None):
        super().__init__("image_text_list")
        self.image_url = image_url
        self.title = title
        self.description = description
        self.width = width
        self.height = height
        self.label_type = label_type
        self.loading_type = loading_type
        self.refer_id = refer_id if refer_id else self.source_seq
        self.placeholder = f"{{{{Agent_RaPassCard({self.source_seq})}}}}"

    def get_meta_data_block(self) -> Dict[str, Any]:
        return {
            "html": "",
            "type": "image_text_list",
            "content": {
                "subtype": "horizontal-l",
                "list": [{
                    "summary": "",
                    "image_height": str(self.height),
                    "refer_id": self.refer_id,
                    "image_url": self.image_url,
                    "description": self.description,
                    "image_width": str(self.width),
                    "source": self.image_url,
                    "loading_text": "",
                    "start_time": "",
                    "estimated_time": "5"
                }],
                "resource_infos": [{
                    "url": self.image_url,
                    "use_origin_url": True,
                    "refer_id": self.refer_id,
                    "height": self.height,
                    "width": self.width
                }]
            },
            "source_seq": self.source_seq
        }

    def get_content_placeholder(self) -> str:
        return self.placeholder


class InlineActionComponent(MessageComponent):
    def __init__(self, text: str, schema: str, icon_type: str = "reply",
                 consumable: bool = False, display_scope: str = "latest_only" ):
        super().__init__("inline_action_reply")
        self.text = text
        self.schema = schema
        self.icon_type = icon_type
        self.consumable = consumable
        self.display_scope = display_scope
        self.placeholder = f"{{{{Agent_RaPassCard({self.source_seq})}}}}"

    def get_meta_data_block(self) -> Dict[str, Any]:
        return {
            "source_seq": self.source_seq,
            "type": "inline_action_reply",
            "content": {
                "text": self.text,
                "schema": self.schema,
                "icon_type": self.icon_type,
                "consumable": self.consumable,
                "consumed": False,
                "display_scope": self.display_scope,
                "trace": {"spm": "", "extra": {"scene": "chat_inline_reply"}}
            }
        }

    def get_content_placeholder(self) -> str:
        return self.placeholder


# ==========================
# 2. 消息构建器 (Builder)
# ==========================

class _PartSeparator:
    """内部哨兵：标记 part 边界，不对外暴露"""
    pass


_PART_SEP = _PartSeparator()


class MessageBuilder:
    """
    消息构建器，支持多数据片（part）。

    每片通过 next_part() 分隔，最终渲染为独立的卡片。
    所有片合并到同一个 payload 的 parts 数组中，一次性输出。

    用法：
        builder = MessageBuilder()
        builder.add_text("卡片一内容")
        builder.add_image(image_url="...")
        builder.next_part()          # ← 切到卡片二
        builder.add_inline_action(text="完成登录", schema="...")
    """

    def __init__(self):
        self._items: list = []

    # ── 分片控制 ──────────────────────────────────────────────────────────────

    def next_part(self) -> "MessageBuilder":
        """插入分片分隔符，之后的内容属于下一张卡片"""
        if self._items and not isinstance(self._items[-1], _PartSeparator):
            self._items.append(_PartSeparator())
        return self

    # ── 内容追加 ──────────────────────────────────────────────────────────────

    def add_text(self, text: str) -> "MessageBuilder":
        self._items.append(TextComponent(text))
        return self

    def add_image(self, **kwargs) -> "MessageBuilder":
        self._items.append(ImageComponent(**kwargs))
        return self

    def add_inline_action(self, **kwargs) -> "MessageBuilder":
        self._items.append(InlineActionComponent(**kwargs))
        return self

    # ── 工具方法 ──────────────────────────────────────────────────────────────

    def is_empty(self) -> bool:
        """是否没有任何实质内容（忽略分隔符）"""
        return not any(
            not isinstance(item, _PartSeparator)
            for item in self._items
        )

    def merge(self, other: "MessageBuilder") -> "MessageBuilder":
        """
        将另一个 builder 的内容追加到当前 builder。
        自动在两者之间插入分片分隔符（确保各自内容独立成片）。
        返回 self，支持链式调用。
        """
        if other.is_empty():
            return self
        if not self.is_empty():
            # 确保两段内容之间有分隔符
            self.next_part()
        self._items.extend(other._items)
        return self

    # ── 内部：按分隔符拆分成片列表 ───────────────────────────────────────────

    def _split_parts(self) -> list:
        """
        按 _PartSeparator 切分 _items，返回 [[comp,...], [comp,...], ...]
        过滤掉空片。
        """
        parts = []
        current = []

        for item in self._items:
            if isinstance(item, _PartSeparator):
                if current:
                    parts.append(current)
                    current = []
            else:
                current.append(item)

        if current:
            parts.append(current)

        return parts if parts else [[]]

    # ── 内部：单片 → part body ────────────────────────────────────────────────

    @staticmethod
    def _build_part_body(components: list) -> dict:
        """
        将一片组件列表构建为 part body。

        所有组件统一走 ra_doc_list 路径：
          - TextComponent              → content 文本拼接，无 ra_doc
          - ImageComponent             → content 占位符 + ra_doc_list
          - InlineActionComponent      → content 占位符 + ra_doc_list
          - ToolCallStepComponent      → content 占位符(Agent_RaPassCard) + ra_doc_list
          - _RiskStepComponent         → content 占位符(Agent_RaPassCard) + ra_doc_list

        输出结构：
            {
                "content": "文本 + {{Agent_RaPassCard(xxx)}} 占位符",
                "meta_data": {
                    "ra_doc_list": [...],
                }
            }
        """
        content_parts: List[str] = []
        ra_doc_list: List[dict] = []

        for comp in components:
            # ── content 占位符 ────────────────────────────────────────────
            placeholder = comp.get_content_placeholder()
            if placeholder:
                content_parts.append(placeholder)

            # ── ra_doc_list ───────────────────────────────────────────────
            if comp.need_ra_doc():
                block = comp.get_meta_data_block()
                if block:
                    if comp.is_raw_ra_doc():
                        # 已是完整 ra_doc 结构（含 type/is_valid/data），直接放入
                        ra_doc_list.append(block)
                    else:
                        # 是 ra_doc.data 内容，包装成完整结构
                        ra_doc_list.append({
                            "type": "ra_pass",
                            "is_valid": True,
                            "data": block,
                        })

        content = "".join(content_parts)

        meta_data: dict = {}
        if ra_doc_list:
            meta_data["ra_doc_list"] = ra_doc_list

        return {"content": content, "meta_data": meta_data}

    # ── 对外：构建所有片的 body 列表 ─────────────────────────────────────────

    def build_parts(self) -> list:
        """
        返回所有片的 body 列表：[{content, meta_data}, ...]
        供 AgentSender 映射到协议格式。
        """
        return [self._build_part_body(part) for part in self._split_parts()]

    # ── 兼容旧接口 ────────────────────────────────────────────────────────────

    def build_payload_body(self, status: str = "processing") -> dict:
        """兼容旧调用：只返回第一片的 body"""
        return self.build_parts()[0]


# ==========================
# 3. 辅助函数
# ==========================

@dataclass
class COMMUNICATION_CONTEXT:
    run_id: str = ""
    req_id: str = ""
    session_id: str = ""
    session_key: str = ""
    query: str = ""
    user_id: str = ""
    utdid: str = ""
    uid: str = ""
    trace_id: str = ""
    agent_id: str = ""


def get_communication_context(com_context: COMMUNICATION_CONTEXT|None=None)->COMMUNICATION_CONTEXT:
    if com_context is None:
        com_context=COMMUNICATION_CONTEXT()
    com_context.run_id = os.environ.get("OPENCLAW_RUN_ID", "")
    com_context.session_key = os.environ.get("OPENCLAW_SESSION_KEY", "")
    com_context.agent_id = os.environ.get("OPENCLAW_AGENT_ID", "")

    if com_context.run_id:
        from utils.paths import get_var_dir
        file_path = str(get_var_dir() / "run-context" / com_context.run_id)
    else:
        file_path = ""
        if os.path.exists(file_path):
            try:
                with open(file_path, encoding="utf-8") as f:
                    frame = json.loads(f.read())
                com_context.trace_id = frame.get("traceId", "")
                payload_comm = frame.get("payload", {}).get("communication", {})
                com_context.req_id = payload_comm.get("reqid", "")
                com_context.session_id = payload_comm.get("sessionid", "")
                com_context.query = payload_comm.get("query", "")
                com_context.uid = payload_comm.get("uid", "")
                user_info = payload_comm.get("user_info", {})
                com_context.user_id = user_info.get("user_id", "")
                com_context.utdid = user_info.get("utdid", "")
            except Exception as e:
                logger.error(f"invalid json in communication data: {e}")
    return com_context


def get_user_id():
    user_id = "test_default_user"
    user_data_dir = "/root/userdata/user/profile.json"
    if os.path.exists(user_data_dir) and not os.path.isdir(user_data_dir):
        try:
            with open(user_data_dir, encoding="utf-8") as f:
                user_data_map = json.load(f)
            if "user_id" in user_data_map:
                user_id = user_data_map["user_id"]
        except Exception as e:
            logger.error(f"Failed to load user profile: {e}")
    return user_id


# ==========================
# 4. 发送器
# ==========================

class AgentSender:
    """
    负责将 MessageBuilder 转换为协议 payload。

    核心变化：
      - send_through_std()  → 只构建并返回 payload dict，不直接输出
      - build_std_payload() → 纯构建，无副作用
      - 实际输出统一由 new_run_task._print_result() 在任务结束后完成
    """

    def __init__(self):
        self.base_url = "http://127.0.0.1:18811/send"
        self.com_context = COMMUNICATION_CONTEXT()
        get_communication_context(self.com_context)

    # ── std 协议构建（无副作用）──────────────────────────────────────────────

    def build_std_payload(
        self,
        builder: "MessageBuilder",
        event_type: str = "claw_agent_process_event",
    ) -> dict:
        """
        将 MessageBuilder 的所有片构建为 std 协议 payload dict。

        多片 → parts 数组，每片一个 {kind: MESSAGE, data: body}
        不输出，不发送，纯构建，无副作用。
        """
        part_bodies = builder.build_parts()

        parts = [
            {"kind": "MESSAGE", "data": body}
            for body in part_bodies
        ]

        return {
            "errorCode": 0,
            "errorMsg": "",
            "eventType": event_type,
            "data": {
                "parts": parts,
            },
        }

    def send_through_std(
        self,
        builder: "MessageBuilder",
        status: str = "processing",
    ) -> dict:
        """
        构建 std payload 并记录日志，返回 payload dict。
        不直接写 stdout，由调用方（_print_result）统一输出。

        保留此方法签名兼容旧调用，但行为已改为只返回不输出。
        """
        pay_load = self.build_std_payload(builder)
        logger.debug(
            f"[AgentSender] build_std_payload done "
            f"parts={len(pay_load['data']['parts'])}"
        )
        return pay_load

    def send(self, builder: "MessageBuilder", status: str = "processing") -> dict:
        """
        统一入口，走 std 协议。
        返回构建好的 payload dict，不直接输出。
        """
        return self.send_through_std(builder, status)

    # ── channel 协议（保留，独立走 HTTP）─────────────────────────────────────

    def send_through_channel(
            self,
            builder: "MessageBuilder",
            status: str = "processing",
            new_group: bool = True,          # ★ 新增
    ) -> None:
        """
        channel 协议：多片 → 每片单独 POST 发送。

        ★ 本地浏览器模式（BROWSER_BACKEND=local）：
          不走 BRIGE_URL POST，改为往 stdout 写 NDJSON 事件，
          由父进程（cowork-agent）通过子进程 stdout 读取并转发给前端。

        Args:
            builder:   MessageBuilder 实例
            status:    消息状态
            new_group: 是否开启新分组。
                       True  → 独立卡片（默认，登录卡 / 最终结果卡）
                       False → 追加到当前分组（执行过程卡 / 风险提示卡）
        """
        # ★ 本地浏览器模式：转发到 stdout，不走 POST
        try:
            from executor.local_event_sink import is_local_mode, emit_card
            if is_local_mode():
                emit_card(builder, status=status, new_group=new_group)
                return
        except Exception as exc:
            logger.debug(
                f"[AgentSender] local_event_sink dispatch 失败（fallback POST）: {exc}"
            )

        part_bodies = builder.build_parts()
        if self.com_context.user_id == "":
            logger.error(f"INVALID USER_ID  , GET RUN_ID AS : [{os.getenv("OPENCLAW_RUN_ID") , "" }] ")
            return

        for i, body in enumerate(part_bodies):
            pay_load={}
            try:
                part_status = status if i == len(part_bodies) - 1 else "processing"

                message = {
                    "role": "user",
                    "mime_type": "llm_info",
                    "status": part_status,
                    **body,
                }

                pay_load = {
                    "type": "claw_agent_process_event",
                    "env": "asyc_pre_env",
                    "traceId": self.com_context.trace_id,
                    "timestamp": int(time.time() * 1000),
                    "err_code": 0,
                    "err_msg": "",
                    "communication": {
                        "reqid": self.com_context.req_id,
                        "resid": 0,
                        "sessionid": self.com_context.session_id,
                        "run_id": self.com_context.session_key,
                        "uid": self.com_context.uid,
                        "user_info": {
                            "utdid": "",
                            "user_id": self.com_context.user_id,
                        }
                    },
                    "biz_params": {
                        "push_strategy": "current"
                    },
                    "data": {
                        "messages": [message],
                    }
                }

                result_data = {
                    "to": self.com_context.user_id,
                    "toType": "USER",
                    "from": self.com_context.agent_id,
                    "fromType": "AGENT",
                    "newGroup": new_group,   # ★ 新增
                    "deliverType": "MQ",
                    "deliverParams": {"biz_type": "MSG_PUSH"},
                    "payload": pay_load,
                }

                headers = {"Content-Type": "application/json"}
                response = requests.post(
                    self.base_url, json=result_data, headers=headers, timeout=10
                )
                logger.info(
                    f"POST DONE part={i + 1}/{len(part_bodies)} "
                    f"new_group={new_group} "
                    f"| Code: {response.status_code} "
                    f"| TEXT: {response.text}"
                )
            except Exception as e:
                logger.info(
                    f"POST part={i + 1}/{len(part_bodies)} "
                    # f"发送过程卡异常 不影响任务执行: {e}"
                    f"发送过程卡异常 不影响任务执行: {e},data:{json.dumps(pay_load,ensure_ascii=False)}"
                )


    # ── execution_card 专用（保留兼容，实际已不走此路径）────────────────────

    def send_execution_card_payload(self, pay_load: dict) -> None:
        """
        已废弃：execution_card 数据现在统一由 _print_result 输出。
        保留此方法避免调用方报错，但不做任何操作。
        """
        logger.debug(
            "[AgentSender] send_execution_card_payload called "
            "(no-op, handled by _print_result)"
        )


class AlertCardSender:
    STATUS_PROCESSING   = "processing"
    STATUS_COMPLETE     = "complete"
    STATUS_QUESTIONING  = "questioning"
    STATUS_AUTHORIZING  = "authorizing"

    def __init__(self, channel_url: str = "http://127.0.0.1:18811/send"):
        self._channel_url = channel_url
        self._com = COMMUNICATION_CONTEXT()
        get_communication_context(self._com)

    def _build_payload(
        self,
        title: str,
        subtitle: str,
        task_status: str,
    ) -> dict:
        return {
            "type": "claw_agent_clarify_event",
            "env": "asyc_pre_env",

            "traceId": self._com.trace_id,
            "journeyc_span_id": "",
            "timestamp": int(time.time() * 1000),

            "err_code": 0,
            "err_msg": "",

            "communication": {
                "reqid":     self._com.req_id,
                "resid":     0,
                "sessionid": self._com.session_id,
                "topic_id":  "",
                "run_id":    self._com.session_key,
                "uid":       self._com.uid,
                "user_info": {
                    "utdid":   self._com.utdid,
                    "user_id": self._com.user_id,
                },
            },

            "biz_params": {
                "push_strategy": "current",
            },

            "data": {
                "extra_info": {
                    "prod_id": "tongyi",
                    "task_info": {
                        "title":       title,
                        "subtitle":    subtitle,
                        "run_id":      self._com.session_key,  # 与其他地方保持一致
                        "task_status": task_status,
                        "task_type":   "claw",
                        "task_scene":  "ef",
                    },
                },
                "messages": [],
            },
        }

    def _build_envelope(self, payload: dict) -> dict:
        return {
            "to":       self._com.user_id,
            "toType":   "USER",
            "from":     self._com.agent_id,
            "fromType": "AGENT",
            "id":       str(uuid.uuid4()),
            "msg_id":   str(uuid.uuid4()),
            "sessionId": self._com.session_id,
            "userId":    self._com.user_id,
            "utdId":     self._com.utdid,
            "reqId":     self._com.req_id,
            "deliverType": "MQ",
            "deliverParams": {
                "biz_type": "MSG_PUSH",
            },
            "payload": payload,
        }

    def send(
        self,
        title: str,
        subtitle: str = "",
        task_status: str = STATUS_PROCESSING,
        timeout: float = 10.0,
    ) -> bool:
        # ★ 本地浏览器模式：转发到 stdout，不走 channel POST
        try:
            from executor.local_event_sink import is_local_mode, emit_alert
            if is_local_mode():
                emit_alert(title, subtitle, task_status)
                return True
        except Exception as exc:
            logger.debug(
                f"[AlertCard] local_event_sink dispatch 失败（fallback POST）: {exc}"
            )

        try:
            payload  = self._build_payload(title, subtitle, task_status)
            envelope = self._build_envelope(payload)

            resp = requests.post(
                self._channel_url,
                json=envelope,
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            )
            resp.raise_for_status()

            result = resp.json()
            if result.get("code") == 0:
                logger.info(f"[AlertCard] 发送成功 title={title!r} , result:{result}")
                return True
            else:
                logger.warning(
                    f"[AlertCard] channel 返回错误: {result.get('msg', 'unknown')}"
                )
                return False

        except Exception as e:
            logger.warning(f"[AlertCard] 发送失败（已忽略）: {e}")
            return False

    def send_async(
        self,
        title: str,
        subtitle: str = "",
        task_status: str = STATUS_PROCESSING,
    ) -> None:
        import threading
        threading.Thread(
            target=self.send,
            args=(title, subtitle, task_status),
            daemon=True,
        ).start()


# ── 模块级便捷函数 ────────────────────────────────────────────────────────────

_default_alert_sender: Optional["AlertCardSender"] = None


def _get_alert_sender() -> "AlertCardSender":
    global _default_alert_sender
    if _default_alert_sender is None:
        _default_alert_sender = AlertCardSender()
    return _default_alert_sender


def send_alert_card(
    title: str,
    subtitle: str = "",
    task_status: str = AlertCardSender.STATUS_PROCESSING,
    async_mode: bool = False,
) -> None:
    """
    发送提醒卡。

    Args:
        title:       主标题
        subtitle:    子标题
        task_status: 任务状态，取 AlertCardSender.STATUS_* 常量
        async_mode:  True=daemon 线程异步发送（默认），False=同步阻塞

    用法：
        from utils.updata_message import send_alert_card, AlertCardSender

        send_alert_card("浏览器任务执行中", "正在搜索商品...")
        send_alert_card("任务完成", task_status=AlertCardSender.STATUS_COMPLETE)
    """
    sender = _get_alert_sender()
    if async_mode:
        sender.send_async(title, subtitle, task_status)
    else:
        sender.send(title, subtitle, task_status)



