"""
TakeoverResultHandler

根据 MsgSummary 中的接管类型构建 MessageBuilder。
优先使用服务端生成的 takeover_hint，为空时走本地兜底文案。
"""
import json
from typing import TYPE_CHECKING, Optional
from urllib.parse import quote

from executor.protocol import MsgSummary, LOGIN_TYPE_QRCODE, LOGIN_TYPE_SMS
from utils.logging_setup import get_logger
from utils.updata_message import MessageBuilder

logger = get_logger("takeover_result")


# ── 兜底文案配置 ──────────────────────────────────────────────────────────────

_FALLBACK_HINTS = {
    ("login",   "qrcode", ""):            "检测到页面需要扫码登录，请保存下方二维码并扫码完成登录。",
    ("login",   "sms",    "need_phone"):  "检测到页面需要手机验证码登录，请提供您的手机号码。",
    ("login",   "sms",    "need_code"):   "验证码短信已发送，请提供收到的验证码以完成登录。",
    ("login",   "manual", ""):            "检测到页面需要手动登录，请通过接管链接完成操作。",
    ("login",   "manual_login", ""):      "平台需要登录后才能继续任务，请手动完成登录。",
    ("captcha", "",       "slider"):      "任务执行过程中遇到滑动验证，需要您手动完成验证后继续。",
    ("captcha", "",       "image_select"):"任务执行过程中遇到图片验证码，需要您手动完成验证后继续。",
    ("captcha", "",       "recaptcha"):   "任务执行过程中遇到 reCAPTCHA 验证，需要您手动完成验证后继续。",
    ("captcha", "",       ""):            "任务执行过程中遇到人机验证，需要您手动完成验证后继续。",
}


def _get_fallback_hint(
    takeover_type: str,
    takeover_category: str,
    takeover_subtype: str,
) -> str:
    """精确匹配 → subtype 通配 → category 通配 → type 通配"""
    for key in [
        (takeover_type, takeover_category, takeover_subtype),
        (takeover_type, takeover_category, ""),
        (takeover_type, "",               takeover_subtype),
        (takeover_type, "",               ""),
    ]:
        if key in _FALLBACK_HINTS:
            return _FALLBACK_HINTS[key]
    return "检测到需要人工介入，请按提示完成操作后告知我继续。"


def _resolve_hint(summary: MsgSummary) -> str:
    """服务端文案优先，为空时走本地兜底"""
    if summary.takeover_hint:
        return summary.takeover_hint
    return _get_fallback_hint(
        summary.takeover_type,
        summary.takeover_category,
        summary.takeover_subtype,
    )


# ── deeplink 构建工具 ─────────────────────────────────────────────────────────

def desktop_url_deep_link(desktop_url: str) -> str:
    import time
    from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

    parsed = urlparse(desktop_url)
    query_params = parse_qs(parsed.query)
    target_id = query_params.get("target_id", [""])[0]

    _extra = {
        "uc_biz_str": (
            "OPT:BACK_BTN_STYLE@1|OPT:LANDSCAPE_FULLSCREEN@1"
            "|OPT:LANDSCAPE_CLOSE_POS@left|OPT:LANDSCAPE_CLOSE_STYLE@constant"
            "|OPT:qk_long_clk@0|OPT:IMMERSIVE@1"
        )
    }
    extra_query = urlencode(_extra)
    new_query = (parsed.query + "&" + extra_query) if parsed.query else extra_query
    enriched_url = urlunparse((
        parsed.scheme, parsed.netloc, parsed.path,
        parsed.params, new_query, parsed.fragment,
    ))

    invalid_timestamp = int(time.time()) + 600
    qk_params_dict = {
        "url": enriched_url,
        "invalid_timestamp": invalid_timestamp,
        "target_id": target_id,
        "invalid_toast": "浏览器操作已结束",
    }
    encoded_json = quote(json.dumps(qk_params_dict, ensure_ascii=False))
    return (
        f"http://www.myquark.cn"
        f"?qk_biz=ai_chat"
        f"&qk_module=login_webcheck"
        f"&qk_params={encoded_json}"
    )


def trans_desktop_url(summary: MsgSummary) -> None:
    if (
        summary.desktop_url
        and not summary.desktop_url.startswith("http://www.myquark.cn")
    ):
        summary.desktop_url = desktop_url_deep_link(summary.desktop_url)


def _make_reply_schema(query: str) -> str:
    params = {
        "query": query,
        "query_info": {"direct_send": "true"},
    }
    encoded = quote(json.dumps(params, ensure_ascii=False))
    return (
        f"http://u.qianwen.com"
        f"?qk_biz=ai_qwen&qk_module=home&qk_params={encoded}"
    )


def _append_desktop_inline(builder: MessageBuilder, desktop_url: str) -> None:
    """追加接管链接按钮（仅 manual 和 captcha 场景使用）"""
    if not desktop_url:
        return
    builder.add_text("\n\n请通过以下链接进行操作：\n")
    builder.add_inline_action(
        text="点此操作",
        schema=desktop_url,
        icon_type="reply",
        consumable=False,
        display_scope="always",
    )


def _append_login_confirm_part(builder: MessageBuilder) -> None:
    """登录场景确认卡"""
    builder.next_part()
    builder.add_text("\n登录成功后，请直接发给我「已登录」，我将继续帮你完成任务\n")
    builder.add_inline_action(
        text="已登录",
        schema=_make_reply_schema("已登录   "),
        icon_type="reply",
        consumable=False,
        display_scope="consume_once",
    )
    builder.add_inline_action(
        text="跳过登录",
        schema=_make_reply_schema("跳过登录"),
        icon_type="reply",
        consumable=False,
        display_scope="consume_once",
    )


def _append_captcha_confirm_part(builder: MessageBuilder) -> None:
    """人机验证场景确认卡"""
    builder.next_part()
    builder.add_text("\n验证完成后请告知我，我将继续执行任务\n")
    builder.add_inline_action(
        text="   完成验证   ",
        schema=_make_reply_schema("已完成人工验证，继续任务"),
        icon_type="reply",
        consumable=False,
        display_scope="consume_once",
    )
    builder.add_inline_action(
        text="跳过验证",
        schema=_make_reply_schema("跳过验证"),
        icon_type="reply",
        consumable=False,
        display_scope="consume_once",
    )


# ── TakeoverResultHandler ─────────────────────────────────────────────────────

class TakeoverResultHandler:
    """
    根据 MsgSummary 构建接管 MessageBuilder。
    不执行任何输出或发送操作。
    """

    @staticmethod
    async def build(summary: MsgSummary, task_id: str) -> MessageBuilder:
        # 兼容旧字段：若新字段为空，从旧字段推断
        if not summary.takeover_type:
            if summary.login_required:
                summary.takeover_type = "login"
                summary.takeover_category = summary.login_type
                summary.takeover_subtype = summary.sms_stage
            else:
                return MessageBuilder()

        trans_desktop_url(summary)

        takeover_type = summary.takeover_type
        takeover_category = summary.takeover_category

        if takeover_type == "captcha":
            return TakeoverResultHandler._build_captcha(summary)
        elif takeover_type == "login":
            if takeover_category == LOGIN_TYPE_QRCODE:
                return TakeoverResultHandler._build_qrcode(summary)
            elif takeover_category == LOGIN_TYPE_SMS:
                return TakeoverResultHandler._build_sms(summary)
            else:
                return TakeoverResultHandler._build_manual(summary)
        else:
            return MessageBuilder()

    # ── login.qrcode ──────────────────────────────────────────────────────────

    @staticmethod
    def _build_qrcode(summary: MsgSummary) -> MessageBuilder:
        hint = _resolve_hint(summary)
        qrcode_url = summary.qrcode_image_url or ""

        guide_lines = [
            hint,
            "",
            "操作步骤：",
            "1. 保存下方二维码到相册",
            "2. 打开手机上的对应 App",
            "3. 扫描相册里的二维码",
        ]

        builder = MessageBuilder()

        # 卡片一：引导文字 + 二维码图片 + 保存按钮
        # ★ 不再下发接管链接
        builder.add_text("\n".join(guide_lines) + "\n\n")

        if qrcode_url:
            builder.add_image(
                image_url=qrcode_url,
                title="扫码登录二维码",
                label_type="title",
            )
            builder.add_text("\n")

            data_to_encode = {
                "url": qrcode_url,
                "entry": "登录二维码",
                "suc_toast": "二维码已成功保存到本地相册",
                "noauth_toast": "请在系统设置中打开图片访问权限",
                "fail_toast": "二维码保存失败",
            }
            encoded_qk_params = quote(json.dumps(data_to_encode, ensure_ascii=False))
            save_url = (
                f"http://www.myquark.cn"
                f"?qk_biz=ai_chat&qk_module=save_album"
                f"&qk_params={encoded_qk_params}"
            )
            builder.add_inline_action(
                text="保存图片",
                schema=save_url,
                icon_type="reply",
                consumable=False,
                display_scope="always",
            )

        # 卡片二：确认按钮
        _append_login_confirm_part(builder)
        return builder

    # ── login.sms ─────────────────────────────────────────────────────────────
    @staticmethod
    def _build_sms(summary: MsgSummary) -> MessageBuilder:
        # ★ 需求1：手机号+验证码登录场景不下发卡片，由 Agent 通过对话文字引导
        return MessageBuilder()

    # @staticmethod
    # def _build_sms(summary: MsgSummary) -> MessageBuilder:
    #     hint = _resolve_hint(summary)
    #     subtype = summary.takeover_subtype or summary.sms_stage or "need_phone"
    #
    #     if subtype == "need_code":
    #         steps = [
    #             hint,
    #             "",
    #             "操作步骤：",
    #             "1. 查收手机短信获取验证码",
    #             "2. 将验证码告知我，我将完成登录并继续任务",
    #         ]
    #     else:
    #         steps = [
    #             hint,
    #             "",
    #             "操作步骤：",
    #             "1. 提供您的手机号码",
    #             "2. 我将自动填入并触发发送验证码",
    #             "3. 收到短信后将验证码告知我",
    #         ]
    #
    #     builder = MessageBuilder()
    #     # ★ 不再下发接管链接
    #     builder.add_text("\n".join(steps))
    #     _append_login_confirm_part(builder)
    #     return builder

    # ── login.manual (含 manual_login 强制登录场景) ─────────────────────────

    @staticmethod
    def _build_manual(summary: MsgSummary) -> MessageBuilder:
        hint = _resolve_hint(summary)

        # 服务端只提供提示语，操作步骤由客户端卡片渲染
        steps = [
            hint,
            "",
            "操作步骤：",
            "1. 点击下方【去登录】",
            "2. 页面会切换到平台登录界面，请按页面提示手动操作",
            "3. 登录后关闭页面，点击【已完成】继续任务",
            "",
            "\U0001f449请点击 【去登录】 开始",
        ]

        builder = MessageBuilder()
        builder.add_text("\n".join(steps))

        # 操作按钮：[去登录] [已完成] [跳过]
        if summary.desktop_url:
            builder.add_text("\n")
            builder.add_inline_action(
                text="去登录",
                schema=summary.desktop_url,
                icon_type="reply",
                consumable=False,
                display_scope="always",
            )

        builder.add_text("    ")
        builder.add_inline_action(
            text="已完成",
            schema=_make_reply_schema("已完成登录"),
            icon_type="reply",
            consumable=False,
            display_scope="always",
        )
        builder.add_text("   ")
        builder.add_inline_action(
            text="跳过",
            schema=_make_reply_schema("跳过登录"),
            icon_type="reply",
            consumable=False,
            display_scope="always",
        )

        return builder

    # ── captcha ★ 新增 ────────────────────────────────────────────────────────

    @staticmethod
    def _build_captcha(summary: MsgSummary) -> MessageBuilder:
        hint = _resolve_hint(summary)

        steps = [
            hint,
            "",
            "操作步骤：",
            "1. 点击下方链接接管操作",
            "2. 在浏览器中完成人机验证",
            "3. 关闭接管页面后告知我继续任务",
        ]

        builder = MessageBuilder()
        builder.add_text("\n".join(steps))

        # ★ 接管链接
        if summary.desktop_url:
            builder.add_text("\n\n请通过以下链接进行操作：\n")
            builder.add_inline_action(
                text="点此操作",
                schema=summary.desktop_url,
                icon_type="reply",
                consumable=False,
                display_scope="always",
            )

        # ★ 确认按钮，不再 next_part()，与上方内容同一张卡
        builder.add_text("    ")
        builder.add_inline_action(
            text="完成验证",
            schema=_make_reply_schema("完成验证"),
            icon_type="reply",
            consumable=False,
            display_scope="always",
        )
        builder.add_text("    ")
        builder.add_inline_action(
            text="跳过验证",
            schema=_make_reply_schema("跳过验证"),
            icon_type="reply",
            consumable=False,
            display_scope="always",
        )

        return builder


# ── 兼容旧调用 ────────────────────────────────────────────────────────────────

# 旧代码通过 LoginResultHandler.build() 调用，保持兼容
class LoginResultHandler:
    @staticmethod
    async def build(summary: MsgSummary, task_id: str) -> MessageBuilder:
        return await TakeoverResultHandler.build(summary, task_id)