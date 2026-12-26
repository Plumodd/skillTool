# scripts/executor/progress_card.py
"""
执行过程卡片上报。
在工具调用完成后，从 tool_result 中提取 base64 截图（needScreenshot=True 时自带），
上报"正在操作 xxx（detail）[查看详情]"卡片。
失败全部静默，不影响主流程。
"""

import json
import re
import threading
from urllib.parse import urlparse, quote
from typing import Optional

from utils.logging_setup import get_logger
from utils.updata_message import AgentSender, MessageBuilder

logger = get_logger(__name__)

# 不触发卡片的工具
SKIP_TOOLS = {
    "browser_take_screenshot",
    "browser_tab_list",
    "browser_resouce_sniff",
}

_SITE_MAP = {
    "jd.com": "京东", "taobao.com": "淘宝", "tmall.com": "天猫",
    "baidu.com": "百度", "weibo.com": "微博", "zhihu.com": "知乎",
    "douyin.com": "抖音", "xiaohongshu.com": "小红书",
    "bilibili.com": "B站", "qq.com": "腾讯", "163.com": "网易",
    "alipay.com": "支付宝", "google.com": "谷歌", "bing.com": "必应",
}

_MARKERS = [
    "### Ran QuarkUse code",
    "### Open tabs",
    "### Page state",
]


def _resolve_site(url: str) -> str:
    try:
        hostname = urlparse(url).hostname or ""
        for domain, name in _SITE_MAP.items():
            if domain in hostname:
                return name
        parts = hostname.split(".")
        return parts[-2] if len(parts) >= 2 else hostname
    except Exception:
        return "网页"


def _resolve_detail(tool_name: str, tool_args: dict) -> str:
    try:
        m = {
            "browser_navigate":         lambda a: f"打开 {a.get('url', '')[:50]}",
            "browser_navigate_back":    lambda _: "返回上一页",
            "browser_navigate_forward": lambda _: "前进下一页",
            "browser_click":            lambda a: f"点击 {a.get('element', a.get('selector', ''))[:30]}",
            "browser_type":             lambda a: f"输入：{a.get('text', '')[:20]}",
            "browser_press_key":        lambda a: f"按键 {a.get('key', '')}",
            "browser_select_option":    lambda a: f"选择：{a.get('value', '')[:20]}",
            "browser_hover":            lambda a: f"悬停 {a.get('element', '')[:30]}",
            "browser_drag":             lambda _: "拖拽元素",
            "browser_scroll_load_more": lambda _: "滚动加载",
            "browser_evaluate":         lambda _: "执行脚本",
            "browser_tab_new":          lambda a: f"新标签页 {a.get('url', '')[:30]}",
            "browser_tab_select":       lambda _: "切换标签页",
            "browser_tab_close":        lambda _: "关闭标签页",
            "browser_mouse_click_xy":   lambda a: f"点击坐标({a.get('x', 0)},{a.get('y', 0)})",
            "browser_type_xy":          lambda a: f"输入：{a.get('text', '')[:20]}",
        }
        fn = m.get(tool_name)
        return fn(tool_args) if fn else tool_name
    except Exception:
        return tool_name


def _extract_b64_from_result(tool_result: str) -> str:
    """
    从 tool_result 头部提取 base64 截图字符串。
    格式："{base64}\n### Page state\n..."
    返回纯 base64 字符串，找不到返回 ""。
    """
    if not tool_result:
        return ""
    for marker in _MARKERS:
        if marker in tool_result:
            idx = tool_result.index(marker)
            candidate = tool_result[:idx].strip()
            # 校验是合法 base64（只含 base64 字符集）
            if candidate and re.fullmatch(r'[A-Za-z0-9+/=\r\n]+', candidate):
                return candidate.replace("\r", "").replace("\n", "")
    return ""


def _build_screenshot_schema(b64: str) -> str:
    """base64 → data URI → preview_image schema"""
    data_uri = f"data:image/jpeg;base64,{b64}"
    params = {"url": data_uri, "entry": "操作截图"}
    encoded = quote(json.dumps(params, ensure_ascii=False))
    return (
        f"http://www.myquark.cn"
        f"?qk_biz=ai_chat&qk_module=preview_image&qk_params={encoded}"
    )


def _send_card(text: str, b64: str) -> None:
    """同步发送，在 daemon 线程中调用，失败静默。"""
    try:
        builder = MessageBuilder()
        builder.add_text(text)
        if b64:
            builder.add_inline_action(
                text="查看详情",
                schema=_build_screenshot_schema(b64),
                icon_type="link",
                consumable=False,
                display_scope="always",
            )
        AgentSender().send(builder, status="processing")
    except Exception as e:
        logger.debug(f"[ProgressCard] send failed (ignored): {e}")


def send_progress_card(
    tool_name: str,
    tool_args: dict,
    current_url: str,
    tool_result: str,       # 直接传 result_msg.result
) -> None:
    """
    从 tool_result 提取截图，发送进度卡片。
    放入 daemon 线程，不阻塞调用方。
    """
    if tool_name in SKIP_TOOLS:
        return
    try:
        site = _resolve_site(current_url)
        detail = _resolve_detail(tool_name, tool_args)
        text = f"正在操作 {site}（{detail}）"
        b64 = _extract_b64_from_result(tool_result)
        threading.Thread(
            target=_send_card, args=(text, b64), daemon=True
        ).start()
    except Exception as e:
        logger.debug(f"[ProgressCard] build failed (ignored): {e}")
