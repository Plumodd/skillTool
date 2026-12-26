# scripts/executor/risk_result.py
"""
RiskResultHandler

根据 MsgRiskWarning 构建风险提示 MessageBuilder。
blocking=True  → 风险卡片（含确认/换种方式按钮，走普通 ra_doc_list 文本+按钮）
blocking=False → 非阻断提示卡片，使用 ra_doc_list + tool_call_step 样式
"""

import json
from urllib.parse import quote
from typing import TYPE_CHECKING

from utils.logging_setup import get_logger
from utils.updata_message import MessageBuilder, MessageComponent

if TYPE_CHECKING:
    from executor.protocol import MsgRiskWarning

logger = get_logger("risk_result")


def _build_confirm_schema(query: str) -> str:
    params = {
        "query": query,
        "query_info": {"direct_send": "true"},
    }
    encoded = quote(json.dumps(params, ensure_ascii=False))
    return (
        f"http://u.qianwen.com"
        f"?qk_biz=ai_qwen&qk_module=home&qk_params={encoded}"
    )


def _build_cancel_schema() -> str:
    params = {
        "query": "换种方式执行",
        "query_info": {"direct_send": "true"},
    }
    encoded = quote(json.dumps(params, ensure_ascii=False))
    return (
        f"http://u.qianwen.com"
        f"?qk_biz=ai_qwen&qk_module=home&qk_params={encoded}"
    )


class _RiskStepComponent(MessageComponent):
    """
    非阻断风险提示的新协议组件。

    Wire 格式（get_meta_data_block 返回完整 ra_doc，is_raw_ra_doc=True）：
        {
            "type": "ra_pass",
            "is_valid": true,
            "data": {
                "type": "tool_call_step",
                "source_seq": "risk_{site_id}",
                "content": {
                    "style": "plain",
                    "header_markdown": "⚠️ {risk_hint}"
                }
            }
        }

    content 占位符：{{Agent_RaPassCard(risk_{site_id})}}
    """

    def __init__(self, risk_hint: str, site_id: str):
        # 不调用父类 __init__，手动设置 source_seq 和 placeholder
        self.source_seq = f"risk_{site_id}"
        self.placeholder = f"{{{{Agent_RaPassCard({self.source_seq})}}}}"
        self._content_obj = {
            "style": "plain",
            "header_markdown": f"⚠️ {risk_hint}",
        }

    def get_meta_data_block(self) -> dict:
        return {
            "type": "ra_pass",
            "is_valid": True,
            "data": {
                "type": "tool_call_step",
                "source_seq": self.source_seq,
                "content": self._content_obj,   # ← 直接对象，非字符串
            },
        }

    def need_ra_doc(self) -> bool:
        return True

    def is_raw_ra_doc(self) -> bool:
        # 已是完整 ra_doc 结构，_build_part_body 直接放入 ra_doc_list
        return True

    def is_tool_call_step(self) -> bool:
        # 不走 multi_load 路径
        return False

    def get_content_placeholder(self) -> str:
        return self.placeholder


class RiskResultHandler:

    @staticmethod
    def build(msg: "MsgRiskWarning", task: str) -> MessageBuilder:
        if msg.blocking:
            return RiskResultHandler._build_blocking(msg, task)
        else:
            return RiskResultHandler._build_non_blocking(msg)

    @staticmethod
    def _build_blocking(msg: "MsgRiskWarning", task: str) -> MessageBuilder:
        """操作类：普通文本卡片 + 确认/取消按钮（保持原有样式）"""
        confirm_query = "我已确认风险，继续执行"

        builder = MessageBuilder()
        builder.add_text(msg.risk_hint)
        builder.add_text("\n\n")
        builder.add_inline_action(
            text="我已确认风险，继续执行",
            schema=_build_confirm_schema(confirm_query),
            icon_type="reply",
            consumable=False,
            display_scope="consume_once",
        )
        builder.add_text(" ")
        builder.add_inline_action(
            text="换种方式执行",
            schema=_build_cancel_schema(),
            icon_type="reply",
            consumable=False,
            display_scope="consume_once",
        )
        return builder

    @staticmethod
    def _build_non_blocking(msg: "MsgRiskWarning") -> MessageBuilder:
        """
        信息获取类：使用 ra_doc_list + tool_call_step 样式。
        content 占位符：{{Agent_RaPassCard(risk_{site_id})}}
        """
        builder = MessageBuilder()
        builder._items.append(_RiskStepComponent(
            risk_hint=msg.risk_hint,
            site_id=msg.site_id or "unknown",
        ))
        return builder
