# update_message.py
import os
import json
import time
import requests
import uuid
from typing import List, Optional, Dict, Any, Union
from abc import ABC, abstractmethod

from utils.logging_setup import get_logger

logger = get_logger("send_message")


# ==========================
# 1. 消息组件定义 (Components)
# ==========================

class MessageComponent(ABC):
    """
    消息片段基类
    所有添加到消息中的元素（文本、图片、链接）都继承自此类
    """

    def __init__(self):
        # 每个组件生成唯一的 source_seq，用于关联 content 中的占位符
        self.source_seq = f"comp_{uuid.uuid4().hex[:8]}"
        self.placeholder = f"[[{self.source_seq}]]"

    @abstractmethod
    def get_meta_data_block(self) -> Dict[str, Any]:
        """返回该组件在 meta_data.multi_load 中的具体结构"""
        pass

    @abstractmethod
    def get_content_placeholder(self) -> str:
        """返回在 content 字段中使用的占位符字符串"""
        return self.placeholder


class TextComponent(MessageComponent):
    """
    纯文本组件
    注意：通常文本直接拼接到主 content 中，但如果需要作为独立块处理，也可使用此类
    在此设计中，为了简化，我们假设 TextComponent 直接贡献字符串到主 content，
    或者如果它是混合流的一部分，它可能不需要 meta_data 块，除非有特殊样式。

    *优化策略*：为了统一处理，我们将简单的文本视为直接字符串，
    而将图片和内联动作视为需要 meta_data 注册的 "Rich Component"。
    """

    def __init__(self, text: str):
        super().__init__()
        self.text = text
        # 纯文本通常不需要 multi_load 注册，除非有特殊需求
        # 这里重写 placeholder 为空，表示它不占用 [[xxx]] 格式，而是直接插入文本
        self.placeholder = ""

    def get_meta_data_block(self) -> Optional[Dict[str, Any]]:
        return None  # 纯文本不产生 multi_load 块

    def get_content_placeholder(self) -> str:
        return self.text  # 直接返回文本内容


class ImageComponent(MessageComponent):
    """
    图片组件
    对应 mime_type: multi_load/iframe 中的 image_text_list 类型
    """

    def __init__(self,
                 image_url: str,
                 title: str = "",
                 description: str = "",
                 width: int = 0,
                 height: int = 0,
                 label_type: str = "image_size/title",  # image_size/title, none, etc.
                 loading_type: str = "correct",
                 refer_id: str = None):
        super().__init__()
        self.image_url = image_url
        self.title = title
        self.description = description
        self.width = width
        self.height = height
        self.label_type = label_type
        self.loading_type = loading_type
        # 如果没有提供 refer_id，使用 source_seq
        self.refer_id = refer_id if refer_id else self.source_seq

    def get_meta_data_block(self) -> Dict[str, Any]:
        ...
    def get_content_placeholder(self) -> str:
        return self.placeholder


class InlineActionComponent(MessageComponent):
    """
    内联动作/超链接组件
    对应 type: inline_action_reply
    """

    def __init__(self,
                 text: str,
                 schema: str,
                 icon_type: str = "reply",
                 consumable: bool = False,
                 display_scope: str = "latest_only"):
        super().__init__()
        self.text = text
        self.schema = schema
        self.icon_type = icon_type
        self.consumable = consumable
        self.display_scope = display_scope

    def get_meta_data_block(self) -> Dict[str, Any]:
        ...
    def get_content_placeholder(self) -> str:
        return self.placeholder


# ==========================
# 2. 消息构建器 (Builder)
# ==========================

class MessageBuilder:
    """
    负责组装最终发送给 API 的消息结构
    """

    def __init__(self):
        self.components: List[MessageComponent] = []
        self.meta_loads: List[Dict[str, Any]] = []

    def add_text(self, text: str) -> 'MessageBuilder':
        """添加纯文本"""
        comp = TextComponent(text)
        self.components.append(comp)
        return self

    def add_image(self, **kwargs) -> 'MessageBuilder':
        """添加图片"""
        comp = ImageComponent(**kwargs)
        self.components.append(comp)
        self.meta_loads.append(comp.get_meta_data_block())
        return self

    def add_inline_action(self, **kwargs) -> 'MessageBuilder':
        """添加内联动作/链接"""
        comp = InlineActionComponent(**kwargs)
        self.components.append(comp)
        self.meta_loads.append(comp.get_meta_data_block())
        return self

    def build_payload_body(self, status: str = "complete") -> Dict[str, Any]:
        """
        构建 data.messages 中的单个 message 对象
        """
        # 1. 组装 content 字符串
        ...

# ==========================
# 3. 辅助函数 (保留原有逻辑)
# ==========================

def get_communication_context():
    """
    从环境变量和临时文件中获取 run_id, req_id, session_id
    """
    ...

def get_user_id():
    """
    获取用户ID
    """
    ...



# ==========================
# 4. 发送器类 (Sender Class)
# ==========================

class AgentSender:
    """
    负责构建完整 Payload 并发送 HTTP 请求
    """

    def __init__(self):
        self.base_url = os.getenv("BRIGE_URL", "")  # 注意：原代码变量名是 BRIGE_URL，疑似 typo，保持兼容
        if not self.base_url:
            logger.warning("Environment variable BRIGE_URL is not set.")

        # 预加载上下文信息
        self.run_id, self.req_id, self.session_id = get_communication_context()
        self.user_id = get_user_id()
        self.trace_id = f"trace_{uuid.uuid4().hex[:12]}"

    def send(self, builder: MessageBuilder, status: str = "complete"):
        """
        发送消息
        :param builder: MessageBuilder 实例
        :param status: 消息状态 processing 或 complete
        """
        try:
            # 1. 构建内部 message 结构
            message_body = builder.build_payload_body(status=status)

            # 2. 构建完整的 Payload (claw_agent_result_event)
            pay_load = ...

            # 3. 构建最外层包装 (Result Data)
            result_data = ...

            # 4. 发送请求
            headers = {"Content-Type": "application/json"}
            response = requests.post(self.base_url, json=result_data, headers=headers, timeout=10)

            logger.info(f"POST DONE | Code: {response.status_code} | URL: {self.base_url}|pay_load")
            if response.status_code != 200:
                logger.error(f"Response Content: {response.text}")

            return response

        except Exception as e:
            import traceback
            logger.error(f"Send message failed: {traceback.format_exc()}")
            raise e


# ==========================
# 5. 使用示例 / 测试入口
# ==========================

def send_rich_message_example():
    """
    演示如何发送图文混排 + 内联链接的消息
    """
    # 1. 创建发送器
    sender = AgentSender()

    # 2. 创建构建器
    builder = MessageBuilder()

    # 3. 添加内容
    # 3.1 添加一段引导文本
    builder.add_text("您好，这是为您查询到的北京天安门图片：\n\n")

    # 3.2 添加图片
    builder.add_image(
        image_url="https://example.com/tiananmen.jpg",
        title="北京 天安门广场",
        width=1920,
        height=984,
        label_type="title"
    )

    # 3.3 添加后续文本
    builder.add_text("\n如果您需要更多信息，可以点击下面的链接：\n")

    # 3.4 添加内联动作（快捷回复/链接）
    builder.add_inline_action(
        text="查看详细介绍",
        schema="quark://browser/open?url=https://baike.baidu.com/item/天安门",
        icon_type="link"
    )

    builder.add_text(" ")  # 加个空格防止粘连

    builder.add_inline_action(
        text="再来一张",
        schema="quark://chat/send?text=再来一张天安门图片",
        icon_type="reply"
    )

    # 4. 执行发送
    try:
        sender.send(builder, status="complete")
    except Exception as e:
        logger.error(f"Example failed: {e}")


# update_messge.py包含 敏感信息,  请参考 本代码为退化版本实现