# step_reporter.py
"""
执行步骤上报模块

将执行步骤列表以 plain 风格的 tool_call_step 卡片，
通过 send_through_channel 上报给客户端。

用法：
    from app.services.browser.step_reporter import report_steps

    report_steps(
        task_id="task_abc123",
        steps=["搜索'测试测试测试'", "撰写 xx研究报告", "提取结果前10条"],
    )
"""
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

import requests

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  通信上下文
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class CommunicationContext:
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


def _load_communication_context() -> CommunicationContext:
    ctx = CommunicationContext()
    ctx.run_id     = os.environ.get("OPENCLAW_RUN_ID", "")
    ctx.session_key = os.environ.get("OPENCLAW_SESSION_KEY", "")
    ctx.agent_id   = os.environ.get("OPENCLAW_AGENT_ID", "")

    if ctx.run_id:
        from utils.paths import get_var_dir
        file_path = str(get_var_dir() / "run-context" / ctx.run_id)
    else:
        file_path = ""
    if ctx.run_id and os.path.exists(file_path):
        try:
            with open(file_path, encoding="utf-8") as f:
                frame = json.load(f)
            ctx.trace_id = frame.get("traceId", "")
            comm = frame.get("payload", {}).get("communication", {})
            ctx.req_id     = comm.get("reqid", "")
            ctx.session_id = comm.get("sessionid", "")
            ctx.query      = comm.get("query", "")
            ctx.uid        = comm.get("uid", "")
            ctx.user_id    = comm.get("user_info", {}).get("user_id", "")
            ctx.utdid      = comm.get("user_info", {}).get("utdid", "")
        except Exception as e:
            logger.error(f"[CommunicationContext] 读取失败: {e}")
    return ctx


# ══════════════════════════════════════════════════════════════════════════════
#  消息组件
# ══════════════════════════════════════════════════════════════════════════════

class ToolCallStepComponent:
    """
    单个 tool_call_step ra_doc 元素（style=plain）。

    wire 格式（放入 ra_doc_list）：
        {
            "type": "ra_pass",
            "is_valid": true,
            "data": {
                "type": "tool_call_step",
                "source_seq": "sr_xxxx_0",
                "content": {"style": "plain", "header_markdown": "- 步骤"}
            }
        }
    """

    def __init__(self, source_seq: str, header_markdown: str):
        self.source_seq = source_seq
        self.placeholder = f"{{{{Agent_RaPassCard({source_seq})}}}}"
        self._header_markdown = header_markdown

    def to_ra_doc(self) -> dict:
        return {
            "type": "ra_pass",
            "is_valid": True,
            "data": {
                "type": "tool_call_step",
                "source_seq": self.source_seq,
                "content": {
                    "style": "plain",
                    "header_markdown": self._header_markdown,
                },
            },
        }


# ══════════════════════════════════════════════════════════════════════════════
#  消息构建
# ══════════════════════════════════════════════════════════════════════════════

def build_part(components: List[ToolCallStepComponent]) -> dict:
    """将组件列表构建为单个 part body。"""
    content = "".join(c.placeholder for c in components)
    ra_doc_list = [c.to_ra_doc() for c in components]
    return {
        "content": content,
        "meta_data": {"ra_doc_list": ra_doc_list},
    }


# ══════════════════════════════════════════════════════════════════════════════
#  发送器
# ══════════════════════════════════════════════════════════════════════════════

class ChannelSender:
    BASE_URL = "http://127.0.0.1:18811/send"

    def __init__(self):
        self._ctx = _load_communication_context()

    def send(self, part_body: dict, status: str = "processing", new_group: bool = False) -> None:
        message = {"role": "user", "mime_type": "llm_info", "status": status, **part_body}
        ctx = self._ctx
        payload = {
            "type": "claw_agent_process_event",
            "env": "asyc_pre_env",
            "traceId": ctx.trace_id,
            "timestamp": int(time.time() * 1000),
            "err_code": 0,
            "err_msg": "",
            "communication": {
                "reqid": ctx.req_id,
                "resid": 0,
                "sessionid": ctx.session_id,
                "run_id": ctx.session_key,
                "uid": ctx.uid,
                "user_info": {"utdid": ctx.utdid, "user_id": ctx.user_id},
            },
            "biz_params": {"push_strategy": "current"},
            "data": {"messages": [message]},
        }
        result_data = {
            "to": ctx.user_id,
            "toType": "USER",
            "from": ctx.agent_id,
            "fromType": "AGENT",
            "newGroup": new_group,
            "deliverType": "MQ",
            "deliverParams": {"biz_type": "MSG_PUSH"},
            "payload": payload,
        }
        try:
            resp = requests.post(self.BASE_URL, json=result_data,
                                 headers={"Content-Type": "application/json"}, timeout=10)
            logger.info(f"[ChannelSender] {resp.status_code} {resp.text}")
        except Exception as e:
            logger.warning(f"[ChannelSender] 发送异常（已忽略）: {e},data:{json.dumps(result_data)}")


_sender = ChannelSender()


# ══════════════════════════════════════════════════════════════════════════════
#  主入口
# ══════════════════════════════════════════════════════════════════════════════

def report_steps(
    steps: List[str],
    task_id: str="",
    status: str = "processing",
    new_group: bool = False,
) -> None:
    """
    将执行步骤列表以 plain 风格卡片通过 channel 上报。

    Args:
        task_id:   任务 ID，用于生成唯一 source_seq
        steps:     步骤描述列表
        status:    消息状态，默认 "processing"
        new_group: 是否开启新分组，默认 False
    """
    task_id= task_id if task_id else uuid.uuid1().hex
    valid_steps = [s.strip() for s in steps if s.strip()]
    if not valid_steps:
        logger.debug("[StepReporter] 步骤为空，跳过上报")
        return

    id_prefix = (task_id or "default")[:8]
    components = [
        ToolCallStepComponent(
            source_seq=f"sr_{id_prefix}_{i}",
            header_markdown=step if step.startswith("- ") else f"- {step}",
        )
        for i, step in enumerate(valid_steps)
    ]

    part = build_part(components)
    try:
        _sender.send(part, status=status, new_group=new_group)
        logger.info(f"[StepReporter] 上报成功 task_id={task_id} steps={len(valid_steps)}")
    except Exception as e:
        logger.warning(f"[StepReporter] 上报异常（已忽略）task_id={task_id} error={e}")


# ══════════════════════════════════════════════════════════════════════════════
#  测试
# ══════════════════════════════════════════════════════════════════════════════

def _test() -> None:
    logging.basicConfig(level=logging.DEBUG,
                        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

    print("\n" + "=" * 60)
    print("  step_reporter 测试")
    print("=" * 60)

    # ── Test 1：空步骤跳过 ────────────────────────────────────────────────────
    print("\n[Test 1] 空步骤跳过")
    report_steps([])
    report_steps(["", "   "])
    print("  ✓ 无异常即通过")

    # ── Test 2：payload 结构验证 ──────────────────────────────────────────────
    print("\n[Test 2] payload 结构验证")

    test_steps = [
        "搜索'测试测试测试'",
        "- 已有前缀的步骤",
        "  撰写 xx研究报告  ",
        "提取搜索结果前10条",
    ]
    valid = [s.strip() for s in test_steps if s.strip()]
    id_prefix = "task1234"[:8]

    components = [
        ToolCallStepComponent(
            source_seq=f"sr_{id_prefix}_{i}",
            header_markdown=step if step.startswith("- ") else f"- {step}",
        )
        for i, step in enumerate(valid)
    ]
    part = build_part(components)

    content_str  = part["content"]
    ra_doc_list  = part["meta_data"]["ra_doc_list"]

    assert len(ra_doc_list) == len(valid), "ra_doc_list 数量应与有效步骤一致"
    assert "Agent_RaPassCard" in content_str, "content 应包含占位符"

    for i, ra_doc in enumerate(ra_doc_list):
        assert ra_doc["type"] == "ra_pass"
        assert ra_doc["is_valid"] is True
        data = ra_doc["data"]
        assert data["type"] == "tool_call_step"
        assert data["source_seq"] == f"sr_{id_prefix}_{i}"
        c = data["content"]
        assert isinstance(c, dict)
        assert c["style"] == "plain"
        assert c["header_markdown"].startswith("- ")
        assert "inline_spans" not in c
        print(f"  ra_doc[{i}] ✓  header: {c['header_markdown']}")

    print(f"\n  content 占位符: {content_str}")
    print("\n  完整 wire JSON:")
    print(json.dumps(part, ensure_ascii=False, indent=2))

    # ── Test 3：真实发送 ──────────────────────────────────────────────────────
    print("\n[Test 3] 真实发送（需 http://127.0.0.1:18811/send 可用）")
    report_steps(
        steps=["搜索'测试测试测试'", "撰写 xx研究报告", "提取搜索结果前10条"],
    )
    print("  发送完成（查看日志确认结果）")

    print("\n" + "=" * 60)
    print("  测试完成 ✓")
    print("=" * 60)


if __name__ == "__main__":
    _test()
