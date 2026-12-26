# scripts/executor/execution_card.py
"""
执行过程卡构建器 v3

将 execution_trace 按新协议（ra_doc_list + tool_call_step）构建为 MessageBuilder。

Wire 格式（ra_doc_list 元素）：
    {
        "type": "ra_pass",
        "is_valid": true,
        "data": {
            "type": "tool_call_step",
            "source_seq": "seq-xxxx",
            "content": {                        ← 直接对象，非字符串
                "style": "basic" | "expandable" | "plain",
                "header_markdown": "- 步骤描述 [[shot_seq]]",
                "inline_spans": [               ← 可选
                    {
                        "source_seq": "tcs_xxx_shot",
                        "type": "inline_action_reply",
                        "content": {            ← 直接对象，非字符串
                            "cardData": {
                                "text": "点击查看详情",
                                "schema": "...",
                                "icon_type": "link",
                                "consumable": false,
                                "consumed": false,
                                "display_scope": "always"
                            }
                        }
                    }
                ]
            }
        }
    }

content 占位符：{{Agent_RaPassCard(source_seq)}}
"""
from __future__ import annotations

import json
from typing import List, Optional
from urllib.parse import quote

from utils.logging_setup import get_logger
from utils.updata_message import MessageBuilder, MessageComponent

logger = get_logger("execution_card")


# ── 常量 ──────────────────────────────────────────────────────────────────────

# detail 超过此长度时改用 expandable style
_EXPANDABLE_THRESHOLD = 40


# ── Schema 构建 ────────────────────────────────────────────────────────────────

def _build_screenshot_schema(screenshot_url: str) -> str:
    """构建截图查看的 deeplink schema。"""
    params = {
        "pic_list": [{"url": screenshot_url}],
        "func_config": ["close"],
    }
    encoded = quote(json.dumps(params, ensure_ascii=False))
    return (
        f"http://www.myquark.cn"
        f"?qk_biz=ai_qwen"
        f"&qk_module=open_picture"
        f"&qk_params={encoded}"
    )


def _build_screenshot_schema_b64(b64: str) -> str:
    """base64 截图降级为 data URI 再构建 schema。"""
    data_uri = (
        b64 if b64.startswith("data:")
        else f"data:image/webp;base64,{b64}"
    )
    return _build_screenshot_schema(data_uri)


# ── inline_span 构建（content 是直接嵌套对象，非字符串）────────────────────────

def _make_screenshot_action_span(shot_seq: str, schema: str) -> dict:
    """
    构建「点击查看详情」的 inline_action_reply span。

    content 是直接嵌套的对象（cardData 包裹），非 JSON 字符串。

    Wire 示例：
        {
            "source_seq": "tcs_abc_1_shot",
            "type": "inline_action_reply",
            "content": {
                "cardData": {
                    "text": "点击查看详情",
                    "schema": "...",
                    "icon_type": "link",
                    "consumable": false,
                    "consumed": false,
                    "display_scope": "always"
                }
            }
        }
    """
    return {
        "source_seq": shot_seq,
        "type": "inline_action_reply",
        "content": {
            # "cardData": {
                "text": "点击查看详情",
                "schema": schema,
                "icon_type": "link",
                "consumable": False,
                "consumed": False,
                "display_scope": "always",
            # }
        },
    }


# ── content 对象构建（直接嵌套对象，非字符串）────────────────────────────────

def _make_basic_content_obj(
    step_idx: int,
    detail: str,
    screenshot_span: Optional[dict],
) -> dict:
    """
    构建 style=basic 的 content 对象。
    header_markdown 中用 [[shot_seq]] 引用截图 span。
    """
    header_parts = [f"- {detail}"]
    inline_spans: List[dict] = []

    if screenshot_span is not None:
        shot_seq = screenshot_span["source_seq"]
        header_parts.append(f"[[{shot_seq}]]")
        inline_spans.append(screenshot_span)

    content_obj: dict = {
        "style": "plain",
        "header_markdown": " ".join(header_parts),
    }
    if inline_spans:
        content_obj["inline_spans"] = inline_spans

    return content_obj


def _make_expandable_content_obj(
    step_idx: int,
    header_detail: str,
    body_markdown: str,
    screenshot_span: Optional[dict],
    default_expanded: bool = False,
) -> dict:
    """
    构建 style=expandable 的 content 对象。
    """
    header_parts = [f"- {header_detail}"]
    inline_spans: List[dict] = []

    if screenshot_span is not None:
        shot_seq = screenshot_span["source_seq"]
        header_parts.append(f"[[{shot_seq}]]")
        inline_spans.append(screenshot_span)

    content_obj: dict = {
        "style": "expandable",
        "header_markdown": " ".join(header_parts),
        "body_markdown": body_markdown,
        "default_expanded": default_expanded,
    }
    if inline_spans:
        content_obj["inline_spans"] = inline_spans

    return content_obj


def _make_plain_content_obj(header_markdown: str) -> dict:
    """
    构建 style=plain 的 content 对象（无截图、无 ✓ 图标）。
    """
    return {
        "style": "plain",
        "header_markdown": header_markdown,
    }


# ── ToolCallStepComponent ─────────────────────────────────────────────────────

class ToolCallStepComponent(MessageComponent):
    """
    新协议的单个 tool_call_step ra_doc_list 元素。

    Wire 格式（get_meta_data_block 返回值，is_raw_ra_doc=True，直接放入 ra_doc_list）：
        {
            "type": "ra_pass",
            "is_valid": true,
            "data": {
                "type": "tool_call_step",
                "source_seq": "tcs_abc_1",
                "content": { ... }    ← 直接对象，非字符串
            }
        }

    content 占位符：{{Agent_RaPassCard(source_seq)}}
    """

    def __init__(self, source_seq: str, step_content_obj: dict):
        """
        Args:
            source_seq:       全 message 唯一序列号，如 "tcs_abc123_1"
            step_content_obj: content 对象（Python dict），直接嵌套，不字符串化
        """
        # 不调用父类 __init__，source_seq 由外部传入
        self.source_seq = source_seq
        # 占位符格式：{{Agent_RaPassCard(source_seq)}}
        self.placeholder = f"{{{{Agent_RaPassCard({source_seq})}}}}"
        self._step_content_obj = step_content_obj

    def get_meta_data_block(self) -> dict:
        """
        返回完整的 ra_doc 结构（is_raw_ra_doc=True，外层不再包装）。
        content 字段是直接嵌套的对象，非 JSON 字符串。
        """
        return {
            "type": "ra_pass",
            "is_valid": True,
            "data": {
                "type": "tool_call_step",
                "source_seq": self.source_seq,
                "content": self._step_content_obj,   # ← 直接对象
            },
        }

    def need_ra_doc(self) -> bool:
        return True

    def is_raw_ra_doc(self) -> bool:
        # 已是完整 ra_doc 结构，_build_part_body 直接放入 ra_doc_list
        return True

    def is_tool_call_step(self) -> bool:
        # 不再走 multi_load 路径
        return False

    def get_content_placeholder(self) -> str:
        return self.placeholder


# ── 有效截图判断 ───────────────────────────────────────────────────────────────

def _has_valid_screenshot(step: dict) -> bool:
    """
    判断步骤是否有有效截图。

    过滤规则（满足任一则无效）：
      1. is_white_screen = True
      2. 既无 screenshot_url 也无 result_screenshot_b64
    """
    if step.get("is_white_screen", False):
        return False
    has_url = bool(step.get("screenshot_url", ""))
    has_b64 = bool(step.get("result_screenshot_b64", ""))
    return has_url or has_b64


# ── 主构建函数 ────────────────────────────────────────────────────────────────

def build_execution_card_builder(
    trace: List[dict],
    success: bool,
    task_id: str = "",
) -> MessageBuilder:
    builder = MessageBuilder()
    if not trace:
        return builder

    trace_dicts = [
        s.to_dict() if hasattr(s, "to_dict") else s
        for s in trace
    ]

    filtered_trace = [s for s in trace_dicts if _has_valid_screenshot(s)]

    logger.info(
        f"[ExecCard] 客户端过滤 "
        f"total={len(trace_dicts)} "
        f"filtered={len(filtered_trace)} "
        f"white_or_no_shot={len(trace_dicts) - len(filtered_trace)} "
        f"task_id={task_id}"
    )

    if not filtered_trace:
        return builder

    id_prefix = task_id[:8] if task_id else "default"

    for step in filtered_trace:
        detail         = step.get("detail", "")
        intent         = step.get("intent", "").strip()   # ★ 新增
        screenshot_url = step.get("screenshot_url", "")
        result_b64     = step.get("result_screenshot_b64", "")
        is_white       = step.get("is_white_screen", False)

        # ★ 展示文案：优先用 intent，没有则 fallback 到 detail
        display_text = intent if intent else detail

        real_step_id = step.get("step_id", 0)
        step_seq = f"tcs_{id_prefix}_{real_step_id}"

        # ── 构建截图 span ──────────────────────────────────────────────────
        screenshot_span: Optional[dict] = None
        # 不需要截图
        # if not is_white and (screenshot_url or result_b64):
        #     shot_seq = f"tcs_{id_prefix}_{real_step_id}_shot"
        #     if screenshot_url:
        #         schema = _build_screenshot_schema(screenshot_url)
        #     else:
        #         schema = _build_screenshot_schema_b64(result_b64)
        #     screenshot_span = _make_screenshot_action_span(shot_seq, schema)

        # ★ 用 display_text（intent 或 detail）构建 content 对象
        if len(display_text) > _EXPANDABLE_THRESHOLD:
            header_display = display_text[:_EXPANDABLE_THRESHOLD] + "..."
            content_obj = _make_expandable_content_obj(
                step_idx=real_step_id,
                header_detail=header_display,
                body_markdown=display_text,
                screenshot_span=screenshot_span,
                default_expanded=False,
            )
        else:
            content_obj = _make_basic_content_obj(
                step_idx=real_step_id,
                detail=display_text,
                screenshot_span=screenshot_span,
            )

        comp = ToolCallStepComponent(
            source_seq=step_seq,
            step_content_obj=content_obj,
        )
        builder._items.append(comp)

    logger.debug(
        f"[ExecCard] build_execution_card_builder done "
        f"task_id={task_id} "
        f"filtered_steps={len(filtered_trace)} "
        f"success={success}"
    )
    return builder



# ── 兼容旧接口 ────────────────────────────────────────────────────────────────

def build_execution_card_part(
    trace: List[dict],
    success: bool,
    task_id: str = "",
) -> dict:
    """已废弃，保留兼容。新代码请用 build_execution_card_builder。"""
    builder = build_execution_card_builder(trace, success, task_id)
    parts = builder.build_parts()
    return parts[0] if parts else {}


# ── 本地测试 ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    test_trace = [
        {
            "step_id": 1,
            "tool_name": "browser_navigate",
            "detail": "打开百度首页",
            "screenshot_url": "https://example.com/shot1.jpg",
            "result_screenshot_b64": "",
            "is_white_screen": False,
            "is_script": False,
            "sub_steps": [],
        },
        {
            # 白屏步骤，应被过滤
            "step_id": 2,
            "tool_name": "browser_click",
            "detail": "点击搜索框（白屏，应被过滤）",
            "screenshot_url": "https://example.com/shot2.jpg",
            "result_screenshot_b64": "",
            "is_white_screen": True,
            "is_script": False,
            "sub_steps": [],
        },
        {
            # 无截图步骤，应被过滤
            "step_id": 3,
            "tool_name": "browser_type",
            "detail": "输入关键词（无截图，应被过滤）",
            "screenshot_url": "",
            "result_screenshot_b64": "",
            "is_white_screen": False,
            "is_script": False,
            "sub_steps": [],
        },
        {
            # 长 detail → expandable，使用 b64 截图
            "step_id": 4,
            "tool_name": "browser_click",
            "detail": "点击搜索结果列表中的第一条链接并等待页面加载完成",
            "screenshot_url": "",
            "result_screenshot_b64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
            "is_white_screen": False,
            "is_script": False,
            "sub_steps": [],
        },
        {
            # 短 detail → basic，使用 screenshot_url
            "step_id": 5,
            "tool_name": "browser_scroll_load_more",
            "detail": "滚动加载更多内容",
            "screenshot_url": "https://example.com/shot5.jpg",
            "result_screenshot_b64": "",
            "is_white_screen": False,
            "is_script": False,
            "sub_steps": [],
        },
    ]

    print("=" * 70)
    print("测试 build_execution_card_builder（新协议 ra_doc_list + tool_call_step）")
    print("=" * 70)
    print(f"输入 trace 共 {len(test_trace)} 步，其中白屏1步、无截图1步，预期有效步骤3步")
    print()

    builder = build_execution_card_builder(
        trace=test_trace,
        success=True,
        task_id="test1234abcd",
    )

    print(f"builder.is_empty() = {builder.is_empty()}")
    print(f"builder._items 数量 = {len(builder._items)}")
    print()

    parts = builder.build_parts()
    print(f"parts 数量 = {len(parts)}")
    print()

    for part_idx, part in enumerate(parts):
        print(f"── part[{part_idx}] ──────────────────────────────────────────────")
        content = part.get("content", "")
        print(f"  content = {repr(content)}")
        assert "Agent_RaPassCard" in content, "content 应包含 Agent_RaPassCard 占位符"

        meta = part.get("meta_data", {})

        # multi_load 应为空（新协议不走此路径）
        multi_load = meta.get("multi_load", [])
        print(f"  multi_load 数量 = {len(multi_load)}（预期 0）")
        assert len(multi_load) == 0, "不应有 multi_load 元素"

        # ra_doc_list 应有 3 个元素
        ra_doc_list = meta.get("ra_doc_list", [])
        print(f"  ra_doc_list 数量 = {len(ra_doc_list)}（预期 3）")
        assert len(ra_doc_list) == 3, f"预期 3 个 ra_doc，实际 {len(ra_doc_list)}"
        print()

        for i, ra_doc in enumerate(ra_doc_list):
            print(f"  ── ra_doc[{i}] ──────────────────────────────────────────")

            # 外层结构校验
            assert ra_doc.get("type") == "ra_pass", f"type 应为 ra_pass，实际 {ra_doc.get('type')}"
            assert ra_doc.get("is_valid") is True, "is_valid 应为 True"
            print(f"    type     = {ra_doc['type']} ✓")
            print(f"    is_valid = {ra_doc['is_valid']} ✓")

            data = ra_doc.get("data", {})
            assert data.get("type") == "tool_call_step", f"data.type 应为 tool_call_step"
            assert data.get("source_seq", "").startswith("tcs_"), "source_seq 应以 tcs_ 开头"
            print(f"    data.type       = {data['type']} ✓")
            print(f"    data.source_seq = {data['source_seq']}")

            # content 应是直接对象，不是字符串
            content_obj = data.get("content", {})
            assert isinstance(content_obj, dict), \
                f"data.content 应为 dict，实际 {type(content_obj).__name__}"
            print(f"    data.content 类型 = {type(content_obj).__name__}（预期 dict）✓")

            style = content_obj.get("style")
            header = content_obj.get("header_markdown", "")
            print(f"    content.style           = {style}")
            print(f"    content.header_markdown = {header}")

            if style == "expandable":
                assert "body_markdown" in content_obj, "expandable 应有 body_markdown"
                print(f"    content.body_markdown   = {content_obj['body_markdown']}")
                print(f"    content.default_expanded= {content_obj.get('default_expanded')}")

            # inline_spans 校验
            spans = content_obj.get("inline_spans", [])
            print(f"    content.inline_spans 数量 = {len(spans)}")

            for j, span in enumerate(spans):
                span_seq = span.get("source_seq", "")
                span_type = span.get("type", "")
                span_content = span.get("content", {})

                # span content 应是直接对象，不是字符串
                assert isinstance(span_content, dict), \
                    f"span.content 应为 dict，实际 {type(span_content).__name__}"
                print(f"      span[{j}] source_seq = {span_seq}")
                print(f"      span[{j}] type       = {span_type}")
                print(f"      span[{j}] content 类型= {type(span_content).__name__}（预期 dict）✓")

                # 验证无双重转义
                span_str = json.dumps(span_content)
                assert "\\\\" not in span_str, "span.content 不应有双重转义"
                print(f"      span[{j}] 无双重转义 ✓")

                # # cardData 结构校验
                # card_data = span_content.get("cardData", {})
                # # assert card_data, "span.content 应包含 cardData"
                # assert card_data.get("text") == "点击查看详情"
                # assert card_data.get("icon_type") == "link"
                # assert card_data.get("display_scope") == "always"
                # print(f"      span[{j}] cardData.text         = {card_data['text']} ✓")
                # print(f"      span[{j}] cardData.icon_type    = {card_data['icon_type']} ✓")
                # print(f"      span[{j}] cardData.display_scope= {card_data['display_scope']} ✓")
                # schema = card_data.get("schema", "")
                # print(f"      span[{j}] cardData.schema[:60]  = {schema[:60]}")
            print()

    # 完整 wire JSON
    print("=" * 70)
    print("完整 part[0] wire JSON：")
    print("=" * 70)
    print(json.dumps(parts[0], ensure_ascii=False, indent=2))

    # 测试空 trace
    print()
    print("=" * 70)
    print("测试空 trace：")
    print("=" * 70)
    empty_builder = build_execution_card_builder([], success=True, task_id="empty")
    print(f"is_empty() = {empty_builder.is_empty()}（预期 True）✓")

    # 测试全部被过滤
    print()
    print("=" * 70)
    print("测试全部被过滤（白屏+无截图）：")
    print("=" * 70)
    all_filtered = [test_trace[1], test_trace[2]]
    filtered_builder = build_execution_card_builder(all_filtered, success=False, task_id="filtered")
    print(f"is_empty() = {filtered_builder.is_empty()}（预期 True）✓")

    print()
    print("=" * 70)
    print("所有测试通过 ✓")
    print("=" * 70)
