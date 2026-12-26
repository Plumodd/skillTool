#!/usr/bin/env python3
"""
build.py —— 把语义化 Markdown 报告确定性地渲染成带样式、可独立打开的 HTML。

这是 report-studio 技能的渲染引擎，脱胎于 multi-style-report-zh/build.py，并在其
之上扩展了「调研报告」需要的领域语义块（图表 / KPI 卡 / 风险条款卡 / 内容盒 /
方案对比卡 / 技术流程节点）。设计哲学不变：

    智能体只写内容（Markdown，便宜、低错），本脚本负责把它展开成 HTML
    （免费、标签永远正确）。章节 / 图 / 表 / 定理 / 公式 / 图表的自动编号，以及
    交叉引用的解析，全部在这里完成——模型不必数数，也不必手写脆弱的标签汤。

零依赖：只用标准库。含公式时从 CDN 注入 MathJax，含图表时从 CDN 注入 ECharts；
其余情况完全自包含 / 离线可读。

用法：
    python3 "<apps-builder-root>/md-render/scripts/build.py" report.md --style finance-mckinsey -o report.html
    python3 "<apps-builder-root>/md-render/scripts/build.py" report.md --style swiss-brief --extra-css tweaks.css
    python3 "<apps-builder-root>/md-render/scripts/build.py" report.md --style editorial --inline          # 单个可分发文件
    python3 "<apps-builder-root>/md-render/scripts/build.py" --list-styles

契约（三处必须一致，否则样式会悄无声息地失效）：
    作者写的 ::: 块  ←→  本脚本输出的 HTML class  ←→  样式 CSS 里的选择器
完整词汇见 reference/render/markup.md。新增块时三处同改。

样式加载：每次渲染的级联固定为 styles/_core.css（领域组件结构样式，变量驱动）
→ 所选主题（:root 变量 + 覆盖）→ styles/_polish.css（跨主题通用打磨：数字等宽、
打印分页等）→ 可选 --extra-css。主题以文件名为名，在 md-render/styles/ 下扁平存放；
选型见 md-render/reference/render/themes/_index.md 的路由表。解析按名字递归查找并对重名告警。
"""

import argparse
import html
import json
import os
import re
import sys

# --------------------------------------------------------------------------- #
# 语义契约：解析器认识的 ::: 围栏块类型。
# --------------------------------------------------------------------------- #
# 定理族（自动编号，共用一个计数器，amsthm 风格）。
THEOREM_KINDS = {
    "theorem", "lemma", "proposition", "corollary",
    "definition", "example", "remark", "claim", "conjecture",
}
PROOF_KINDS = {"proof"}

# 图族（自动编号，共用「图」计数器）：静态图片 figure 与动态图表 chart 混排统一编号。
FIGURE_KINDS = {"figure", "chart"}

# 内容盒：固定抬头的语义盒子（调研报告常用）。kind → 默认抬头。
BOX_TITLES = {
    "box-keyfindings":     "核心发现",
    "box-methodology":     "研究方法",
    "box-recommendations": "行动建议",
    "box-limitations":     "局限与边界",
}

# 领域组件容器（不编号；按结构渲染，样式在 _core.css + 主题里）。
GRID_KINDS = {"kpi-grid", "method-grid"}          # 纯布局包裹
FLOW_KINDS = {"tech-flow"}                          # 流程包裹
NODE_KINDS = {"tech-node"}                          # 流程节点
ARROW_KINDS = {"tech-arrow"}                        # 流程连接符（CSS 画箭头，去 emoji）
PROSCONS_KINDS = {"pros", "cons"}                   # 方案对比的优/劣势
PROSCONS_TITLE = {"pros": "优势", "cons": "劣势"}

# 风险等级键（等级由 clause-card 左边框色表达，红/琥珀/绿；不输出文字徽章）。
RISK_LEVELS = {"risk-high", "risk-medium", "risk-low"}

# 定理族类型名的中文显示。
THEOREM_NAMES_ZH = {
    "theorem": "定理", "lemma": "引理", "proposition": "命题",
    "corollary": "推论", "definition": "定义", "example": "例",
    "remark": "注记", "claim": "断言", "conjecture": "猜想",
}

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
STYLES_DIR = os.path.normpath(os.path.join(THIS_DIR, "..", "styles"))
CORE_CSS = os.path.join(STYLES_DIR, "_core.css")
POLISH_CSS = os.path.join(STYLES_DIR, "_polish.css")   # 通用打磨层：主题之后自动叠加


# --------------------------------------------------------------------------- #
# 前置元信息（frontmatter）
# --------------------------------------------------------------------------- #
def split_frontmatter(text):
    """返回 (meta_dict, body_text)。frontmatter 是开头的 --- ... --- 块。"""
    meta = {}
    if not text.startswith("---"):
        return meta, text
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return meta, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return meta, text

    i = 1
    while i < end:
        line = lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1).strip(), m.group(2).strip()
        if val in ("|", ">"):  # 块标量：收集缩进的若干行
            buf = []
            i += 1
            while i < end and (lines[i].startswith(("  ", "\t")) or lines[i].strip() == ""):
                buf.append(re.sub(r"^(\t|  )", "", lines[i]))
                i += 1
            joiner = "\n" if val == "|" else " "
            meta[key] = joiner.join(buf).strip()
            continue
        meta[key] = val.strip().strip('"').strip("'")
        i += 1

    body = "\n".join(lines[end + 1:])
    return meta, body


# --------------------------------------------------------------------------- #
# 块解析（基于行的状态机 -> 块字典列表）
# --------------------------------------------------------------------------- #
def _label_and_rest(s):
    """从字符串末尾抽出 {#label}。返回 (label_or_None, rest)。"""
    m = re.search(r"\{#([\w:-]+)\}\s*$", s)
    if m:
        return m.group(1), s[: m.start()].rstrip()
    return None, s


def parse_blocks(lines):
    blocks = []
    i, n = 0, len(lines)

    def is_blank(s):
        return s.strip() == ""

    while i < n:
        line = lines[i]

        if is_blank(line):
            i += 1
            continue

        # 围栏代码 ``` ------------------------------------------------------
        if line.lstrip().startswith("```"):
            lang = line.lstrip()[3:].strip()
            i += 1
            buf = []
            while i < n and not lines[i].lstrip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # 闭合围栏
            blocks.append({"t": "code", "lang": lang, "text": "\n".join(buf)})
            continue

        # 围栏容器 ::: ------------------------------------------------------
        m = re.match(r"^:::+\s*(\S+)?\s*(.*)$", line)
        if m and m.group(1):  # 起始行（带类型词）
            kind = m.group(1).lower()
            rest = m.group(2).strip()
            label, rest = _label_and_rest(rest)
            title = rest or None
            depth = 1
            i += 1
            buf = []
            while i < n and depth > 0:
                l = lines[i]
                if re.match(r"^:::+\s*\S+", l):       # 嵌套起始
                    depth += 1
                    buf.append(l)
                elif re.match(r"^:::+\s*$", l):        # 闭合
                    depth -= 1
                    if depth > 0:
                        buf.append(l)
                else:
                    buf.append(l)
                i += 1
            blocks.append({
                "t": "container", "kind": kind, "title": title,
                "label": label, "inner": parse_blocks(buf),
            })
            continue

        # 块级公式 $$ ... $$ ------------------------------------------------
        if line.strip().startswith("$$"):
            first = line.strip()
            label, first = _label_and_rest(first)
            if first.count("$$") == 2:                # 单行 $$ ... $$
                tex = first[2:first.rfind("$$")].strip()
                blocks.append({"t": "math", "tex": tex, "label": label})
                i += 1
                continue
            buf = [first[2:].strip()] if len(first) > 2 else []
            i += 1
            while i < n and not lines[i].strip().startswith("$$"):
                buf.append(lines[i])
                i += 1
            if i < n:
                closing = lines[i].strip()
                lbl2, closing = _label_and_rest(closing)
                label = label or lbl2
                tail = closing[:closing.find("$$")] if "$$" in closing else ""
                if tail.strip():
                    buf.append(tail)
                i += 1
            blocks.append({"t": "math", "tex": "\n".join(buf).strip(), "label": label})
            continue

        # 标题 --------------------------------------------------------------
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            label, text = _label_and_rest(m.group(2).strip())
            blocks.append({"t": "heading", "level": level, "text": text, "label": label})
            i += 1
            continue

        # 分隔线 ------------------------------------------------------------
        if re.match(r"^(-{3,}|\*{3,}|_{3,})\s*$", line):
            blocks.append({"t": "hr"})
            i += 1
            continue

        # 表格 --------------------------------------------------------------
        if line.lstrip().startswith("|") and i + 1 < n and re.match(
            r"^\s*\|?[\s:\-|]+\|?\s*$", lines[i + 1]
        ) and "-" in lines[i + 1]:
            header = _split_row(line)
            seps = _split_row(lines[i + 1])
            aligns = [_align_of(s) for s in seps]
            i += 2
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            caption, label = None, None
            j = i
            while j < n and lines[j].strip() == "":
                j += 1
            if j < n:
                cm = re.match(r"^(?:Table|表)[:：]\s*(.*)$", lines[j].strip())
                if cm:
                    label, captext = _label_and_rest(cm.group(1).strip())
                    caption = captext
                    i = j + 1
            blocks.append({"t": "table", "header": header, "aligns": aligns,
                           "rows": rows, "caption": caption, "label": label})
            continue

        # 引用块 ------------------------------------------------------------
        if line.lstrip().startswith(">"):
            buf = []
            while i < n and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            blocks.append({"t": "quote", "inner": parse_blocks(buf)})
            continue

        # 无序列表 ----------------------------------------------------------
        if re.match(r"^\s*[-*+]\s+", line):
            items, i = _collect_list(lines, i, ordered=False)
            blocks.append({"t": "ulist", "items": items})
            continue

        # 有序列表 ----------------------------------------------------------
        if re.match(r"^\s*\d+[.)]\s+", line):
            items, i = _collect_list(lines, i, ordered=True)
            blocks.append({"t": "olist", "items": items})
            continue

        # 段落 --------------------------------------------------------------
        buf = []
        while i < n and not is_blank(lines[i]) and not _starts_block(lines[i]):
            buf.append(lines[i])
            i += 1
        if not buf:
            # 前进兜底：当前行「看起来像块起始」（_starts_block 为真）却没有被上面任何
            # 块处理器消费掉——最典型是顶层的孤儿 ::: 闭合符（多余的闭合符），也包括缩进的
            # ::: 围栏、以及后面没有分隔行的孤立 | 表格行。若不在此强制吃掉一行，while i<n
            # 会原地空转、静默挂死。降级为文本段落而非崩溃，与「未闭合块收集到文件末尾」
            # 的容错方式一致，不为不完整的围栏中断渲染。
            buf.append(lines[i])
            i += 1
        blocks.append({"t": "para", "text": " ".join(s.strip() for s in buf)})

    return blocks


def _starts_block(line):
    return bool(
        line.lstrip().startswith(("```", ":::"))
        or line.strip().startswith("$$")
        or re.match(r"^#{1,6}\s", line)
        or re.match(r"^(-{3,}|\*{3,}|_{3,})\s*$", line)
        or line.lstrip().startswith(">")
        or re.match(r"^\s*[-*+]\s+", line)
        or re.match(r"^\s*\d+[.)]\s+", line)
        or line.lstrip().startswith("|")
    )


def _split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _align_of(sep):
    sep = sep.strip()
    left = sep.startswith(":")
    right = sep.endswith(":")
    if left and right:
        return "center"
    if right:
        return "right"
    if left:
        return "left"
    return ""


def _indent_width(line):
    """行首缩进宽度（空格=1，制表符=4），用于列表层级判定。"""
    w = 0
    for ch in line:
        if ch == " ":
            w += 1
        elif ch == "\t":
            w += 4
        else:
            break
    return w


def _collect_list(lines, i, ordered):
    """收集一个列表（支持嵌套）。返回 (items, i)。

    item 形如 {"text": 行内文本, "subs": [{"ordered": bool, "items": [...]}]}。
    以「首个列表项的缩进」为本级基准：更深缩进的列表项递归成子列表（有序/无序
    可混嵌），更深缩进的普通行并入当前项文本（续行）；空行或回到基准缩进以下
    结束本级。旧版把嵌套项静默压平成同级/续行，属内容失真，已修正。
    """
    n = len(lines)
    pat = r"^\s*\d+[.)]\s+(.*)$" if ordered else r"^\s*[-*+]\s+(.*)$"
    base = _indent_width(lines[i])
    items = []
    while i < n:
        m = re.match(pat, lines[i])
        if not m or _indent_width(lines[i]) != base:
            break
        item = {"text": m.group(1), "subs": []}
        items.append(item)
        i += 1
        while i < n and lines[i].strip() != "" and _indent_width(lines[i]) > base:
            sub_ordered = bool(re.match(r"^\s*\d+[.)]\s+", lines[i]))
            if sub_ordered or re.match(r"^\s*[-*+]\s+", lines[i]):
                sub_items, i = _collect_list(lines, i, ordered=sub_ordered)
                item["subs"].append({"ordered": sub_ordered, "items": sub_items})
            else:
                item["text"] += " " + lines[i].strip()
                i += 1
    return items, i


# --------------------------------------------------------------------------- #
# 标题层级归一：报告约定正文从 ## 起（# 留给 frontmatter 主标题）。为避免正文以 ##
# 开头时章节被编成 "0.1"，这里把「文中出现的最浅标题层级」归一为第 1 层，其余层级等量
# 上移。对以 # 开头的文档（如 multi-style 旧样例）base=1，无偏移，行为不变。
# --------------------------------------------------------------------------- #
def _min_heading_level(blocks):
    m = 7
    for b in blocks:
        if b["t"] == "heading":
            m = min(m, b["level"])
        elif b["t"] in ("container", "quote") and b.get("inner"):
            m = min(m, _min_heading_level(b["inner"]))
    return m


def normalize_heading_levels(blocks):
    base = _min_heading_level(blocks)
    if base >= 7 or base <= 1:
        return                     # 无标题，或已从第 1 层开始
    off = base - 1

    def walk(bl):
        for b in bl:
            if b["t"] == "heading":
                b["level"] = max(1, b["level"] - off)
            elif b["t"] in ("container", "quote") and b.get("inner"):
                walk(b["inner"])
    walk(blocks)


# --------------------------------------------------------------------------- #
# 编号阶段：分配编号，构建 label -> 引用文本 的映射
# --------------------------------------------------------------------------- #
def table_caption_number(caption):
    """An existing literal table number takes precedence over automatic numbering."""
    match = re.match(r"^(?:表|Table)\s*(\d+)\s*[:：.．]", caption or "", re.I)
    return match.group(1) if match else None


class Counters:
    def __init__(self, number_sections=True):
        self.number_sections = number_sections
        self.sec = [0, 0, 0, 0, 0, 0]
        self.thm = 0
        self.fig = 0
        self.tab = 0
        self.eq = 0


def assign_numbers(blocks, ctr, labels, anchors):
    """遍历块，写入 .num，并填充 labels{} 与 anchors 计数器。"""
    for b in blocks:
        t = b["t"]
        if t == "heading":
            lvl = b["level"]
            if ctr.number_sections:
                ctr.sec[lvl - 1] += 1
                for k in range(lvl, 6):
                    ctr.sec[k] = 0
                b["num"] = ".".join(str(x) for x in ctr.sec[:lvl] if True)
            b["id"] = _new_anchor("sec", anchors)
            if b.get("label"):
                labels[b["label"]] = ("节", b.get("num"), b["id"])
        elif t == "container":
            kind = b["kind"]
            if kind in FIGURE_KINDS:                 # figure / chart 共用「图」计数器
                ctr.fig += 1
                b["num"] = str(ctr.fig)
                b["id"] = _new_anchor("fig", anchors)
                if b.get("label"):
                    labels[b["label"]] = ("图", b["num"], b["id"])
            elif kind in THEOREM_KINDS:
                ctr.thm += 1
                b["num"] = str(ctr.thm)
                b["id"] = _new_anchor("thm", anchors)
                if b.get("label"):
                    labels[b["label"]] = (THEOREM_NAMES_ZH[kind], b["num"], b["id"])
            else:
                b["id"] = _new_anchor(kind.replace(":", "-"), anchors)
                if b.get("label"):
                    labels[b["label"]] = (kind, None, b["id"])
            assign_numbers(b["inner"], ctr, labels, anchors)
        elif t == "table":
            if b.get("caption") is not None:
                explicit = table_caption_number(b["caption"])
                ctr.tab = max(ctr.tab, int(explicit)) if explicit else ctr.tab + 1
                b["num"] = explicit if explicit else str(ctr.tab)
                b["id"] = _new_anchor("tab", anchors)
                if b.get("label"):
                    labels[b["label"]] = ("表", b["num"], b["id"])
        elif t == "math":
            if b.get("label"):
                ctr.eq += 1
                b["num"] = str(ctr.eq)
                b["id"] = _new_anchor("eq", anchors)
                labels[b["label"]] = ("公式", b["num"], b["id"])
        elif t == "quote":
            assign_numbers(b["inner"], ctr, labels, anchors)


def _new_anchor(prefix, anchors):
    anchors[prefix] = anchors.get(prefix, 0) + 1
    return f"{prefix}-{anchors[prefix]}"


# --------------------------------------------------------------------------- #
# 行内渲染（粗体/斜体/代码/链接/图片/公式/交叉引用）
# --------------------------------------------------------------------------- #
def render_inline(text, labels):
    stash = []

    def keep(s):
        stash.append(s)
        return f"\x00{len(stash) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: keep("<code>" + html.escape(m.group(1)) + "</code>"), text)
    # 行内公式：仿 Pandoc 规则收紧边界——开 $ 右侧、闭 $ 左侧必须是非空白，且闭 $ 后
    # 不能紧跟数字，避免「价格从 $5 涨到 $8」被误判成公式；`\$` 是字面美元符转义。
    # TeX 内容做 html 转义（a < b、& 不再破坏 DOM；MathJax 读 DOM 文本，实体已还原）。
    text = text.replace(r"\$", "\x01")
    text = re.sub(
        r"\$(?![\s$])([^$\n]+?)(?<!\s)\$(?!\d)",
        lambda m: keep('<span class="math-inline">\\('
                       + html.escape(m.group(1).replace("\x01", "\\$")) + "\\)</span>"),
        text,
    )
    text = text.replace("\x01", "$")

    text = html.escape(text, quote=False)

    text = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)\)",
        lambda m: '<img src="%s" alt="%s">' % (m.group(2).replace('"', "&quot;"), m.group(1)),
        text,
    )

    def ref(m):
        lab = m.group(1)
        if lab in labels:
            kind, num, anchor = labels[lab]
            if num is None:
                shown = kind
            elif kind == "节":
                shown = f"第 {num} 节"
            else:
                shown = f"{kind} {num}"
            return f'<a class="xref" href="#{anchor}">{shown}</a>'
        return f'<span class="xref-broken">[#{lab}]</span>'
    text = re.sub(r"\[#([\w:-]+)\]", ref, text)

    # 溯源链接 [ID](url) → <a class="ref" href="url" rel="noopener" target="_blank">[ID]</a>
    # 与交叉引用 .xref 区分：所有外链 markdown 链接均为溯源引用，统一打 .ref、
    # 显示文本加中括号、新标签打开；配色由主题变量 --ref-color 控制。直接使用原文
    # 简称（不改名、不重编号），与 replace_refs.py 透传的 [ID](url) 写作契约一致。
    # 用 keep() 暂存整段 <a>，避免后续斜体/粗体正则误吃 target="_blank" 里的下划线。
    def cite_link(m):
        link_text = m.group(1)
        url = m.group(2).replace('"', "&quot;")
        display = link_text.strip()
        #if not display.startswith('['):

        # if not display.startswith('[') and (display.isdigit() or len(display) <= 3):
        #     display = f'[{display}]'

        # 锚文本不带尾随空格：带下划线的主题不会拖出一截多余下划线，
        # 相邻引用的间距交由 CSS 控制。
        return keep(f'<a class="ref" href="{url}" rel="noopener" target="_blank">{display}</a>')
    # text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", cite_link, text)
    text = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\(([^)\s]+)\)", cite_link, text)

    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!_)_([^_\n]+)_(?!_)", r"<em>\1</em>", text)

    for idx, s in enumerate(stash):
        text = text.replace(f"\x00{idx}\x00", s)
    return text


# --------------------------------------------------------------------------- #
# 块渲染 -> HTML
# --------------------------------------------------------------------------- #
def render_blocks(blocks, labels, ctx):
    out = []
    for b in blocks:
        out.append(render_block(b, labels, ctx))
    return "\n".join(x for x in out if x)


def render_block(b, labels, ctx):
    t = b["t"]

    if t == "heading":
        lvl = b["level"]
        num = b.get("num")
        prefix = f'<span class="secnum">{num}</span> ' if num else ""
        inner = render_inline(b["text"], labels)
        return f'<h{lvl} id="{b["id"]}">{prefix}{inner}</h{lvl}>'

    if t == "para":
        return f"<p>{render_inline(b['text'], labels)}</p>"

    if t == "code":
        return f'<pre class="code"><code>{html.escape(b["text"])}</code></pre>'

    if t == "hr":
        return "<hr>"

    if t == "ulist":
        return f"<ul>{_render_list_items(b['items'], labels)}</ul>"

    if t == "olist":
        return f"<ol>{_render_list_items(b['items'], labels)}</ol>"

    if t == "quote":
        return f'<blockquote>{render_blocks(b["inner"], labels, ctx)}</blockquote>'

    if t == "math":
        ctx["has_math"] = True
        num = b.get("num")
        tag = f'<span class="eqnum">({num})</span>' if num else ""
        anchor = f' id="{b["id"]}"' if b.get("id") else ""
        # TeX 做 html 转义：a < b、& 等不再破坏 DOM；MathJax 读 DOM 文本，实体已还原。
        return f'<div class="math-block"{anchor}>\\[{html.escape(b["tex"])}\\]{tag}</div>'

    if t == "table":
        return render_table(b, labels)

    if t == "container":
        return render_container(b, labels, ctx)

    return ""


def _render_list_items(items, labels):
    """渲染列表项（含嵌套子列表）。兼容旧的纯字符串 item。"""
    out = []
    for it in items:
        if isinstance(it, str):
            out.append(f"<li>{render_inline(it, labels)}</li>")
            continue
        subs = "".join(
            "<{tag}>{inner}</{tag}>".format(
                tag="ol" if s["ordered"] else "ul",
                inner=_render_list_items(s["items"], labels),
            )
            for s in it["subs"]
        )
        out.append(f"<li>{render_inline(it['text'], labels)}{subs}</li>")
    return "".join(out)


def render_table(b, labels):
    aligns = b.get("aligns", [])

    def cells(row, tag):
        c = []
        for j, val in enumerate(row):
            a = aligns[j] if j < len(aligns) else ""
            style = f' style="text-align:{a}"' if a else ""
            c.append(f"<{tag}{style}>{render_inline(val, labels)}</{tag}>")
        return "".join(c)

    head = f"<thead><tr>{cells(b['header'], 'th')}</tr></thead>"
    body = "".join(f"<tr>{cells(r, 'td')}</tr>" for r in b["rows"])
    cap = ""
    if b.get("caption") is not None:
        num = b.get("num")
        label = f'<span class="tabnum">表 {num}.</span> ' if num and not table_caption_number(b["caption"]) else ""
        cap = f"<caption>{label}{render_inline(b['caption'], labels)}</caption>"
    anchor = f' id="{b["id"]}"' if b.get("id") else ""
    # 包裹 .table-scroll：窄表正常铺满，宽表（列多/长 token）横向滚动而不撑破正文宽度。
    return f'<div class="table-scroll"><table{anchor}>{cap}{head}<tbody>{body}</tbody></table></div>'


# --- 领域块辅助 ----------------------------------------------------------- #
def _first_word(s):
    """把 'risk-high 关键风险' 拆成 ('risk-high', '关键风险')。"""
    if not s:
        return None, ""
    parts = s.split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def _extract_chart_option(inner):
    """从 chart 容器的内部块里找出 JSON option。

    返回 (option_dict_or_None, raw_text)。约定 option 写在 ```json 围栏内；
    解析成功后剥离 title 组件（图表标题由围栏头 :::chart 标题 提供，避免重复）。
    """
    raw = None
    for child in inner:
        if child["t"] == "code":
            raw = child["text"]
            break
    if raw is None:
        return None, ""
    try:
        opt = json.loads(raw)
    except Exception as e:            # 解析失败：保留原文交给前端兜底，同时告警
        print(f"[chart] option 不是合法 JSON，已原样内联: {e}", file=sys.stderr)
        return None, raw
    if isinstance(opt, dict):
        opt.pop("title", None)        # 标题交给 .chart-title，option 里不再重复
    return opt, raw


def render_container(b, labels, ctx):
    kind = b["kind"]
    anchor = f' id="{b["id"]}"' if b.get("id") else ""

    # --- 图表：ECharts option 画布 + 内联 option（配色由前端从主题变量注入） --- #
    if kind == "chart":
        ctx["has_chart"] = True
        ctx["chart_seq"] = ctx.get("chart_seq", 0) + 1
        cid = f"chart-canvas-{ctx['chart_seq']}"
        opt, raw = _extract_chart_option(b["inner"])
        payload = json.dumps(opt, ensure_ascii=False) if opt is not None else (raw or "{}")
        # 防 </script> 提前闭合内联 JSON 标签；JSON 字符串里 \/ 与 / 等价，语义不变。
        payload = payload.replace("</", "<\\/")
        num = b.get("num")
        cap_label = f'<span class="fignum">图 {num}.</span> ' if num else ""
        title_txt = render_inline(b["title"], labels) if b.get("title") else ""
        title_html = f'<p class="chart-title">{cap_label}{title_txt}</p>' if (num or title_txt) else ""
        # option JSON 放进 <script type="application/json">，避免属性转义问题。
        return (f'<figure class="chart-figure"{anchor}>'
                f'{title_html}'
                f'<div class="chart" id="{cid}"></div>'
                f'<script type="application/json" data-chart="{cid}">{payload}</script>'
                f'</figure>')

    # --- 静态图（图片） --- #
    if kind == "figure":
        num = b.get("num")
        cap_label = f'<span class="fignum">图 {num}.</span> ' if num else ""
        imgs, caption_bits = [], []
        img_re = r"!\[[^\]]*\]\([^)\s]+\)"
        for child in b["inner"]:
            if child["t"] == "para":
                txt = child["text"]
                for im in re.findall(img_re, txt):
                    imgs.append(render_inline(im, labels))
                rest = re.sub(img_re, "", txt).strip()
                if rest:
                    caption_bits.append(f"<p>{render_inline(rest, labels)}</p>")
            else:
                caption_bits.append(render_block(child, labels, ctx))
        cap = ""
        if caption_bits or num:
            cap = f'<figcaption>{cap_label}{"".join(caption_bits)}</figcaption>'
        return f'<figure class="figure"{anchor}>{"".join(imgs)}{cap}</figure>'

    # --- 定理族 --- #
    if kind in THEOREM_KINDS:
        num = b.get("num")
        inner_html = render_blocks(b["inner"], labels, ctx)
        title = f' ({render_inline(b["title"], labels)})' if b.get("title") else ""
        head = f'<span class="thm-head">{THEOREM_NAMES_ZH[kind]} {num}.</span>{title}'
        return (f'<div class="theorem-block {kind}"{anchor}>'
                f'<p class="thm-title">{head}</p>{inner_html}</div>')

    if kind in PROOF_KINDS:
        inner_html = render_blocks(b["inner"], labels, ctx)
        return (f'<div class="proof"{anchor}>'
                f'<p class="proof-title">证明.</p>{inner_html}'
                f'<span class="qed">□</span></div>')

    # --- KPI 卡片：管道字段  标签 | 数值 | 变化 | 趋势(up/down/flat) --- #
    if kind == "kpi-card":
        fields = []
        rest_blocks = []
        for child in b["inner"]:
            if not fields and child["t"] == "para":
                fields = [x.strip() for x in child["text"].split("|")]
            else:
                rest_blocks.append(child)
        label = fields[0] if len(fields) > 0 else ""
        value = fields[1] if len(fields) > 1 else ""
        delta = fields[2] if len(fields) > 2 else ""
        trend = fields[3].lower() if len(fields) > 3 and fields[3] else ""
        if not trend and delta:                        # 未显式给趋势时从 +/- 推断
            d = delta.strip()
            trend = "up" if d.startswith("+") else ("down" if d.startswith(("-", "−")) else "flat")
        trend = trend if trend in ("up", "down", "flat") else "flat"
        parts = [f'<div class="kpi-value">{render_inline(value, labels)}</div>',
                 f'<div class="kpi-label">{render_inline(label, labels)}</div>']
        if delta:
            parts.append(f'<div class="kpi-delta kpi-{trend}">{render_inline(delta, labels)}</div>')
        if rest_blocks:
            parts.append(f'<div class="kpi-note">{render_blocks(rest_blocks, labels, ctx)}</div>')
        return f'<div class="kpi-card kpi-trend-{trend}"{anchor}>{"".join(parts)}</div>'

    # --- 风险条款卡：::: clause-card risk-high 标题 --- #
    if kind == "clause-card":
        lvl, title = _first_word(b.get("title") or "")
        inner_html = render_blocks(b["inner"], labels, ctx)
        cls = "clause-card"
        if lvl in RISK_LEVELS:
            cls += f" {lvl}"                           # 等级由卡片左边框色表达，不输出文字徽章
        else:                                          # 首词不是风险等级 → 整体当标题
            title = (b.get("title") or "")
        head = ""
        if title:
            head = f'<p class="clause-head">{render_inline(title, labels)}</p>'
        return f'<div class="{cls}"{anchor}>{head}{inner_html}</div>'

    # --- 内容盒：核心发现 / 研究方法 / 行动建议 / 局限 --- #
    if kind in BOX_TITLES:
        inner_html = render_blocks(b["inner"], labels, ctx)
        title = render_inline(b["title"], labels) if b.get("title") else BOX_TITLES[kind]
        return (f'<div class="content-box {kind}"{anchor}>'
                f'<p class="box-title">{title}</p>{inner_html}</div>')

    # --- 方案对比：method-card（含 pros/cons） --- #
    if kind == "method-card":
        title = render_inline(b["title"], labels) if b.get("title") else ""
        head = f'<p class="method-title">{title}</p>' if title else ""
        inner_html = render_blocks(b["inner"], labels, ctx)
        return f'<div class="method-card"{anchor}>{head}{inner_html}</div>'

    if kind in PROSCONS_KINDS:
        inner_html = render_blocks(b["inner"], labels, ctx)
        cls = "method-pros" if kind == "pros" else "method-cons"
        head = f'<p class="proscons-title">{PROSCONS_TITLE[kind]}</p>'
        return f'<div class="{cls}"{anchor}>{head}{inner_html}</div>'

    # --- 技术流程 --- #
    if kind in FLOW_KINDS:
        inner_html = render_blocks(b["inner"], labels, ctx)
        return f'<div class="tech-flow"{anchor}>{inner_html}</div>'

    if kind in NODE_KINDS:
        title = render_inline(b["title"], labels) if b.get("title") else ""
        head = f'<p class="tech-node-title">{title}</p>' if title else ""
        inner_html = render_blocks(b["inner"], labels, ctx)
        return f'<div class="tech-node"{anchor}>{head}{inner_html}</div>'

    if kind in ARROW_KINDS:
        return '<div class="tech-arrow" aria-hidden="true"></div>'

    # --- 布局包裹：kpi-grid / method-grid --- #
    if kind in GRID_KINDS:
        inner_html = render_blocks(b["inner"], labels, ctx)
        return f'<div class="{kind}"{anchor}>{inner_html}</div>'

    # --- 通用提示框 callout（note/warning/info/tip/takeaway/summary…） --- #
    inner_html = render_blocks(b["inner"], labels, ctx)
    title = ""
    if b.get("title"):
        title = f'<p class="callout-title">{render_inline(b["title"], labels)}</p>'
    return f'<div class="{kind} callout"{anchor}>{title}{inner_html}</div>'


# --------------------------------------------------------------------------- #
# 文档组装
# --------------------------------------------------------------------------- #
MATHJAX = (
    '<script>window.MathJax={tex:{inlineMath:[["\\\\(","\\\\)"]],'
    'displayMath:[["\\\\[","\\\\]"]]},svg:{fontCache:"global"}};</script>'
    '<script src="https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.2/es5/tex-svg.min.js" async></script>'
)

# ECharts：库从 CDN 引入（非 async，保证在 init 脚本前就绪）；init 脚本在
# DOMContentLoaded 时把每个 <div class="chart"> 与其相邻的 option JSON 配对渲染，
# 并从主题 CSS 变量（--chart-1..8 / --color-text / --color-muted / --color-rule）
# 注入配色，从而实现「换主题 → 图表配色随之改变」，且 option 里不硬编码颜色。
ECHARTS = (
    '<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>\n'
    '<script>(function(){\n'
    '  function cssvar(s,n,d){var v=s.getPropertyValue(n).trim();return v||d;}\n'
    '  function palette(s){var out=[];for(var i=1;i<=8;i++){var v=s.getPropertyValue("--chart-"+i).trim();if(v)out.push(v);}return out;}\n'
    '  function themeColor(opt,s){\n'
    '    var text=cssvar(s,"--color-text","#222"),muted=cssvar(s,"--color-muted","#666"),rule=cssvar(s,"--color-rule","#ccc");\n'
    '    var pal=palette(s);\n'
    '    if(pal.length&&!opt.color)opt.color=pal;\n'
    '    opt.textStyle=opt.textStyle||{};if(!opt.textStyle.color)opt.textStyle.color=text;\n'
    '    opt.backgroundColor=opt.backgroundColor||"transparent";\n'
    '    function axis(a){if(!a)return;var arr=Array.isArray(a)?a:[a];arr.forEach(function(x){\n'
    '      x.axisLine=x.axisLine||{};x.axisLine.lineStyle=x.axisLine.lineStyle||{};if(!x.axisLine.lineStyle.color)x.axisLine.lineStyle.color=rule;\n'
    '      x.axisLabel=x.axisLabel||{};if(!x.axisLabel.color)x.axisLabel.color=muted;\n'
    '      x.splitLine=x.splitLine||{};x.splitLine.lineStyle=x.splitLine.lineStyle||{};if(!x.splitLine.lineStyle.color)x.splitLine.lineStyle.color=rule;});}\n'
    '    axis(opt.xAxis);axis(opt.yAxis);\n'
    '    if(opt.legend){var lg=Array.isArray(opt.legend)?opt.legend:[opt.legend];lg.forEach(function(l){l.textStyle=l.textStyle||{};if(!l.textStyle.color)l.textStyle.color=muted;});}\n'
    '    return opt;\n'
    '  }\n'
    '  function render(){\n'
    '    if(!window.echarts)return;\n'
    '    var s=getComputedStyle(document.documentElement);\n'
    '    var charts=[];\n'
    '    document.querySelectorAll("script[data-chart]").forEach(function(sc){\n'
    '      var el=document.getElementById(sc.getAttribute("data-chart"));if(!el)return;\n'
    '      var opt;try{opt=JSON.parse(sc.textContent);}catch(e){return;}\n'
    '      var ch=echarts.init(el);ch.setOption(themeColor(opt,s));charts.push(ch);\n'
    '    });\n'
    '    window.addEventListener("resize",function(){charts.forEach(function(c){c.resize();});});\n'
    '  }\n'
    '  if(document.readyState!=="loading")render();else document.addEventListener("DOMContentLoaded",render);\n'
    '})();</script>'
)


def build_html(meta, body_html, css_texts, css_hrefs, has_math, has_chart, title):
    title_block = [f'<h1 class="doc-title">{render_inline(meta.get("title", title), {})}</h1>']
    if meta.get("subtitle"):
        title_block.append(f'<p class="doc-subtitle">{render_inline(meta["subtitle"], {})}</p>')
    byline = []
    if meta.get("author"):
        byline.append(f'<span class="doc-author">{render_inline(meta["author"], {})}</span>')
    if meta.get("date"):
        byline.append(f'<span class="doc-date">{render_inline(meta["date"], {})}</span>')
    if byline:
        title_block.append(f'<p class="doc-byline">{" &middot; ".join(byline)}</p>')

    abstract = ""
    if meta.get("abstract"):
        paras = [re.sub(r"\s+", " ", p.strip()) for p in meta["abstract"].split("\n\n") if p.strip()]
        ab = "".join(f"<p>{render_inline(p, {})}</p>" for p in paras)
        abstract = f'<div class="abstract"><p class="abstract-title">摘要</p>{ab}</div>'

    # 行内公式兜底：块级 $$ 在渲染时置位 has_math，行内 $…$ 由 render_inline 生成、
    # 拿不到 ctx，这里统一按输出补检——只写行内公式的文档同样注入 MathJax。
    if not has_math:
        has_math = any(
            'class="math-inline"' in s
            for s in (body_html, abstract, "".join(title_block))
        )

    head = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{html.escape(title)}</title>",
    ]
    if css_texts is not None:                 # 内联：合并 core + theme + polish (+ extra)
        head.append("<style>\n" + "\n\n".join(css_texts) + "\n</style>")
    else:                                     # 外链：逐个 <link>
        for href in css_hrefs:
            head.append(f'<link rel="stylesheet" href="{html.escape(href)}">')
    if has_math:
        head.append(MATHJAX)

    tail = ECHARTS if has_chart else ""       # 图表脚本放 body 末尾，画布已存在

    return (
        "<!DOCTYPE html>\n<html lang=\"" + html.escape(meta.get("lang", "zh-CN")) + "\">\n<head>\n"
        + "\n".join(head)
        + "\n</head>\n<body>\n<article class=\"report\">\n<header class=\"doc-header\">\n"
        + "\n".join(title_block)
        + "\n</header>\n"
        + abstract
        + '\n<div class="doc-body">\n'
        + body_html
        + "\n</div>\n</article>\n"
        + tail
        + "\n</body>\n</html>\n"
    )


# --------------------------------------------------------------------------- #
# 命令行接口
# --------------------------------------------------------------------------- #
def _iter_style_files():
    """递归遍历 styles/ 下所有 .css（跳过下划线开头的内部文件），产出 (name, path)。

    目录与文件名都排序遍历，保证解析顺序确定（与 os.walk 的平台顺序无关）。
    """
    for root, dirs, files in os.walk(STYLES_DIR):
        dirs.sort()
        for f in sorted(files):
            if f.endswith(".css") and not f.startswith("_"):
                yield f[:-4], os.path.join(root, f)


def list_styles():
    if not os.path.isdir(STYLES_DIR):
        print("（没有找到 styles 目录）")
        return
    items = sorted(_iter_style_files(), key=lambda x: x[0])
    if not items:
        print("（styles 目录下没有可用样式）")
        return
    print("可用样式（主题名，可按 --style 使用）：")
    for name, path in items:
        rel = os.path.relpath(path, STYLES_DIR)
        print(f"  - {name:<22} {rel}")


def resolve_css(style):
    """style 可以是主题名（在 styles/ 下递归按文件名解析），也可以是某个 .css 的路径。

    同名主题出现在多个位置时不再静默取第一个：告警并使用排序后最先的路径。
    """
    if style.endswith(".css") and os.path.isfile(style):
        return style
    matches = sorted(path for name, path in _iter_style_files() if name == style)
    if len(matches) > 1:
        rels = [os.path.relpath(p, STYLES_DIR) for p in matches]
        print(f"[styles] 警告：主题名 '{style}' 命中 {len(matches)} 个文件："
              f"{', '.join(rels)}；使用 {rels[0]}。请重命名消除歧义。", file=sys.stderr)
    if matches:
        return matches[0]
    sys.exit(f"错误：找不到样式 '{style}'。试试 --list-styles。")


def main():
    ap = argparse.ArgumentParser(description="用语义化 Markdown 生成带样式的 HTML 报告。")
    ap.add_argument("input", nargs="?", help="输入的 .md 文件")
    ap.add_argument("--style", default=None, help="主题名（见 --list-styles）或某个 .css 的路径")
    ap.add_argument("--extra-css", default=None,
                    help="叠加在基础样式之后的额外 .css（用于每次请求的小幅覆盖）")
    ap.add_argument("-o", "--output", default=None, help="输出的 .html（默认：<输入名>.html）")
    ap.add_argument("--inline", action="store_true",
                    help="把所有 CSS 内联进单个可独立分发的文件（用于分享/交付）")
    ap.add_argument("--list-styles", action="store_true", help="列出可用样式后退出")
    args = ap.parse_args()

    if args.list_styles:
        list_styles()
        return

    if not args.input:
        ap.error("需要一个输入的 .md 文件（或使用 --list-styles）")

    with open(args.input, "r", encoding="utf-8") as f:
        raw = f.read()

    meta, body = split_frontmatter(raw)
    style = args.style or meta.get("style") or meta.get("theme") or "swiss-brief"
    css_path = resolve_css(style)

    number_sections = str(meta.get("numbering", "true")).lower() not in ("false", "no", "0")

    lines = body.split("\n")
    blocks = parse_blocks(lines)
    normalize_heading_levels(blocks)      # 正文以 ## 起时，归一为第 1 层，避免 "0.1"

    ctr = Counters(number_sections=number_sections)
    labels, anchors = {}, {}
    assign_numbers(blocks, ctr, labels, anchors)

    ctx = {"has_math": False, "has_chart": False}
    body_html = render_blocks(blocks, labels, ctx)
    if not ctx["has_math"] and 'class="math-inline"' in body_html:
        ctx["has_math"] = True        # 行内公式同样触发 MathJax（build_html 内另有兜底）

    title = meta.get("title", os.path.splitext(os.path.basename(args.input))[0])
    out_path = args.output or (os.path.splitext(args.input)[0] + ".html")
    out_dir = os.path.dirname(os.path.abspath(out_path))

    # 组装样式清单：共享 core → 主题 → 通用打磨层 polish → 可选 extra。
    css_files = []
    if os.path.isfile(CORE_CSS):
        css_files.append(CORE_CSS)
    css_files.append(css_path)
    if os.path.isfile(POLISH_CSS):
        css_files.append(POLISH_CSS)
    if args.extra_css:
        if not os.path.isfile(args.extra_css):
            # 不再静默忽略：拼错路径产出「没有微调的报告」是最难察觉的失败方式。
            sys.exit(f"错误：--extra-css 文件不存在：{args.extra_css}")
        css_files.append(args.extra_css)

    if args.inline:
        css_texts = []
        for p in css_files:
            with open(p, "r", encoding="utf-8") as f:
                css_texts.append(f"/* ---- {os.path.basename(p)} ---- */\n" + f.read())
        doc = build_html(meta, body_html, css_texts, None, ctx["has_math"], ctx["has_chart"], title)
    else:
        hrefs = [os.path.relpath(p, out_dir) for p in css_files]
        doc = build_html(meta, body_html, None, hrefs, ctx["has_math"], ctx["has_chart"], title)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)

    print(f"已写入 {out_path}  （样式：{style}"
          + (f" + {os.path.basename(args.extra_css)}" if args.extra_css else "")
          + ("，已内联" if args.inline else "")
          + ("，含公式" if ctx["has_math"] else "")
          + ("，含图表" if ctx["has_chart"] else "") + "）")


if __name__ == "__main__":
    main()
