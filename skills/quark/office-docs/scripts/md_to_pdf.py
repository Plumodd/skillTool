#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown → PDF（简单快速版）

链路: md → python-markdown → HTML → PyMuPDF Story(write_with_links) → PDF

特性:
  - 字体: 微软雅黑(系统探测, Windows Fonts / macOS Office DFonts / 用户字体目录),
          找不到时回退 skill 自带普惠体; 全文纯黑 #000
  - 标题层级: h1~h6 字号递减、加粗
  - 表格: 带边框渲染
  - 代码块: Pygments 语法高亮(内联样式), 缺失 pygments 静默降级
  - 默认主题对齐 md 预览视觉: 内联代码灰片/引用块灰底左边界/表头着色
  - 超链接: 所有 markdown 链接 [text](url) 渲染为右上角小标(sup) + 可点击 PDF 超链接
  - 换页优化: 渲染→诊断→注入 page-break-before→重渲染 闭环,
    避免标题孤行于页尾 / 表格跨页只留线框残片
  - 内嵌字体子集化 + deflate 压缩
  - 双档引擎: 默认 auto = mupdf(PyMuPDF Story) 档, insert_text 直接内嵌 TrueType/OTF 子集,
    无 Type3、纯黑、体积小、阅读器兼容性最好;
    --engine browser 为显式高保真档(Chromium print-to-pdf, 1:1 复刻预览装饰: 圆角/行号/代码语言栏),
    但其 Skia 后端一律输出 Type3 字体(不内嵌字体子集, 换任何字体都一样), WPS/macOS 预览等
    对 Type3 兼容差, 会出现"首帧/缩略图偏浅、完全解析后变深", 故不作默认;
    需高保真且用 Adobe/Chrome 打开时再显式指定。browser 档三级探测(不锁版本; 兼容 macOS/Windows):
    Python playwright → Node playwright(自身/兄弟 data-visualization 共享) → 首跑自动 npm install

用法:
  python3 md_to_pdf.py <input.md> <output.pdf> [--title "文档标题"] [--font-size 11]
                  [--engine auto|mupdf|browser]

stdout JSON: {"status": "ok", "output": "...", "pages": N, "font": "...", "links": N,
              "engine": "mupdf|browser"}
退出码: 0 成功; 1 参数/读取错误; 2 渲染失败。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

# ─────────────────────────────────────────────
# 中文字体探测：优先系统微软雅黑，依次回退 Noto CJK / 文泉驿 / 宋体
# 技能库内不捆绑字体文件，全部走宿主系统字体（见 references/fonts-and-cjk.md）
# ─────────────────────────────────────────────
_CJK_REG_NAMES = ("msyh", "NotoSansCJK", "NotoSansSC", "wqy-microhei", "wqy-zenhei", "simsun", "songti")
_CJK_BOLD_NAMES = ("msyhbd", "NotoSansCJK-Bold", "NotoSansSC-Bold", "wqy-microhei", "wqy-zenhei")


def _system_font_dirs() -> list:
    """宿主系统字体目录（只读探测，不写入库内）。"""
    dirs = []
    if sys.platform == "win32":
        win_fonts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
        dirs += [win_fonts]
    elif sys.platform == "darwin":
        dirs += [Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
        dirs += [
            Path("/Applications") / f"Microsoft {app}.app" / "Contents/Resources/DFonts"
            for app in ("Word", "Excel", "PowerPoint", "Outlook")
        ]
    else:
        dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                 Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
    return [d for d in dirs if d.exists()]


def _yahei_candidates() -> tuple:
    """返回 (regular, bold) 候选路径列表。"""
    reg, bold = [], []
    for d in _system_font_dirs():
        for ext in ("*.ttc", "*.ttf", "*.otf"):
            for h in sorted(d.rglob(ext)):
                low = h.name.lower()
                if any(n.lower() in low for n in _CJK_BOLD_NAMES):
                    bold.append(h)
                elif any(n.lower() in low for n in _CJK_REG_NAMES):
                    reg.append(h)
    return reg, bold


def _pick_font() -> tuple:
    """返回 (font_name, regular_path, bold_path)。"""
    reg_list, bold_list = _yahei_candidates()
    regular = next((p for p in reg_list if p.exists()), None)
    bold = next((p for p in bold_list if p.exists()), None) or regular
    if regular:
        return "CJK-System", regular, bold
    raise RuntimeError("未在宿主系统找到可用中文字体，请安装 Noto Sans CJK / 微软雅黑 / 文泉驿等 CJK 字体")


# ─────────────────────────────────────────────
# md → HTML（python-markdown 单级解析）
# ─────────────────────────────────────────────
def md_to_html(md_text: str, highlight: bool = True) -> str:
    try:
        import markdown
    except ImportError:
        raise RuntimeError("缺少 python-markdown, 请先: pip install markdown") from None
    # 语法高亮: pygments 可用时走 codehilite 内联样式(MuPDF Story 认内联 color),
    # 缺失时静默降级为普通 <pre><code>; browser 档不用 codehilite(走 _browser_highlight)
    if highlight:
        try:
            import pygments  # noqa: F401
            exts = ["tables", "fenced_code", "sane_lists", "nl2br", "codehilite"]
            cfgs = {"codehilite": {"noclasses": True, "guess_lang": False}}
        except ImportError:
            exts = ["tables", "fenced_code", "sane_lists", "nl2br"]
            cfgs = {}
    else:
        exts = ["tables", "fenced_code", "sane_lists", "nl2br"]
        cfgs = {}
    return markdown.markdown(
        md_text,
        extensions=exts,
        extension_configs=cfgs,
        output_format="html",
    )


def _links_to_sup(html: str) -> tuple:
    """给每个 <a> 注入唯一 id(供 element_positions 精确定位), 返回 (html, 链接数)。"""
    count = 0

    def _add_id(m):
        nonlocal count
        count += 1
        return f'<a id="ql{count}" '

    html = re.sub(r"<a ", _add_id, html)
    return html, count


def _inject_block_ids(html: str) -> tuple:
    """给标题/表格/表格题注注入唯一 id, 供换页诊断定位。

    返回 (html, cap_of_table): cap_of_table[table_id] = 紧邻其前的题注段 id。
    """
    counter = {"hd": 0, "tb": 0, "cp": 0}

    def _inj(prefix: str):
        def _sub(m):
            counter[prefix] += 1
            return f"<{m.group(1)} id=\"{prefix}{counter[prefix]}\"{m.group(2)}>"
        return _sub

    # 标题 / 表格
    html = re.sub(r"<(h[1-6])((?:[^>\"]|\"[^\"]*\")*)>", _inj("hd"), html)
    html = re.sub(r"<(table)((?:[^>\"]|\"[^\"]*\")*)>", _inj("tb"), html)
    # 题注段: <p>[<strong>|<b>]表N：...(group2 是内容, 需原样保留)
    def _sub_cp(m):
        counter["cp"] += 1
        return f'<p id="cp{counter["cp"]}"{m.group(1)}>{m.group(2)}'

    html = re.sub(
        r"<p((?:[^>\"]|\"[^\"]*\")*)>((?:<strong>|<b>|<em>)?\s*表\s*\d+)",
        _sub_cp, html)
    cap_of_table = {}
    for m in re.finditer(
            r"<p[^>]*\bid=\"cp(\d+)\"[^>]*>.*?</p>\s*<table\b[^>]*\bid=\"tb(\d+)\"",
            html, re.S):
        cap_of_table[f"tb{m.group(2)}"] = f"cp{m.group(1)}"
    return html, cap_of_table


def _apply_page_breaks(html: str, break_ids) -> str:
    """给指定 id 的元素注入 page-break-before(MuPDF Story 仅支持该换页属性)。"""
    for eid in break_ids:
        html = html.replace(
            f'id="{eid}"', f'id="{eid}" style="page-break-before: always"')
    return html


def _resolve_local_images(html: str, md_dir: Path) -> str:
    """相对路径图片转绝对路径, 便于 Story 通过 archive 读取。"""
    def _fix(m):
        src = m.group(1)
        if re.match(r"^(https?:|data:|/)", src):
            return m.group(0)
        p = (md_dir / src).resolve()
        return m.group(0).replace(src, str(p))

    return re.sub(r'<img[^>]*\ssrc="([^"]+)"', _fix, html)


# ─────────────────────────────────────────────
# 排版 CSS：雅黑 + 纯黑 + 左对齐 + 表格边框
# ─────────────────────────────────────────────
_CSS_TEMPLATE = """
@font-face { font-family: FR; src: url(_regular_font_); }
@font-face { font-family: FB; src: url(_bold_font_); }
body { font-family: FR, sans-serif; color: #000000; font-size: %(size)spt;
       line-height: 1.7; text-align: left; }
h1, h2, h3, h4, h5, h6 { font-family: FB, FR, sans-serif; color: #000000;
       line-height: 1.35; text-align: left; margin: 14px 0 8px 0; }
h1 { font-size: 20pt; } h2 { font-size: 16pt; } h3 { font-size: 13.5pt; }
h4, h5, h6 { font-size: 12pt; }
p { margin: 6px 0; }
strong, b { font-family: FB, FR, sans-serif; color: #000000; }
a { color: #1a5fb4; font-size: 7pt; text-decoration: underline; }
code, pre { font-family: Courier, FR; font-size: 9.5pt; }
/* 内联代码灰底小片(对齐 md 预览视觉); 块级 pre 内不加片 */
p code, li code, td code, th code, blockquote code, h1 code, h2 code, h3 code {
    background-color: #efefef; padding: 1px 5px; }
pre { background-color: #f6f8fa; border: 1px solid #e2e2e2; padding: 10px; margin: 8px 0; }
/* 注意: border-collapse: collapse 会触发 MuPDF Story 跨页表格伪影
   (表头背景色块画到错误位置), 必须用 separate + border-spacing:0 + 单边框模拟单线网格。*/
table { border-collapse: separate; border-spacing: 0; width: 100%%; margin: 10px 0;
        border-top: 1px solid #888888; border-left: 1px solid #888888; }
th, td { border-right: 1px solid #888888; border-bottom: 1px solid #888888;
         padding: 5px 8px; color: #000000; text-align: left; }
th { font-family: FB, FR, sans-serif; background-color: #f0f0f0; }
blockquote { border-left: 4px solid #d0d0d0; background-color: #f7f7f7;
             color: #444444; margin: 10px 0; padding: 8px 12px; }
ul, ol { margin: 6px 0; padding-left: 22px; }
li { margin: 2px 0; }
img { max-width: 100%%; }
hr { border: none; border-top: 1px solid #cccccc; margin: 12px 0; }
"""


# ─────────────────────────────────────────────
# 高保真档: browser 引擎 (Playwright Chromium print-to-pdf)
# 1:1 复刻预览装饰(圆角/行号/代码语言栏); 引擎缺失/失败回退 mupdf 档
# ─────────────────────────────────────────────
_CSS_BROWSER = """
body { font-family: "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", sans-serif;
       color: #111111; font-size: %(size)spt; line-height: 1.75; text-align: left; }
h1, h2, h3, h4, h5, h6 { line-height: 1.35; margin: 18px 0 10px 0; break-after: avoid-page; }
h1 { font-size: 20pt; } h2 { font-size: 16pt; } h3 { font-size: 13.5pt; } h4, h5, h6 { font-size: 12pt; }
p { margin: 7px 0; }
a { color: #1a5fb4; font-size: 0.7em; vertical-align: super; text-decoration: underline; }
code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, "Courier New", monospace;
       font-size: 0.88em; background-color: #f0f0f0; border-radius: 4px; padding: 2px 6px; }
.codehilite { background-color: #f6f8fa; border: 1px solid #e3e3e3; border-radius: 6px;
              padding: 10px 12px; margin: 12px 0; }
.codehilite::before { content: attr(data-lang); display: block; color: #888888;
                      font-size: 9pt; margin-bottom: 6px;
                      font-family: ui-monospace, Menlo, Consolas, monospace; }
.codehilite[data-lang=""]::before { display: none; }
.codehilite pre { margin: 0; background: transparent; border: none; padding: 0;
                  white-space: pre-wrap; word-break: break-all; counter-reset: ln; }
.codehilite code { background: transparent; padding: 0; font-size: 9.5pt; }
.cl { display: block; counter-increment: ln; position: relative; padding-left: 2.8em; }
.cl::before { content: counter(ln); position: absolute; left: 0; width: 2.2em;
              text-align: right; color: #999999; }
table { border-collapse: collapse; width: 100%%; margin: 12px 0; }
th, td { border: 1px solid #d8d8d8; padding: 6px 10px; text-align: left; }
th { background-color: #f0f0f0; }
tr { break-inside: avoid-page; }
blockquote { border-left: 4px solid #d0d0d0; background-color: #f7f7f7; color: #444444;
             margin: 12px 0; padding: 10px 14px; border-radius: 0 4px 4px 0;
             break-inside: avoid-page; }
blockquote code { background-color: #ececec; }
ul, ol { margin: 7px 0; padding-left: 24px; }
li { margin: 3px 0; }
img { max-width: 100%%; }
hr { border: none; border-top: 1px solid #dddddd; margin: 16px 0; }
"""


def _node_playwright_root() -> Path | None:
    """返回含 playwright 模块的 node_modules 父目录：仅在本技能 scripts 目录内查找。"""
    scripts_dir = Path(__file__).resolve().parent
    if (scripts_dir / "node_modules" / "playwright").exists():
        return scripts_dir
    return None


def _browser_highlight(html: str) -> str:
    """browser 档代码块处理: 从 fenced_code 原生 language-X class 取语言(100% 准确),
    pygments 内联样式高亮 + 逐行包裹供 CSS 计数器出行号。"""
    from html import escape as html_escape, unescape as html_unescape

    def _wrap_lines(inner: str) -> str:
        def _wrap(cm):
            lines = cm.group(1).split("\n")
            while lines and lines[-1].strip() == "":
                lines.pop()
            return "<code>" + "".join(f'<span class="cl">{l}</span>' for l in lines) + "</code>"
        return re.sub(r"<code>(.*?)</code>", _wrap, inner, flags=re.S)

    def _fix(m):
        lang = m.group(1) or ""
        code = html_unescape(m.group(2))
        inner = None
        if lang:
            try:
                import pygments
                from pygments.formatters import HtmlFormatter
                from pygments.lexers import get_lexer_by_name
                raw = pygments.highlight(code, get_lexer_by_name(lang),
                                         HtmlFormatter(noclasses=True, style="default",
                                                       wrapcode=True))
                inner = re.sub(r"^<div[^>]*>\s*|\s*</div>\s*$", "", raw.strip())
                inner = inner.replace("<span></span>", "", 1)
            except Exception:  # noqa: BLE001
                inner = None
        if inner is None:
            inner = f"<pre><code>{html_escape(code)}</code></pre>"
        return f'<div class="codehilite" data-lang="{lang}">{_wrap_lines(inner)}</div>'

    return re.sub(r'<pre><code(?: class="language-([\w+-]+)")?>(.*?)</code></pre>',
                  _fix, html, flags=re.S)


def _render_browser(html_full: str, out_path: Path) -> int:
    """Chromium print-to-pdf: 所见即所得, 文字仍为矢量可选可检索。
    快路径 Python playwright; 缺失/失败走 Node playwright(与 data-visualization 共享)。"""
    import importlib.util

    if importlib.util.find_spec("playwright") is not None:
        try:
            return _render_browser_py(html_full, out_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[md_to_pdf] python playwright 失败, 尝试 node 路径: {exc}", file=sys.stderr)
    return _render_browser_node(html_full, out_path)


def _render_browser_py(html_full: str, out_path: Path) -> int:
    from playwright.sync_api import sync_playwright
    import fitz

    # 必须落临时 HTML 再 goto(file://): set_content 会让页面停在 about:blank,
    # 此时 <img src="/abs/path.png"> 是根相对 URL, Chromium 不发请求直接画破损框,
    # 本地图片全部丢失。走 file:// origin 后根相对路径才映射到文件系统。
    html_tmp = out_path.with_suffix(".browser.html")
    html_tmp.write_text(html_full, encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(html_tmp.resolve().as_uri(), wait_until="load")
            page.pdf(path=str(out_path), format="A4", print_background=True,
                     # 页边距(1pt=4/3px): 上 48pt / 下 56pt / 左右 48pt
                     margin={"top": "64px", "bottom": "75px", "left": "64px", "right": "64px"})
            browser.close()
    finally:
        html_tmp.unlink(missing_ok=True)
    doc = fitz.open(str(out_path))
    pages = doc.page_count
    doc.close()
    return pages


def _render_browser_node(html_full: str, out_path: Path) -> int:
    """Node Playwright 路径(兼容 macOS/Windows): 自身/兄弟 skill 已装则零安装复用(任意版本);
    都没装首跑自动 npm install 最新版。"""
    import shutil
    import subprocess
    import fitz

    node = shutil.which("node")
    if not node:
        raise RuntimeError("node 缺失, 无法走 browser 档")
    scripts_dir = Path(__file__).resolve().parent
    root = _node_playwright_root()
    if root is None:
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("playwright 未安装且 npm 缺失")
        print("[md_to_pdf] 首跑安装 Node Playwright(最新版, 含 Chromium)...", file=sys.stderr)
        proc = subprocess.run([npm, "install", "--no-audit", "--no-fund", "--loglevel=error"],
                              cwd=str(scripts_dir), capture_output=True, text=True, timeout=900)
        if proc.returncode != 0:
            raise RuntimeError(f"npm install 失败: {proc.stderr.strip()[-300:]}")
        root = scripts_dir

    html_tmp = out_path.with_suffix(".browser.html")
    html_tmp.write_text(html_full, encoding="utf-8")
    try:
        env = dict(os.environ)
        env["NODE_PATH"] = str(root / "node_modules")
        proc = subprocess.run([node, str(scripts_dir / "browser_pdf.js"),
                               str(html_tmp), str(out_path)],
                              env=env, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"browser_pdf.js 失败: {proc.stderr.strip()[-300:]}")
    finally:
        html_tmp.unlink(missing_ok=True)
    doc = fitz.open(str(out_path))
    pages = doc.page_count
    doc.close()
    return pages


# ─────────────────────────────────────────────
# HTML → PDF：Story.write_with_links 直出带超链接 PDF
# 链接后处理：Story 的 <sup>/vertical-align 不抬升基线，
# 改由 element_positions 拿链接精确 rect，白盖原文后上抬重绘为右上角小标。
# ─────────────────────────────────────────────
_LINK_BLUE = (0.10, 0.37, 0.70)
_RAISE_RATIO = 0.5  # 上抬高度 = 链接字号 × 0.5


def _raise_link_superscripts(doc, positions, font_file: str) -> None:
    """把每个外链文字上抬为右上角小标, 并把可点击区域移到抬升后位置。"""
    import fitz

    # 汇总外链 rect: 拉丁链接上报开/闭两个完整 rect, 而 CJK 链接按字符逐段
    # 上报, 故同 (page, id) 取所有事件的并集 rect 才是完整链接区域。
    link_rows = {}  # (page_num, id) -> rect
    for p in positions:
        href = getattr(p, "href", None)
        if not href or href.startswith("#"):
            continue
        r = tuple(p.rect)
        key = (max(0, getattr(p, "page_num", 1) - 1), getattr(p, "id", None))
        prev = link_rows.get(key)
        link_rows[key] = r if prev is None else (
            min(prev[0], r[0]), min(prev[1], r[1]), max(prev[2], r[2]), max(prev[3], r[3]))
    link_rows = {k: v for k, v in link_rows.items() if v[2] > v[0]}
    if not link_rows:
        return

    pages_text = {}
    for (page_num, _id), rect_t in link_rows.items():
        page = doc[page_num]
        if page_num not in pages_text:
            pages_text[page_num] = page.get_text("dict")
        r = fitz.Rect(rect_t)
        spans = []
        for b in pages_text[page_num]["blocks"]:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    sr = fitz.Rect(s["bbox"])
                    inter = sr & r
                    # 注意: fitz 交集 rect 在 y 不重叠时 width 仍可能为正, 必须同时校验高度
                    if inter.height > 0 and inter.width > sr.width * 0.5:
                        spans.append(s)
        if not spans:
            continue
        page.draw_rect(r + (-0.3, -0.3, 0.3, 0.8), None, (1, 1, 1), overlay=True)  # 白盖原文
        for s in spans:
            lift = s["size"] * _RAISE_RATIO
            origin = (s["origin"][0], s["origin"][1] - lift)
            page.insert_text(
                origin, s["text"], fontsize=s["size"],
                fontname="supfont", fontfile=font_file, color=_LINK_BLUE, overlay=True,
            )
            bbox = fitz.Rect(s["bbox"])
            y = origin[1] + 0.8
            page.draw_line((bbox.x0, y), (bbox.x1, y), color=_LINK_BLUE, width=0.4, overlay=True)

    # 重建可点击区域: 删除外链后在抬升位置重插(内链 #anchor 保持不动)
    href_by_key = {}
    for p in positions:
        href = getattr(p, "href", None)
        if href and not href.startswith("#"):
            href_by_key[(max(0, getattr(p, "page_num", 1) - 1), getattr(p, "id", None))] = href
    by_page = {}
    for (page_num, _id), rect_t in link_rows.items():
        by_page.setdefault(page_num, []).append((href_by_key[(page_num, _id)], rect_t))
    for page_num, items in by_page.items():
        page = doc[page_num]
        for link in list(page.get_links()):
            if link.get("uri") and not link["uri"].startswith("#"):
                page.delete_link(link)
        for href, rect_t in items:
            r = fitz.Rect(rect_t)
            lift = _RAISE_RATIO * (r.height)
            r.y0 -= lift
            r.y1 -= lift
            page.insert_link({"kind": fitz.LINK_URI, "uri": href, "from": r})


class StoryLoopError(RuntimeError):
    """Story 排版不收敛(页数/耗时超护栏)。"""


# PyMuPDF>=1.27 Story 缺陷: 跨页表格的续段恰好排到页底时, place() 永远 more=1 并
# 从续段起点反复重排同一批内容, write_with_links 无限出页(进程挂死、内存涨)。
# 触发只取决于版面几何, 故命中护栏后加大底边距错开分页点重排即可收敛。
_BOTTOM_NUDGES = (0, 6, 14, 26)
_STORY_TIME_LIMIT = 120  # 单次排版墙钟上限(秒)


def _write_story(story, page_rect, where, max_pages: int):
    """等价 Story.write_with_links, 但每页检查页数/耗时护栏, 超限抛 StoryLoopError。
    不在 rectfn 回调里抛异常: 那会留下未 end_page 的页, 污染同进程后续 Story 排版。"""
    import io
    import time
    import fitz

    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    positions = []
    page_num, more, t0 = 0, 1, time.monotonic()

    def _pos(p):  # element_positions 同步回调, page_num 即当前页
        p.page_num = page_num
        positions.append(p)

    try:
        while more:
            if page_num >= max_pages or time.monotonic() - t0 > _STORY_TIME_LIMIT:
                raise StoryLoopError(f"排版不收敛: {page_num} 页 / {time.monotonic() - t0:.0f}s")
            page_num += 1
            dev = writer.begin_page(page_rect)
            more, _filled = story.place(where)
            story.element_positions(_pos)
            story.draw(dev)
            writer.end_page()
    finally:
        writer.close()
    buf.seek(0)
    return fitz.Story.add_pdf_links(buf, positions), positions


def _render_once(html_full: str, css: str, font_files: dict):
    """单次 Story 渲染, 返回 (doc, positions, where); 排版不收敛时加大底边距重排。"""
    import fitz

    arch = fitz.Archive()
    for alias, path in font_files.items():
        arch.add(Path(path).read_bytes(), alias)

    page_rect = fitz.paper_rect("a4")
    # 正常文档每页至少消耗数十字符 HTML, 页数远低于此上限; 死循环页极廉价, 千页 < 1s
    max_pages = min(5000, max(300, len(html_full) // 20))
    err = None
    for nudge in _BOTTOM_NUDGES:
        where = page_rect + (48, 56, -48, -56 - nudge)
        story = fitz.Story(html=html_full, user_css=css, archive=arch)
        try:
            doc, positions = _write_story(story, page_rect, where, max_pages)
        except StoryLoopError as exc:
            err = exc
            print(f"[md_to_pdf] {exc}, 底边距 +{nudge}pt 未收敛, 调整后重排", file=sys.stderr)
            continue
        return doc, positions, where
    raise StoryLoopError(f"PyMuPDF Story {err}(已尝试 {len(_BOTTOM_NUDGES)} 种底边距), "
                         f"可改用 --engine browser")


def _analyze_page_breaks(doc, positions, where, cap_of_table: dict) -> set:
    """诊断三类换页缺陷, 返回需要 page-break-before 的元素 id 集合。

    1. 孤行标题: 标题所在页其后没有任何文本行(内容被推到下页)。
    2. 表格跨页残留: 表格被跨页切断且首页片段只有线框/表头(高 < 60pt),
       或表格总高本就放得下单页却被切断 → 整体移到下页。
    3. 题注分离: 表格整体被推到下页时题注孤留页尾 → 题注随表走。
    """
    import fitz

    breaks = set()
    last_page = doc.page_count - 1

    page_lines = {}
    for i in range(doc.page_count):
        lines = []
        for b in doc[i].get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                lines.append(fitz.Rect(line["bbox"]))
        page_lines[i] = lines

    # 1) 孤行标题(末页除外: 末页标题后本就没有内容)
    for pos in positions:
        if not getattr(pos, "heading", 0) or getattr(pos, "open_close", 1) != 1:
            continue
        pid = getattr(pos, "id", None)
        pg = max(0, getattr(pos, "page_num", 1) - 1)
        if not pid or pg >= last_page:
            continue
        r = fitz.Rect(pos.rect)
        if not any(l.y0 >= r.y1 - 1 for l in page_lines[pg]):
            breaks.add(pid)

    # 2) 表格跨页
    tables = {}
    for pos in positions:
        pid = getattr(pos, "id", None) or ""
        if pid.startswith("tb"):
            tables.setdefault(pid, {})[max(0, getattr(pos, "page_num", 1) - 1)] = \
                fitz.Rect(pos.rect)
    for tid, per_page in tables.items():
        pages = sorted(per_page)
        first_r = per_page[pages[0]]
        # MuPDF 对跨页表格只上报首页片段: rect 溢出内容区底边 或 首页片段过矮
        # (只剩线框/表头) 均视为坏切分; 多页上报时总高放得下单页也视为坏切分。
        split = len(pages) >= 2 or first_r.y1 > where.y1 + 1
        if not split:
            continue
        total = sum(r.height for r in per_page.values())
        if first_r.height < 60 or (len(pages) >= 2 and total <= where.height + 5):
            breaks.add(cap_of_table.get(tid, tid))

    # 3) 题注与表体分离(表格整体被推到下页, 题注孤留页尾) → 题注随表走
    cap_pages = {}
    for pos in positions:
        pid = getattr(pos, "id", None) or ""
        if pid.startswith("cp") and getattr(pos, "open_close", 1) == 1:
            cap_pages[pid] = max(0, getattr(pos, "page_num", 1) - 1)
    for tid, per_page in tables.items():
        cpid = cap_of_table.get(tid)
        if cpid and cpid in cap_pages and sorted(per_page)[0] > cap_pages[cpid]:
            breaks.add(cpid)
    return breaks


def render_pdf(html_full: str, css: str, out_path: Path, font_files: dict,
               cap_of_table: dict | None = None) -> int:
    """渲染→诊断→注入换页→重渲染 闭环(最多 4 轮), 最后做上标后处理并落盘。"""
    cap_of_table = cap_of_table or {}
    break_ids: set = set()
    doc = positions = None
    for _ in range(4):
        html = _apply_page_breaks(html_full, break_ids)
        if doc is not None:
            doc.close()
        doc, positions, where = _render_once(html, css, font_files)
        new_breaks = _analyze_page_breaks(doc, positions, where, cap_of_table)
        if new_breaks <= break_ids:
            break
        break_ids |= new_breaks

    regular_file = str(next(iter(font_files.values())))
    _raise_link_superscripts(doc, positions, regular_file)
    pages = doc.page_count
    doc.save(str(out_path))
    doc.close()
    return pages


def _subset_and_compress(path: Path) -> None:
    """子集化内嵌字体 + deflate 压缩(几十 MB → 几百 KB)。"""
    import fitz

    doc = fitz.open(str(path))
    compact = path.with_suffix(".compact.pdf")
    try:
        doc.subset_fonts(fallback=False)
        doc.save(str(compact), garbage=3, deflate=True)
    finally:
        doc.close()
    compact.replace(path)


def _ensure_deps() -> None:
    """入口依赖预检: 缺失时输出 JSON 错误 + pip 提示, 避免裸 traceback。"""
    import importlib.util

    missing = [
        pip_name
        for pip_name, mod_name in (("markdown", "markdown"), ("PyMuPDF", "fitz"), ("pypdf", "pypdf"))
        if importlib.util.find_spec(mod_name) is None
    ]
    if missing:
        print(json.dumps({
            "status": "error",
            "error": f"缺少依赖: {', '.join(missing)}, 请先: pip install {' '.join(missing)}"
                     f" (或 pip install -r skills/pdf/requirements.txt)",
        }, ensure_ascii=False))
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Markdown → PDF(雅黑/纯黑/上标超链接)")
    parser.add_argument("input_md", help="输入 markdown 文件路径")
    parser.add_argument("output_pdf", help="输出 PDF 路径")
    parser.add_argument("--title", default=None, help="文档标题(md 无一级标题时前置)")
    parser.add_argument("--font-size", type=float, default=11, help="正文字号(pt), 默认 11")
    parser.add_argument("--css", default=None, help="自定义 CSS 文件, 追加覆盖默认样式")
    parser.add_argument("--engine", choices=["auto", "mupdf", "browser"], default="auto",
                        help="渲染引擎: auto(默认)=mupdf, 走 PyMuPDF Story 轻量档, 字体内嵌、无 Type3、"
                             "纯黑、体积小、阅读器兼容性最好; browser=Chromium 高保真档(1:1 复刻预览), "
                             "但输出 Type3 字体, WPS/预览等可能'先浅后深/缩略图浅', 建议用 Adobe/Chrome 打开")
    args = parser.parse_args()
    _ensure_deps()

    src = Path(args.input_md).expanduser()
    if not src.exists():
        print(json.dumps({"status": "error", "error": f"输入文件不存在: {src}"}, ensure_ascii=False))
        sys.exit(1)
    md_text = src.read_text(encoding="utf-8", errors="replace")
    if args.title and not re.match(r"^#\s", md_text.lstrip()):
        md_text = f"# {args.title}\n\n{md_text}"

    try:
        font_name, regular, bold = _pick_font()
        fragment = md_to_html(md_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        sys.exit(1)

    fragment = _resolve_local_images(fragment, src.parent)
    fragment, link_count = _links_to_sup(fragment)
    fragment, cap_of_table = _inject_block_ids(fragment)

    custom_css = ""
    if args.css:
        css_path = Path(args.css).expanduser()
        if css_path.exists():
            custom_css = "\n/* user custom css */\n" + css_path.read_text(encoding="utf-8")
        else:
            print(f"[md_to_pdf] --css 文件不存在, 忽略: {css_path}", file=sys.stderr)

    out = Path(args.output_pdf).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)

    # ── 引擎选择 ──
    # 默认(auto)与 mupdf 均走 PyMuPDF Story 轻量档; 仅显式 --engine browser 才用 Chromium。
    # 原因: Playwright 自带 Chromium 的 Skia PDF 后端一律输出 Type3 字体(不内嵌字体子集,
    # 换任何字体都一样), WPS/macOS 预览等阅读器对 Type3 兼容差, 会出现"首帧/缩略图偏浅、
    # 完全解析 CharProcs 后变深"的现象, 且经 ai_label 的 fitz 往返后体积暴涨;
    # Story 档用 insert_text 直接内嵌 TrueType/OTF 子集, 无 Type3、纯黑、体积小, 故设为默认。
    engine_used = "mupdf"
    pages = None
    if args.engine == "browser":
        try:
            frag_b = md_to_html(md_text, highlight=False)
            frag_b = _resolve_local_images(frag_b, src.parent)
            frag_b = _browser_highlight(frag_b)
            html_full = (
                f'<html><head><meta charset="utf-8"/>'
                f'<style>{_CSS_BROWSER % {"size": args.font_size}}{custom_css}</style>'
                f'</head><body>{frag_b}</body></html>'
            )
            pages = _render_browser(html_full, out)
            engine_used = "browser"
        except Exception as exc:  # noqa: BLE001
            print(f"[md_to_pdf] browser 引擎不可用(含自动安装失败), 回退 mupdf: {exc}",
                  file=sys.stderr)

    if pages is None:
        css = _CSS_TEMPLATE % {"size": args.font_size}
        css = css.replace("_regular_font_", regular.name).replace("_bold_font_", bold.name)
        css += custom_css
        html_full = f'<html><head><meta charset="utf-8"/></head><body>{fragment}</body></html>'
        tmp = out.with_suffix(".tmp.pdf")
        try:
            pages = render_pdf(
                html_full, css, tmp,
                {regular.name: regular, bold.name: bold},
                cap_of_table,
            )
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"status": "error", "error": f"渲染失败: {exc}"}, ensure_ascii=False))
            sys.exit(2)
        from ai_label import ensure_ai_label

        ensure_ai_label(str(tmp), str(out))
        tmp.unlink(missing_ok=True)
        try:
            _subset_and_compress(out)
        except Exception as exc:  # noqa: BLE001
            print(f"[md_to_pdf] 字体子集化/压缩失败, 保留原文件: {exc}", file=sys.stderr)
    else:
        # browser 档同样是内容生成, 追加 AI 生成标识; Chromium 已自动子集化内嵌字体
        from ai_label import ensure_ai_label

        ensure_ai_label(str(out), str(out))

    print(json.dumps({
        "status": "ok",
        "output": str(out.resolve()),
        "pages": pages,
        "font": font_name,
        "links": link_count,
        "engine": engine_used,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
