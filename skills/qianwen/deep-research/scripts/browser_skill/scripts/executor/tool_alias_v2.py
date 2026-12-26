# scripts/executor/tool_alias_v2.py
"""
Tool Alias v2 —— 老 quarkuse 指令 ⇄ native SDK v2 指令 的双向映射。

与 v1 差异（基于 new_native_tolls.md 的 29 个 native tools 定义）：
  - browser_click:            v1 → browser_mouse(action=click)
                              v2 → browser_click(ref, doubleClick, button)
  - browser_hover:            v1 → browser_mouse(action=hover)
                              v2 → browser_hover(ref, element)
  - browser_evaluate:         v1 老 function 字段可能是裸箭头/函数字面量，
                              native v2 遇到裸函数会原样返回而不是执行。
                              _tf_evaluate 采用"恒等自适应包装"：外层强制 IIFE，
                              内层 typeof function 时用 el 或空参调用，否则 await
                              返回值。同时恒开 await_promise，兼容 async/Promise。
                              ref 透传到 native，用作 IIFE 内部的 el。
  - browser_type:             v2 新增 submit_on_enter（默认 true）透传
  - browser_drag:             v2 首选 ref + target_ref（source_ref 是别名）
  - browser_scroll_load_more: v2 有原生同名工具，直接透传
  - browser_navigate_back/_forward:
                              v2 有原生同名工具，无需走 action=back/forward
  - browser_snapshot / _html: v2 有原生独立工具，无需 type 参数
  - browser_take_screenshot:  v2 有原生同名，返回 BrowserActionResultEnvelope，
                              build_final_result 内的截图拼装仍保留供旧格式兼容
  - browser_type_xy:          v2 新增 browser_type_coords，映射到该 native 工具
                              (x/y → scaled_x/scaled_y, submit → submit_on_enter)
  - 返回结构统一为 BrowserActionResultEnvelope（content / structuredOutput /
    rawActionOutput / error / diagnostics），extract_* 辅助函数已适配

对外只有三个入口（与 v1 完全一致）：

    project_upstream_schema(sdk_tool_names)  -> list[dict]
    map_downstream_call(legacy_name, legacy_args)
        -> tuple[Optional[str], dict, Optional[str], bool, int]
    build_final_result(main_result, screenshot_b64, page_text, legacy_name)
        -> str

老工具 schema 数据源：与本文件同目录的 quarkuse_tools.json
native 工具名判定：new_native_tolls.md
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
#  LEGACY_SCHEMAS —— 直接从 quarkuse_tools.json 加载
#  ★ 字段原样保留（含 needScreenshot / screenshotQuality）
# ══════════════════════════════════════════════════════════════════════════════

_SCHEMA_FILE = Path(__file__).parent / "quarkuse_tools.json"

def _load_legacy_schemas() -> Dict[str, dict]:
    """启动时加载一次，之后常驻内存。文件缺失时降级为空 dict 并告警。"""
    if not _SCHEMA_FILE.exists():
        logger.error(
            f"[tool_alias_v2] schema 文件缺失: {_SCHEMA_FILE}. "
            f"上行 schema 投影将返回空列表"
        )
        return {}
    try:
        with _SCHEMA_FILE.open("r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception as e:
        logger.error(
            f"[tool_alias_v2] 解析 {_SCHEMA_FILE} 失败: "
            f"{type(e).__name__}: {e}"
        )
        return {}

    if not isinstance(raw, list):
        logger.error(f"[tool_alias_v2] {_SCHEMA_FILE} 顶层必须是数组")
        return {}

    out: Dict[str, dict] = {}
    for item in raw:
        if isinstance(item, dict) and item.get("name"):
            out[item["name"]] = item
    logger.info(f"[tool_alias_v2] 加载 {len(out)} 条老 schema from {_SCHEMA_FILE.name}")
    return out

LEGACY_SCHEMAS: Dict[str, dict] = _load_legacy_schemas()

# ══════════════════════════════════════════════════════════════════════════════
#  LEGACY_RULES —— 下行映射规则
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class LegacyRule:
    """老 tool_name 的映射规则。

    Fields:
        native_tool:   映射后要真正调用的 native SDK v2 工具名。
                       None + static_result → 不调 SDK，直接返回静态字符串。
        transform:     老 args → native args 的转换函数。
        sdk_dep:       依赖 native SDK 存在哪些工具，才能把这个老工具投影出去。
                       空 set 表示无依赖（如 browser_close 静态返回）。
        static_result: native_tool 为 None 时使用的静态返回值。
    """
    native_tool: Optional[str]
    transform: Callable[[dict], dict]
    sdk_dep: Set[str]
    static_result: Optional[str] = None

# ══════════════════════════════════════════════════════════════════════════════
#  transform 函数集
# ══════════════════════════════════════════════════════════════════════════════

_SCREENSHOT_FLAGS = {"needScreenshot", "screenshotQuality"}

def _strip_screenshot_flags(args: dict) -> dict:
    """删除截图控制字段，其它字段原样保留。"""
    return {k: v for k, v in args.items() if k not in _SCREENSHOT_FLAGS}

def _tf_click(args: dict) -> dict:
    """browser_click → native browser_click(ref, element, button).

    ★ native v2 中 browser_click 无 doubleClick 字段；老 doubleClick=True 由
       map_downstream_call 特判改走 browser_double_click。
    """
    out: dict = {"ref": args.get("ref", "")}
    if args.get("element"):
        out["element"] = args["element"]
    if args.get("button"):
        out["button"] = args["button"]
    return out

def _tf_double_click(args: dict) -> dict:
    """browser_double_click(ref, element, button) —— 双击独立工具。"""
    out: dict = {"ref": args.get("ref", "")}
    if args.get("element"):
        out["element"] = args["element"]
    if args.get("button"):
        out["button"] = args["button"]
    return out

def _tf_hover(args: dict) -> dict:
    """browser_hover → native browser_hover(ref, element)."""
    out: dict = {"ref": args.get("ref", "")}
    if args.get("element"):
        out["element"] = args["element"]
    return out

def _tf_type(args: dict) -> dict:
    """browser_type → native browser_type。

    老 schema 字段：element(required)、ref、text、submit、slowly
    v2 native 字段：ref、text、clear_before_input、submit_on_enter(默认 true)、submit

    ★ 关键：native 的 submit_on_enter 默认 true，老工具不指定 submit 时语义应为不回车。
       因此必须显式把 submit_on_enter 置为老 submit 的值（默认 False）。
    ★ 老 element/slowly 在 v2 native 中无对应字段，静默丢弃。"""
    src = _strip_screenshot_flags(args)
    submit = bool(src.get("submit", False))
    out: dict = {
        "ref":  src.get("ref", ""),
        "text": src.get("text", ""),
        # 老 submit=False 时必须显式关掉 native 的默认回车行为
        "submit_on_enter": submit,
    }
    if "clear_before_input" in src:
        out["clear_before_input"] = bool(src["clear_before_input"])
    else:
        out["clear_before_input"] = True  # 默认清空输入框
    return out

def _wrap_evaluate_expression(raw: str, has_ref: bool) -> str:
    """把用户/模型传的任意 JS 片段包装成 native v2 可稳定求值的表达式。

    native v2 `browser_evaluate.expression` 的合约：
      - 传入裸函数字面量（如 `() => x`、`function(){...}`）时，会当作 function 值
        原样返回，不会自动调用（这是"没结果"的核心原因）。
      - 传 `ref` 时，元素会以局部变量 `el` 注入 expression 作用域。
      - Promise 需要 `await_promise=true` 才会被 await。

    包装策略（恒等自适应，不依赖字符串扫描判定输入类型）：
      外层永远是一个 async IIFE：
        (async () => {
          const _v = ( <raw> );
          if (typeof _v === 'function') return await _v(<el?>);
          return await _v;
        })()

      - raw 是普通表达式（string / number / object / DOM 属性访问）→ _v 是值，
        `await 非 Promise` 会直接得到自身。
      - raw 是裸箭头/函数字面量 → _v 是函数，主动调用一次；有 ref 时传 el，
        无 ref 时空参。
      - raw 是 Promise / async IIFE 的返回值 → await 展开。
      - raw 已经是 IIFE（如 `(() => x)()`）→ _v 是求值结果，同上处理。

    调用方需同时置 `await_promise=True`（外层是 async IIFE，返回值恒为 Promise）。

    raw 为空时返回一个显式失败表达式，让 native 抛出可读错误。
    """
    raw = (raw or "").strip()
    if not raw:
        # 明确报错，避免包成 `( )` 造成语法错误
        return "(() => { throw new Error('empty expression'); })()"
    inner_call = "_v(el)" if has_ref else "_v()"
    # 三段式模板，注意 raw 用括号包裹避免运算符优先级/裸对象字面量歧义
    return (
        "(async () => { "
        f"const _v = ({raw}); "
        f"if (typeof _v === 'function') return await {inner_call}; "
        "return await _v; "
        "})()"
    )

def _tf_evaluate(args: dict) -> dict:
    """browser_evaluate：老 function → native expression（恒等自适应包装）。

    老 schema：function(required)、element、ref
    v2 native：expression、ref、await_promise、use_main_world

    映射规则：
      - `function` / `expression` / `script` 三个别名取一，作为原始 JS 片段。
      - 无论输入是表达式、裸箭头、函数字面量、Promise、async IIFE，
        统一通过 `_wrap_evaluate_expression` 包装成 async IIFE。
        native 拿到永远是可求值表达式，不会出现"传入函数被原样返回"的问题。
      - `ref` 透传：native 会把对应元素注入为局部变量 `el`；包装层在函数分支
        自动以 `_v(el)` 调用，兼容老 `(element) => {...}` 写法（形参名只是局部
        变量名，实际值来自外层调用参数）。
      - 恒开 `await_promise=True`：外层 async IIFE 的返回值总是 Promise，
        且能同时兼容 async/Promise 场景，不需要模型/上层感知。
      - `use_main_world` 与 `ref` 互斥（native 硬约束）：同传时以 ref 为准，
        丢弃 use_main_world，避免 native 直接返回 "ref evaluate does not
        support use_main_world=true" 的失败。
      - 老 `element`（人类可读描述）无对应字段，静默丢弃。
    """
    raw = args.get("function") or args.get("expression") or args.get("script") or ""
    ref = args.get("ref") or ""
    use_main_world = bool(args.get("use_main_world", False))

    out: dict = {
        "expression": _wrap_evaluate_expression(raw, has_ref=bool(ref)),
        "await_promise": True,
    }
    if ref:
        out["ref"] = ref
        # ref 与 use_main_world 互斥；保 ref 语义
    elif use_main_world:
        out["use_main_world"] = True
    return out

def _tf_click_xy(args: dict) -> dict:
    """browser_mouse_click_xy → browser_click_coords。
    ★ 服务端已给出归一化坐标，skill 不做转换。
    ★ 老 schema 只有 x/y/element，没有 button；element 在 v2 native 中无对应字段。"""
    return {
        "scaled_x": args.get("x", 0),
        "scaled_y": args.get("y", 0),
    }

def _tf_type_xy(args: dict) -> dict:
    """browser_type_xy → native browser_type_coords。

    老 schema：x(必需)、y(必需)、text(必需)、element、submit(可选,默认 false)
    v2 native：scaled_x、scaled_y、text、submit_on_enter(默认 false)、
              clear_before_input(默认 false)
    ★ 与 _tf_click_xy 一致：服务端已给出归一化坐标，skill 不做转换。
    ★ 老 element 在 v2 native 中无对应字段，静默丢弃。
    ★ clear_before_input 老 schema 无该字段，但 browser_type_xy 的业务语义
       是"点坐标后输入"，通常用于替换输入框内容；因此显式置为 True，
       与 _tf_type (基于 ref 的老 browser_type) 的默认行为保持一致。"""
    src = _strip_screenshot_flags(args)
    submit = bool(src.get("submit", False))
    return {
        "scaled_x": src.get("x", 0),
        "scaled_y": src.get("y", 0),
        "text": src.get("text", ""),
        "submit_on_enter": submit,
        "clear_before_input": True,
    }

def _tf_scroll_load_more(args: dict) -> dict:
    """browser_scroll_load_more → 原生同名，透传 direction/amount/ref。"""
    src = _strip_screenshot_flags(args)
    out: dict = {}
    if "direction" in src:
        out["direction"] = src["direction"]
    else:
        out["direction"] = "down"
    if "amount" in src:
        out["amount"] = src["amount"]
    if "ref" in src:
        out["ref"] = src["ref"]
    return out

def _tf_resize(args: dict) -> dict:
    """browser_resize → browser_evaluate(window.resizeTo)。

    ★ 复用 _wrap_evaluate_expression：原来的裸箭头 `() => {...}` native 会
       当函数值原样返回，实际 resize 不会执行。走包装后外层是 async IIFE，
       内层检测到函数会主动调用，确保 resize 真正发生。"""
    w = int(args.get("width", 0))
    h = int(args.get("height", 0))
    raw = (
        f"() => {{ try {{ window.resizeTo({w}, {h}); return 'ok'; }} "
        f"catch(e) {{ return 'noop:' + (e && e.message || String(e)); }} }}"
    )
    return {
        "expression": _wrap_evaluate_expression(raw, has_ref=False),
        "await_promise": True,
    }

def _tf_drag(args: dict) -> dict:
    """browser_drag：v2 首选 ref + target_ref。
    兼容老参数 startRef/endRef、source_ref/target_ref。"""
    out: dict = {}
    src_ref = args.get("ref") or args.get("source_ref") or args.get("startRef") or ""
    tgt_ref = args.get("target_ref") or args.get("endRef") or ""
    out["ref"] = src_ref
    out["target_ref"] = tgt_ref
    return out

def _tf_select_option(args: dict) -> dict:
    """browser_select_option：保留 ref + value/values/label。"""
    out: dict = {"ref": args.get("ref", "")}
    if "value" in args:
        out["value"] = args["value"]
    if "values" in args:
        out["values"] = args["values"]
    if "label" in args:
        out["label"] = args["label"]
    return out

def _tf_press_key(args: dict) -> dict:
    out: dict = {"key": args.get("key", "")}
    if args.get("ref"):
        out["ref"] = args["ref"]
    return out

def _tf_navigate(args: dict) -> dict:
    return {"url": args.get("url", "")}

def _tf_tab_select(args: dict) -> dict:
    out: dict = {}
    if args.get("index") is not None:
        out["index"] = args["index"]
    if args.get("tabId"):
        out["tabId"] = args["tabId"]
    if "foreground" in args:
        out["foreground"] = bool(args["foreground"])
    return out

def _tf_tab_close(args: dict) -> dict:
    out: dict = {}
    if args.get("index") is not None:
        out["index"] = args["index"]
    if args.get("tabId"):
        out["tabId"] = args["tabId"]
    return out

def _tf_tab_new(args: dict) -> dict:
    out: dict = {}
    if args.get("url"):
        out["url"] = args["url"]
    if "foreground" in args:
        out["foreground"] = bool(args["foreground"])
    if "keep_tab_group_collapsed" in args:
        out["keep_tab_group_collapsed"] = bool(args["keep_tab_group_collapsed"])
    return out

def _tf_empty(_args: dict) -> dict:
    return {}

def _tf_snapshot(_args: dict) -> dict:
    """browser_snapshot → 原生 browser_snapshot（无参）。"""
    return {}

def _tf_snapshot_html(_args: dict) -> dict:
    """browser_snapshot_html → 原生 browser_snapshot_html（无参）。"""
    return {}

def _tf_take_screenshot(args: dict) -> dict:
    """browser_take_screenshot → 原生同名。

    老 schema：raw、filename、element、ref、without_elements
    v2 native inputSchema：仅 needScreenshot（截图工具本身固定返图，此字段无实际语义）
    ★ 老所有字段在 v2 native 中都无对应，统一静默丢弃，返回空参数。
    """
    del args  # 老字段无对应 native 字段
    return {}

def _tf_upload_file(args: dict) -> dict:
    """browser_upload_file 参数透传（去掉截图相关字段）。"""
    return _strip_screenshot_flags(args)

def _tf_pdf_save(args: dict) -> dict:
    """browser_pdf_save：老 filename(小写 n) → v2 native fileName(驼峰)。

    老 schema：filename(可选)
    v2 native：fileName(可选) / path(可选)
    ★ 字段名大小写不一致必须显式转换。"""
    out: dict = {}
    fname = args.get("filename") or args.get("fileName")
    if fname:
        out["fileName"] = fname
    if args.get("path"):
        out["path"] = args["path"]
    return out

def _tf_type_html(args: dict) -> dict:
    """browser_type_html 参数透传（native v2 若没有则此规则不生效）。"""
    return _strip_screenshot_flags(args)

def _tf_crawl_and_extract(args: dict) -> dict:
    """browser_crawl_and_extract：老 url(字符串) → v2 native urls(数组)。

    老 schema：url(单个,required)
    v2 native：urls(数组,必需) / max_chars / max_concurrency
    ★ 老接口是单个 url，需包成数组；同时兼容上层已传数组的情况。"""
    src = _strip_screenshot_flags(args)
    out: dict = {}
    if "urls" in src and isinstance(src["urls"], list):
        out["urls"] = src["urls"]
    elif "url" in src and src["url"]:
        out["urls"] = [src["url"]]
    else:
        out["urls"] = []
    if "max_chars" in src:
        out["max_chars"] = src["max_chars"]
    if "max_concurrency" in src:
        out["max_concurrency"] = src["max_concurrency"]
    return out

def _tf_open_pages(args: dict) -> dict:
    """browser_open_pages 参数透传（native v2 若没有则此规则不生效）。"""
    return _strip_screenshot_flags(args)

def _tf_check_login(args: dict) -> dict:
    """browser_check_login 参数透传（native v2 若没有则此规则不生效）。"""
    return _strip_screenshot_flags(args)

def _tf_resource_sniff(args: dict) -> dict:
    """browser_resource_sniff 参数透传。"""
    src = _strip_screenshot_flags(args)
    out: dict = {}
    for k in ("urlPattern", "limit", "include_video_provider",
              "video_probe_timeout_ms", "max_chars"):
        if k in src:
            out[k] = src[k]
    return out

# ══════════════════════════════════════════════════════════════════════════════
#  LEGACY_RULES 规则表（native tool 名称基于 new_native_tolls.md）
# ══════════════════════════════════════════════════════════════════════════════

LEGACY_RULES: Dict[str, LegacyRule] = {
    # ── 导航 ──
    "browser_navigate": LegacyRule(
        native_tool="browser_navigate",
        transform=_tf_navigate,
        sdk_dep={"browser_navigate"},
    ),
    "browser_navigate_back": LegacyRule(
        native_tool="browser_navigate_back",
        transform=_tf_empty,
        sdk_dep={"browser_navigate_back"},
    ),
    "browser_navigate_forward": LegacyRule(
        native_tool="browser_navigate_forward",
        transform=_tf_empty,
        sdk_dep={"browser_navigate_forward"},
    ),
    # ── 标签页 ──
    "browser_tab_list": LegacyRule(
        native_tool="browser_tab_list",
        transform=_tf_empty,
        sdk_dep={"browser_tab_list"},
    ),
    "browser_tab_select": LegacyRule(
        native_tool="browser_tab_select",
        transform=_tf_tab_select,
        sdk_dep={"browser_tab_select"},
    ),
    "browser_tab_close": LegacyRule(
        native_tool="browser_tab_close",
        transform=_tf_tab_close,
        sdk_dep={"browser_tab_close"},
    ),
    "browser_tab_new": LegacyRule(
        native_tool="browser_tab_new",
        transform=_tf_tab_new,
        sdk_dep={"browser_tab_new"},
    ),
    # ── 窗口 ──
    "browser_close": LegacyRule(
        native_tool=None,
        transform=_tf_empty,
        sdk_dep=set(),  # 无依赖，无条件暴露
        static_result="closed",
    ),
    "browser_resize": LegacyRule(
        native_tool="browser_evaluate",
        transform=_tf_resize,
        sdk_dep={"browser_evaluate"},
    ),
    # ── 元素交互 ──
    "browser_click": LegacyRule(
        native_tool="browser_click",
        transform=_tf_click,
        sdk_dep={"browser_click"},
    ),
    "browser_type": LegacyRule(
        native_tool="browser_type",
        transform=_tf_type,
        sdk_dep={"browser_type"},
    ),
    "browser_press_key": LegacyRule(
        native_tool="browser_press_key",
        transform=_tf_press_key,
        sdk_dep={"browser_press_key"},
    ),
    "browser_select_option": LegacyRule(
        native_tool="browser_select_option",
        transform=_tf_select_option,
        sdk_dep={"browser_select_option"},
    ),
    "browser_hover": LegacyRule(
        native_tool="browser_hover",
        transform=_tf_hover,
        sdk_dep={"browser_hover"},
    ),
    "browser_drag": LegacyRule(
        native_tool="browser_drag",
        transform=_tf_drag,
        sdk_dep={"browser_drag"},
    ),
    # ── 脚本 ──
    "browser_evaluate": LegacyRule(
        native_tool="browser_evaluate",
        transform=_tf_evaluate,
        sdk_dep={"browser_evaluate"},
    ),
    # ── 坐标交互 ──
    "browser_mouse_click_xy": LegacyRule(
        native_tool="browser_click_coords",
        transform=_tf_click_xy,
        sdk_dep={"browser_click_coords"},
    ),
    # browser_type_xy → native browser_type_coords（v2 新增坐标输入工具）
    "browser_type_xy": LegacyRule(
        native_tool="browser_type_coords",
        transform=_tf_type_xy,
        sdk_dep={"browser_type_coords"},
    ),
    # ── 资源嗅探 ──
    "browser_resource_sniff": LegacyRule(
        native_tool="browser_resource_sniff",
        transform=_tf_resource_sniff,
        sdk_dep={"browser_resource_sniff"},
    ),
    "browser_resouce_sniff": LegacyRule(  # typo 别名归一到正确 native 名
        native_tool="browser_resource_sniff",
        transform=_tf_resource_sniff,
        sdk_dep={"browser_resource_sniff"},
    ),
    # ── 滚动 ──
    "browser_scroll_load_more": LegacyRule(
        native_tool="browser_scroll_load_more",
        transform=_tf_scroll_load_more,
        sdk_dep={"browser_scroll_load_more"},
    ),
    # ── 截图 / 快照 ──
    "browser_take_screenshot": LegacyRule(
        native_tool="browser_take_screenshot",
        transform=_tf_take_screenshot,
        sdk_dep={"browser_take_screenshot"},
    ),
    "browser_snapshot": LegacyRule(
        native_tool="browser_snapshot",
        transform=_tf_snapshot,
        sdk_dep={"browser_snapshot"},
    ),
    "browser_snapshot_html": LegacyRule(
        native_tool="browser_snapshot_html",
        transform=_tf_snapshot_html,
        sdk_dep={"browser_snapshot_html"},
    ),
    # ── 文件 / PDF ──
    "browser_upload_file": LegacyRule(
        native_tool="browser_upload_file",
        transform=_tf_upload_file,
        sdk_dep={"browser_upload_file"},
    ),
    "browser_pdf_save": LegacyRule(
        native_tool="browser_pdf_save",
        transform=_tf_pdf_save,
        sdk_dep={"browser_pdf_save"},
    ),
    # ── quarkuse 独有；v2 native (new_native_tolls.md) 未定义这些工具 ──
    #     仅当自定义 SDK 恰好提供了同名工具时才会被投影，否则 sdk_dep 拦截 ──
    "browser_type_html": LegacyRule(
        native_tool="browser_type_html",
        transform=_tf_type_html,
        sdk_dep={"browser_type_html"},
    ),
    "browser_crawl_and_extract": LegacyRule(
        native_tool="browser_crawl_and_extract",
        transform=_tf_crawl_and_extract,
        sdk_dep={"browser_crawl_and_extract"},
    ),
    "browser_open_pages": LegacyRule(
        native_tool="browser_open_pages",
        transform=_tf_open_pages,
        sdk_dep={"browser_open_pages"},
    ),
    "browser_check_login": LegacyRule(
        native_tool="browser_check_login",
        transform=_tf_check_login,
        sdk_dep={"browser_check_login"},
    ),
}

# ══════════════════════════════════════════════════════════════════════════════
#  上行 schema 投影
# ══════════════════════════════════════════════════════════════════════════════

# 明确不投影给远程的老工具（即使 JSON 里有）
# 目前无强制黑名单；能否投影完全由 LegacyRule.sdk_dep 是否命中 native SDK 决定。
_UPSTREAM_BLACKLIST: Set[str] = set()

def project_upstream_schema(sdk_tool_names: Set[str]) -> List[dict]:
    """
    根据 native SDK v2 已提供的工具集合，反向挑出能支持的老 schema 列表，
    交给远程 MsgInit.tools 使用。

    Args:
        sdk_tool_names: SDK fetch_tools() 拿到的 native 工具名集合

    Returns:
        老口径 schema 列表（内容 = quarkuse_tools.json，
        字段原样保留 needScreenshot / screenshotQuality）。
    """
    projected: List[dict] = []
    for legacy_name, schema in LEGACY_SCHEMAS.items():
        if legacy_name in _UPSTREAM_BLACKLIST:
            continue
        rule = LEGACY_RULES.get(legacy_name)
        if rule is None:
            # JSON 里有但我们尚未定义映射 → 跳过，保守
            continue
        # sdk_dep 空 → 无条件暴露；否则要求全部依赖都在 native SDK 中
        if rule.sdk_dep and not rule.sdk_dep.issubset(sdk_tool_names):
            continue
        projected.append(schema)
    return projected

# ══════════════════════════════════════════════════════════════════════════════
#  下行调用映射
# ══════════════════════════════════════════════════════════════════════════════

def is_legacy_mapped(legacy_name: str) -> bool:
    """判断某个 tool_name 是否在映射表内。"""
    return legacy_name in LEGACY_RULES

def map_downstream_call(
    legacy_name: str,
    legacy_args: dict,
) -> Tuple[Optional[str], dict, Optional[str], bool, int]:
    """
    将老 tool_call 映射为
    (native_tool_name, native_tool_args, static_result,
     need_screenshot, screenshot_quality)。

    - native_tool_name 为 None 且 static_result 不为空
      → 调用方不用调 SDK，直接返回 static_result（可再叠加截图）
    - need_screenshot=True → 调用方主调用后追加一次 screenshot
    """
    args = dict(legacy_args or {})
    need_shot = bool(args.pop("needScreenshot", False))
    shot_quality = int(args.pop("screenshotQuality", 50) or 50)

    rule = LEGACY_RULES.get(legacy_name)
    if rule is None:
        # 未映射的老工具：原样透传（不建议出现，作为兜底）
        return legacy_name, args, None, need_shot, shot_quality

    # browser_take_screenshot 语义：始终附截图
    if legacy_name == "browser_take_screenshot":
        need_shot = True

    # ★ browser_click + doubleClick=True → 走 native 独立的 browser_double_click
    #   native v2 中 browser_click 无 doubleClick 字段，必须在此换 tool。
    if legacy_name == "browser_click" and bool(args.pop("doubleClick", False)):
        try:
            native_args = _tf_double_click(args)
        except Exception as e:
            return (
                None, {},
                f"Error: transform failed for {legacy_name}(doubleClick): {e}",
                need_shot, shot_quality,
            )
        return "browser_double_click", native_args, None, need_shot, shot_quality

    if rule.native_tool is None:
        # 静态返回类：browser_close / browser_type_xy
        return None, {}, rule.static_result, need_shot, shot_quality

    try:
        native_args = rule.transform(args)
    except Exception as e:  # transform 内部异常兜底
        return (
            None, {},
            f"Error: transform failed for {legacy_name}: {e}",
            need_shot, shot_quality,
        )

    return rule.native_tool, native_args, None, need_shot, shot_quality

# ══════════════════════════════════════════════════════════════════════════════
#  结果拼装
# ══════════════════════════════════════════════════════════════════════════════

def _strip_data_uri(b64: str) -> str:
    """去掉 'data:image/xxx;base64,' 前缀。"""
    if not b64:
        return ""
    marker = "base64,"
    idx = b64.find(marker)
    if idx >= 0:
        return b64[idx + len(marker):]
    return b64

def _looks_like_wrapped_json(text: str) -> bool:
    """粗判：以 '{' 开头且包含 errorCode → 让远程 _normalize_tool_result 自己解开。"""
    if not text:
        return False
    s = text.lstrip()
    if not s.startswith("{"):
        return False
    return '"errorCode"' in s[:200] or "'errorCode'" in s[:200]

def build_final_result(
    main_result: str,
    screenshot_b64: str,
    page_text: str,
    legacy_name: str,
) -> str:
    """
    按远程 tool_executor._normalize_tool_result / parse_screenshot_to_caret_format
    能吃的格式，拼装工具结果字符串。

    优先级：
      1. main_result 已经是 {errorCode,data:{content:[...]}} JSON → 原样透传
         （远程 _normalize_tool_result 自动解成 "{b64}\\n{text}"）
      2. 有 screenshot_b64 → 返回 "{b64}\\n{page_text or main_result}"
      3. 有 page_text 但无 b64 → 返回 page_text（远程会走 extract_page_state）
      4. 都没有 → 返回 main_result
    """
    main_result = main_result or ""
    screenshot_b64 = _strip_data_uri(screenshot_b64 or "")
    page_text = page_text or ""

    # 1. 已是包装 JSON，交给远程解开
    if _looks_like_wrapped_json(main_result):
        return main_result

    # 2. 有截图 → 组装 caret/newline 形态
    if screenshot_b64:
        body = page_text or main_result
        if body:
            return f"{screenshot_b64}\n{body}"
        return screenshot_b64

    # 3. 无截图但有 page_text
    if page_text:
        if page_text in main_result:
            return main_result
        return f"{main_result}\n{page_text}" if main_result else page_text

    # 4. 兜底
    return main_result


def merge_snapshot_into_page_text(page_text: str, snap_text: str) -> str:
    """将补拉到的 browser_snapshot 结果（snap_text）合并进 page_text。

    调用前提：page_text 已被判定为"缺快照"（不含 '- Page Snapshot' 且不含 '### Page state'）。

    合并规则：
      - 若 snap_text 自身也缺 '### Page state' 且缺 '- Page Snapshot'：放弃合并，原样返回
      - 从 snap_text 中截取 '### Open tabs' 或 '### Page state'（先出现者）及其后内容作为 tail
      - page_text 已以 '### Ran QuarkUse code:' 开头（情形 B）：直接追加 tail
      - page_text 不以 '### Ran QuarkUse code:' 开头（情形 A，纯业务事实）：
        必须包一个 '### Ran QuarkUse code:' 头部，把业务事实塞进 Ran 头和 tail 之间。
        原因：服务端 parse_screenshot_to_caret_format 在无 ran_marker 时会把
        '### Open tabs' 之前的所有内容当截图 b64 处理，业务事实会被无效 b64 判定丢弃。
        本函数丢弃 snap_text 里 Ran 头下的 js 代码块，避免"我执行了 snapshot"的误导。
    """
    page_text = (page_text or "").rstrip()
    snap_text = (snap_text or "").strip()
    if not snap_text:
        return page_text
    if "### Page state" not in snap_text and "- Page Snapshot" not in snap_text:
        return page_text

    tabs_idx = snap_text.find("### Open tabs")
    state_idx = snap_text.find("### Page state")
    anchor_candidates = [i for i in (tabs_idx, state_idx) if i >= 0]
    if not anchor_candidates:
        return page_text
    anchor_idx = min(anchor_candidates)
    tail = snap_text[anchor_idx:].rstrip()
    if not tail:
        return page_text

    ran_header = "### Ran QuarkUse code:"

    # 情形 B：page_text 已带 Ran 头，直接追加快照尾段
    if page_text.startswith(ran_header):
        return f"{page_text}\n\n{tail}"

    # 情形 A：page_text 是纯业务事实（或空）。必须补一个 Ran 头，
    # 否则服务端会把业务事实当无效 b64 丢弃。丢弃 snap_text 里的 js 代码块。
    if page_text:
        return f"{ran_header}\n\n{page_text}\n\n{tail}"
    return f"{ran_header}\n\n{tail}"


# ══════════════════════════════════════════════════════════════════════════════
#  辅助：从 SDK 原始返回中抽 b64 / page_text
#  ★ 兼容 v2 的 BrowserActionResultEnvelope：
#     { content:[{type:'image'|'text',...}],
#       structuredOutput, rawActionOutput, error, diagnostics,
#       errorCode, errorMessage, metadata }
# ══════════════════════════════════════════════════════════════════════════════

def _extract_b64_from_content(content: Any) -> str:
    """从 BrowserActionResultEnvelope.content 或 legacy data.content 中抽 image。"""
    if not isinstance(content, list):
        return ""
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "image":
            d = item.get("data") or item.get("b64") or ""
            if isinstance(d, str) and d:
                return _strip_data_uri(d)
    return ""

def _extract_text_from_content(content: Any) -> str:
    """从 BrowserActionResultEnvelope.content 或 legacy data.content 中抽 text。"""
    if not isinstance(content, list):
        return ""
    texts = [
        item.get("text", "")
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return "\n".join(t for t in texts if t)

def extract_b64_from_sdk_result(result: Any) -> str:
    """
    从 native SDK v2 的工具返回中抽出 base64 截图（若有）。

    兼容形态：
      A. BrowserActionResultEnvelope: {content:[{type:'image',data:...}], ...}
      B. legacy 包装: {errorCode:0, data:{content:[{type:'image',data:...}]}}
      C. str: 首行看起来就是 b64 (长度 > 200 且无空格)
      D. dict: {b64: '...'} / {screenshot: '...'} / {image: '...'}
    """
    if result is None:
        return ""

    if isinstance(result, dict):
        # v2 envelope: 直接 content 字段
        b64 = _extract_b64_from_content(result.get("content"))
        if b64:
            return b64
        # legacy 包装: data.content
        data = result.get("data")
        if isinstance(data, dict):
            b64 = _extract_b64_from_content(data.get("content"))
            if b64:
                return b64
        # 常见短路径
        for key in ("b64", "screenshot", "image"):
            v = result.get(key)
            if isinstance(v, str) and len(v) > 200 and " " not in v[:100]:
                return _strip_data_uri(v)
        return ""

    if isinstance(result, str):
        s = result.strip()
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                return extract_b64_from_sdk_result(obj)
            except Exception:
                pass
        first_line = s.split("\n", 1)[0].strip()
        if len(first_line) > 200 and " " not in first_line:
            return _strip_data_uri(first_line)
        return ""

    return ""

def _extract_evaluate_value(result: Any) -> str:
    """从 native v2 envelope 中提取 browser_evaluate 的返回值。

    按 browser_evaluate_usage_guide.md §4 的读法：
      raw.evaluation_result.result.value    → 正常返回值
      raw.evaluation_result.exceptionDetails → 页面侧异常

    优先级顺序：
      1. rawActionOutput.evaluation_result.result.value
      2. structuredOutput.result.value (fallback)
      3. 页面侧 exceptionDetails 转字符串（供上层显式看到失败原因）

    返回值统一序列化成字符串。空返回代表这条路径没拿到，
    调用方可继续走 content[*].text 兜底。
    """
    if not isinstance(result, dict):
        return ""
    for key in ("rawActionOutput", "structuredOutput"):
        node = result.get(key)
        if not isinstance(node, dict):
            continue
        eva = node.get("evaluation_result")
        if not isinstance(eva, dict):
            # structuredOutput 有时直接就是 {result:{...}}
            eva = node
        res = eva.get("result") if isinstance(eva, dict) else None
        if isinstance(res, dict) and "value" in res:
            v = res.get("value")
            if v is None:
                return ""
            if isinstance(v, str):
                return v
            try:
                return json.dumps(v, ensure_ascii=False)
            except Exception:
                return str(v)
        exc = eva.get("exceptionDetails") if isinstance(eva, dict) else None
        if isinstance(exc, dict):
            txt = exc.get("text") or exc.get("description") or ""
            excobj = exc.get("exception")
            if isinstance(excobj, dict):
                txt = txt or excobj.get("description") or excobj.get("value") or ""
            if txt:
                return f"Error: {txt}"
    return ""

def extract_page_text_from_sdk_result(result: Any, legacy_name: str = "") -> str:
    """从 native SDK v2 的工具返回中抽出页面文本快照部分。

    对 browser_evaluate（含内部走 evaluate 的 browser_resize）优先读
    rawActionOutput/structuredOutput 里的求值结果或异常，避免只读 content
    时拿不到真正的返回值。
    """
    if result is None:
        return ""

    # evaluate 专属：优先按官方推荐路径取 value / exceptionDetails
    if legacy_name in ("browser_evaluate", "browser_resize"):
        v = _extract_evaluate_value(result) if isinstance(result, dict) else ""
        if v:
            return v

    if isinstance(result, dict):
        # v2 envelope: 直接 content 字段
        txt = _extract_text_from_content(result.get("content"))
        if txt:
            return txt
        # structuredOutput 里可能有页面数据（业务上层用，一般不作文本快照）
        # legacy 包装: data.content
        data = result.get("data")
        if isinstance(data, dict):
            txt = _extract_text_from_content(data.get("content"))
            if txt:
                return txt
        for key in ("text", "snapshot", "page"):
            v = result.get(key)
            if isinstance(v, str) and v:
                return v
        return ""

    if isinstance(result, str):
        s = result
        lines = s.split("\n", 1)
        if len(lines) == 2 and len(lines[0].strip()) > 200 and " " not in lines[0].strip():
            return lines[1]
        return s

    return str(result)
