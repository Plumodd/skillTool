#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML / URL → PDF。

默认 auto 优先走 Chromium 高保真档（执行 JavaScript 并等待页面加载）；本地 HTML
在 browser 链路走不通时自动回退 PyMuPDF Story 轻量档，URL 不回退。
browser 链路优先使用系统已装的 Chrome/Edge（Playwright 驱动或命令行打印，免下载），
再用 Playwright 自带 Chromium；仅在没有 mupdf 回退时才现场安装依赖。
HTML→PDF 属于格式转换，脚本不会追加“内容由 AI 生成”标识。

环境变量 HTML_TO_PDF_BROWSER 可显式指定 Chrome/Edge 可执行文件。

用法:
  python3 html_to_pdf.py <input.html|URL> <output.pdf>
      [--engine auto|mupdf|browser] [--css custom.css] [--font-size 11]
      [--timeout 60]

stdout JSON:
  {"status":"ok","output":"...","pages":N,"engine":"mupdf|browser",
   "source":"file|url","font":"...","links":N,"renderer":"..."|null,
   "fallback_reason":null|"..."}
  renderer 为 browser 档实际渲染器（如 cli+Google Chrome）；fallback_reason 非空表示
  auto 档 browser 失败后已回退 mupdf。
退出码: 0 成功; 1 参数/读取/依赖错误; 2 渲染失败。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))


def _json_error(message: str, exit_code: int = 1) -> None:
    print(json.dumps({"status": "error", "error": message}, ensure_ascii=False))
    raise SystemExit(exit_code)


def _ensure_deps() -> None:
    if importlib.util.find_spec("fitz") is None:
        _json_error(
            "缺少依赖 PyMuPDF，请先: pip install PyMuPDF "
            "(或 pip install -r skills/pdf/requirements.txt)"
        )
    try:
        import md_to_pdf  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        _json_error(f"无法加载 HTML→PDF 渲染核心 md_to_pdf.py: {exc}")


def _is_url(value: str) -> bool:
    return urllib.parse.urlparse(value).scheme.lower() in {"http", "https"}


def _local_path(value: str) -> Path:
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme.lower() == "file":
        path = urllib.request.url2pathname(parsed.path)
        if parsed.netloc and parsed.netloc not in {"", "localhost"}:
            path = f"//{parsed.netloc}{path}"
        return Path(path).expanduser()
    return Path(value).expanduser()


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    # HTML 中最常见的编码声明；未声明时优先 UTF-8，最后替换坏字符。
    head = raw[:4096].decode("ascii", errors="ignore")
    match = re.search(
        r"<meta[^>]+charset\s*=\s*[\"']?([\w.-]+)", head, flags=re.I
    )
    encodings = [match.group(1)] if match else []
    encodings += ["utf-8", "gb18030"]
    for encoding in encodings:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _absolute_local_ref(ref: str, base_dir: Path) -> str:
    """把本地相对资源引用改为绝对路径；URL/data/# 引用保持不变。"""
    ref = ref.strip()
    parsed = urllib.parse.urlparse(ref)
    if parsed.scheme or ref.startswith(("/", "#", "data:")):
        return ref
    path_part = urllib.parse.unquote(parsed.path)
    absolute = (base_dir / path_part).resolve()
    suffix = ""
    if parsed.query:
        suffix += f"?{parsed.query}"
    if parsed.fragment:
        suffix += f"#{parsed.fragment}"
    return f"{absolute}{suffix}"


def _rewrite_css_urls(css: str, base_dir: Path) -> str:
    def repl(match: re.Match) -> str:
        quote = match.group(1) or ""
        ref = match.group(2).strip()
        fixed = _absolute_local_ref(ref, base_dir)
        return f"url({quote}{fixed}{quote})"

    return re.sub(
        r"url\(\s*([\"']?)([^\"')]+)\1\s*\)", repl, css, flags=re.I
    )


def _inline_local_stylesheets(html: str, base_dir: Path) -> str:
    """内联本地 <link rel=stylesheet>，并修正 CSS 中相对 url()。"""
    link_re = re.compile(r"<link\b(?P<attrs>[^>]+)>", flags=re.I)

    def repl(match: re.Match) -> str:
        attrs = match.group("attrs")
        rel = re.search(r"\brel\s*=\s*([\"'])(.*?)\1", attrs, flags=re.I)
        href = re.search(r"\bhref\s*=\s*([\"'])(.*?)\1", attrs, flags=re.I)
        if not rel or "stylesheet" not in rel.group(2).lower().split() or not href:
            return match.group(0)
        ref = href.group(2)
        if _is_url(ref) or ref.startswith(("//", "data:")):
            return match.group(0)
        css_path = (base_dir / urllib.parse.unquote(ref.split("?", 1)[0])).resolve()
        if not css_path.is_file():
            print(f"[html_to_pdf] 本地样式表不存在，保留原引用: {css_path}", file=sys.stderr)
            return match.group(0)
        css = _rewrite_css_urls(_read_text(css_path), css_path.parent)
        return f"<style data-inlined-from={json.dumps(ref)}>{css}</style>"

    return link_re.sub(repl, html)


def _resolve_local_resources(html: str, base_dir: Path) -> str:
    """修正 HTML 资源属性中的本地相对路径。"""
    attrs = "src|poster"
    pattern = re.compile(
        rf"(?P<prefix>\b(?:{attrs})\s*=\s*)(?P<q>[\"'])(?P<ref>.*?)(?P=q)",
        flags=re.I,
    )

    def repl(match: re.Match) -> str:
        ref = match.group("ref")
        fixed = _absolute_local_ref(ref, base_dir)
        return f"{match.group('prefix')}{match.group('q')}{fixed}{match.group('q')}"

    html = pattern.sub(repl, html)

    # srcset 可能包含多候选，每个候选形如 "path 2x"。
    srcset_re = re.compile(
        r"(?P<prefix>\bsrcset\s*=\s*)(?P<q>[\"'])(?P<value>.*?)(?P=q)",
        flags=re.I,
    )

    def srcset_repl(match: re.Match) -> str:
        values = []
        for item in match.group("value").split(","):
            parts = item.strip().split(None, 1)
            if parts:
                parts[0] = _absolute_local_ref(parts[0], base_dir)
            values.append(" ".join(parts))
        return f"{match.group('prefix')}{match.group('q')}{', '.join(values)}{match.group('q')}"

    return srcset_re.sub(srcset_repl, html)


def _archive_local_resources(html: str, base_dir: Path) -> tuple[str, dict]:
    """把 HTML/CSS 引用的本地资源加入 Story archive，并将引用改写为 archive alias。"""
    resources = {}
    by_path = {}

    def register(ref: str) -> str:
        ref = ref.strip()
        parsed = urllib.parse.urlparse(ref)
        if parsed.scheme in {"http", "https", "data"} or ref.startswith(("//", "#")):
            return ref
        if parsed.scheme == "file":
            path = Path(urllib.request.url2pathname(parsed.path))
        elif parsed.scheme:
            return ref
        else:
            raw = Path(urllib.parse.unquote(parsed.path))
            path = raw if raw.is_absolute() else base_dir / raw
        path = path.resolve()
        if not path.is_file():
            print(f"[html_to_pdf] 本地资源不存在，保留原引用: {path}", file=sys.stderr)
            return ref
        key = str(path)
        if key not in by_path:
            alias = f"html_res_{len(by_path) + 1}{path.suffix.lower()}"
            by_path[key] = alias
            resources[alias] = path
        return by_path[key]

    attr_re = re.compile(
        r"(?P<prefix>\b(?:src|poster)\s*=\s*)(?P<q>[\"'])(?P<ref>.*?)(?P=q)",
        flags=re.I,
    )
    html = attr_re.sub(
        lambda m: f"{m.group('prefix')}{m.group('q')}{register(m.group('ref'))}{m.group('q')}",
        html,
    )

    def style_repl(match: re.Match) -> str:
        css = re.sub(
            r"url\(\s*([\"']?)([^\"')]+)\1\s*\)",
            lambda m: f"url({m.group(1)}{register(m.group(2))}{m.group(1)})",
            match.group(2), flags=re.I,
        )
        return f"{match.group(1)}{css}{match.group(3)}"

    html = re.sub(r"(<style\b[^>]*>)(.*?)(</style>)", style_repl, html, flags=re.I | re.S)
    return html, resources


def _author_css(html: str, base_dir: Path) -> str:
    del base_dir  # 资源路径已由 _archive_local_resources 改写为 archive alias
    chunks = re.findall(r"<style\b[^>]*>(.*?)</style>", html, flags=re.I | re.S)
    return "\n".join(chunks)


def _count_links(html: str) -> int:
    return len(re.findall(r"<a\b[^>]*\bhref\s*=", html, flags=re.I))


# md 模板把链接压成 7pt 角标（Markdown 脚注风格），HTML 原样转换应随正文字号。
_MUPDF_HTML_OVERRIDES = "\n/* html_to_pdf overrides */\na { font-size: 1em; }\n"


def _avoid_border_collapse(text: str) -> str:
    """border-collapse: collapse 会触发 MuPDF Story 跨页表头背景伪影，改为 separate。"""
    return re.sub(
        r"border-collapse\s*:\s*collapse",
        "border-collapse: separate; border-spacing: 0",
        text,
        flags=re.I,
    )


def _strip_top_margin_artifacts(doc, where) -> None:
    """删除 MuPDF Story 跨页时重画在新页顶边的背景伪影。

    Story 换页后会把前页带 padding 的块背景以零内容高度重画在内容区顶边
    (y0 = 顶边 - padding)，正常内容不会进入上页边距，故删除触及上页边距的矢量图形。
    """
    import fitz

    for page in doc:
        strip = fitz.Rect(0, 0, page.rect.width, where.y0 - 0.5)
        if not any(d["rect"].intersects(strip) for d in page.get_drawings()):
            continue
        page.add_redact_annot(strip, fill=False, cross_out=False)
        try:
            page.apply_redactions(
                images=fitz.PDF_REDACT_IMAGE_NONE,
                graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED,
                text=fitz.PDF_REDACT_TEXT_NONE,
            )
        except TypeError:  # 旧版 PyMuPDF 无 text 参数；上页边距本无正文
            page.apply_redactions(
                images=fitz.PDF_REDACT_IMAGE_NONE,
                graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED,
            )


def _drop_empty_links(doc) -> None:
    """write_with_links 对开标签事件也会插入零宽链接，删去以免链接数翻倍。"""
    for page in doc:
        for link in list(page.get_links()):
            if link["from"].is_empty:
                page.delete_link(link)


def _render_mupdf(
    html: str,
    src_dir: Path,
    out: Path,
    font_size: float,
    custom_css: str,
) -> Tuple[int, str, int]:
    from md_to_pdf import (
        _CSS_TEMPLATE,
        _pick_font,
        _render_once,
        _subset_and_compress,
    )

    font_name, regular, bold = _pick_font()
    prepared = _inline_local_stylesheets(html, src_dir)
    prepared, resources = _archive_local_resources(prepared, src_dir)
    prepared = _avoid_border_collapse(prepared)
    author_css = _author_css(prepared, src_dir)
    css = _CSS_TEMPLATE % {"size": font_size}
    css = css.replace("_regular_font_", regular.name).replace("_bold_font_", bold.name)
    css += _MUPDF_HTML_OVERRIDES
    # HTML 作者样式及 --css 均置于默认样式之后，优先保留输入 HTML 的视觉设计。
    css += "\n/* source html styles */\n" + author_css + _avoid_border_collapse(custom_css)

    tmp = out.with_suffix(".tmp.pdf")
    try:
        archive_files = {regular.name: regular, bold.name: bold}
        archive_files.update(resources)
        # 不走 md_to_pdf.render_pdf：其链接角标后处理与换页诊断只适用于 Markdown 产物。
        doc, _positions, where = _render_once(prepared, css, archive_files)
        try:
            _strip_top_margin_artifacts(doc, where)
            _drop_empty_links(doc)
            pages = doc.page_count
            doc.save(str(tmp))
        finally:
            doc.close()
        tmp.replace(out)
        try:
            _subset_and_compress(out)
        except Exception as exc:  # noqa: BLE001
            print(f"[html_to_pdf] 字体子集化/压缩失败，保留原文件: {exc}", file=sys.stderr)
    finally:
        tmp.unlink(missing_ok=True)
    return pages, font_name, _count_links(prepared)


def _node_playwright_modules() -> Optional[Path]:
    """返回含 playwright 包的 node_modules：自身/兄弟 skill 优先，其次全局 npm（宿主框架预装）。"""
    from md_to_pdf import _node_playwright_root as find_root

    root = find_root()
    if root is not None:
        return root / "node_modules"
    npm = shutil.which("npm")
    if npm:
        try:
            proc = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=20)
            global_dir = Path(proc.stdout.strip())
            if proc.returncode == 0 and (global_dir / "playwright").exists():
                return global_dir
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def _find_system_browser() -> Optional[Tuple[str, str]]:
    """查找系统已安装的 Chromium 内核浏览器，返回 (名称, 可执行路径)。

    Windows 10/11 自带 Edge，macOS 多数装有 Chrome；可用 HTML_TO_PDF_BROWSER 显式指定。
    """
    override = os.environ.get("HTML_TO_PDF_BROWSER")
    if override:
        path = Path(override).expanduser()
        if path.is_file():
            return path.stem, str(path)
        print(f"[html_to_pdf] HTML_TO_PDF_BROWSER 不存在，忽略: {path}", file=sys.stderr)

    candidates = []
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            candidates += [
                ("Google Chrome", base / "Google Chrome.app/Contents/MacOS/Google Chrome"),
                ("Microsoft Edge", base / "Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                ("Chromium", base / "Chromium.app/Contents/MacOS/Chromium"),
            ]
    elif os.name == "nt":
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(key)
            if base:
                candidates += [
                    ("Google Chrome", Path(base) / "Google/Chrome/Application/chrome.exe"),
                    ("Microsoft Edge", Path(base) / "Microsoft/Edge/Application/msedge.exe"),
                ]
    else:
        for name, cmd in (
            ("Google Chrome", "google-chrome"),
            ("Google Chrome", "google-chrome-stable"),
            ("Chromium", "chromium"),
            ("Chromium", "chromium-browser"),
            ("Microsoft Edge", "microsoft-edge"),
            ("Microsoft Edge", "microsoft-edge-stable"),
        ):
            found = shutil.which(cmd)
            if found:
                candidates.append((name, Path(found)))
    for name, path in candidates:
        if path.is_file():
            return name, str(path)
    return None


_INSTALL_TIMEOUT_S = 600
# 与 Playwright page.pdf 的 A4 + 上 48pt / 下 56pt / 左右 48pt 保持一致。
_CLI_PAGE_CSS = "@page { size: A4; margin: 48pt 48pt 56pt 48pt; }"


def _inject_into_html(html: str, head_html: str, tail_html: str) -> str:
    head = re.search(r"<head\b[^>]*>", html, flags=re.I)
    if head:
        html = html[:head.end()] + head_html + html[head.end():]
    else:
        root = re.search(r"<html\b[^>]*>", html, flags=re.I)
        pos = root.end() if root else 0
        html = html[:pos] + f"<head>{head_html}</head>" + html[pos:]
    if tail_html:
        body_end = list(re.finditer(r"</body\s*>", html, flags=re.I))
        pos = body_end[-1].start() if body_end else len(html)
        html = html[:pos] + tail_html + html[pos:]
    return html


def _render_browser_cli(
    executable: str,
    source: str,
    out: Path,
    css_text: str,
    timeout_ms: int,
) -> int:
    """直接用系统 Chrome/Edge 的 headless --print-to-pdf，不依赖 Playwright。"""
    import fitz

    with tempfile.TemporaryDirectory(prefix="html_to_pdf_") as tmp:
        tmp_dir = Path(tmp)
        if _is_url(source):
            target = source
            if css_text:
                print("[html_to_pdf] 命令行打印无法向网页注入 --css，已忽略", file=sys.stderr)
        else:
            # 复制到临时目录注入纸张/边距/--css；<base> 保证相对资源仍按源文件目录解析。
            src = _local_path(source).resolve()
            html = _read_text(src)
            head_html = '<meta charset="utf-8">'
            if not re.search(r"<base\b", html, flags=re.I):
                head_html += f'<base href="{src.parent.as_uri()}/">'
            head_html += f"<style>{_CLI_PAGE_CSS}</style>"
            tail_html = f"<style>{css_text}</style>" if css_text else ""
            page = tmp_dir / "page.html"
            page.write_text(_inject_into_html(html, head_html, tail_html), encoding="utf-8")
            target = page.as_uri()
        cmd = [
            executable,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            f"--user-data-dir={tmp_dir / 'profile'}",
            "--no-pdf-header-footer",
            "--print-to-pdf-no-header",
            f"--virtual-time-budget={min(timeout_ms, 10000)}",
            f"--print-to-pdf={out}",
            target,
        ]
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout_ms / 1000 + 60
        )
        if not out.is_file() or out.stat().st_size == 0:
            raise RuntimeError(f"--print-to-pdf 未产出文件: {proc.stderr.strip()[-300:]}")
    with fitz.open(str(out)) as doc:
        return doc.page_count


def _render_browser_python(
    source: str,
    out: Path,
    css_text: str,
    timeout_ms: int,
    executable: Optional[str] = None,
    allow_install: bool = False,
) -> int:
    import fitz
    from playwright.sync_api import sync_playwright

    target = source if _is_url(source) else _local_path(source).resolve().as_uri()

    def render_once() -> None:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=executable)
            try:
                page = browser.new_page()
                page.goto(target, wait_until="load", timeout=timeout_ms)
                try:
                    page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 10000))
                except Exception:  # noqa: BLE001
                    pass
                if css_text:
                    page.add_style_tag(content=css_text)
                page.pdf(
                    path=str(out),
                    format="A4",
                    print_background=True,
                    # 当前 Playwright（Python/Node）均拒绝 pt：上 48pt / 下 56pt / 左右 48pt 的 px 等价
                    margin={"top": "64px", "bottom": "75px", "left": "64px", "right": "64px"},
                )
            finally:
                browser.close()

    try:
        render_once()
    except Exception as exc:  # noqa: BLE001
        # 仅在没有后续回退时才现场下载 Chromium，避免 auto 档长时间卡在安装上。
        if executable or not allow_install or "playwright install" not in str(exc).lower():
            raise
        print("[html_to_pdf] 下载 Playwright Chromium（Python）...", file=sys.stderr)
        install = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            capture_output=True, text=True, timeout=_INSTALL_TIMEOUT_S,
        )
        if install.returncode != 0:
            raise RuntimeError(f"Chromium 安装失败: {install.stderr.strip()[-500:]}") from exc
        render_once()
    with fitz.open(str(out)) as doc:
        return doc.page_count


def _render_browser_node(
    source: str,
    out: Path,
    css_text: str,
    timeout_ms: int,
    executable: Optional[str] = None,
    allow_install: bool = False,
) -> int:
    import fitz

    node = shutil.which("node")
    if not node:
        raise RuntimeError("node 缺失，无法走 browser 档")
    modules = _node_playwright_modules()
    if modules is None:
        if not allow_install:
            raise RuntimeError("未找到 Node Playwright（存在 mupdf 回退时不现场安装）")
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("playwright 未安装且 npm 缺失")
        print("[html_to_pdf] 首跑安装 Node Playwright...", file=sys.stderr)
        proc = subprocess.run(
            [npm, "install", "--no-audit", "--no-fund", "--loglevel=error"],
            cwd=str(_SCRIPT_DIR),
            capture_output=True,
            text=True,
            timeout=_INSTALL_TIMEOUT_S,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"npm install 失败: {proc.stderr.strip()[-300:]}")
        modules = _SCRIPT_DIR / "node_modules"

    css_tmp = None
    try:
        cmd = [node, str(_SCRIPT_DIR / "browser_pdf.js"), source, str(out)]
        if css_text:
            fd, name = tempfile.mkstemp(prefix="html_to_pdf_", suffix=".css")
            os.close(fd)
            css_tmp = Path(name)
            css_tmp.write_text(css_text, encoding="utf-8")
            cmd.append(str(css_tmp))
        env = dict(os.environ)
        env["NODE_PATH"] = str(modules)
        env["HTML_TO_PDF_TIMEOUT_MS"] = str(timeout_ms)
        env.pop("HTML_TO_PDF_BROWSER_PATH", None)
        if executable:
            env["HTML_TO_PDF_BROWSER_PATH"] = executable
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=max(300, timeout_ms // 1000 + 30),
        )
        if (proc.returncode != 0 and not executable
                and "playwright install" in proc.stderr.lower()):
            if not allow_install:
                raise RuntimeError("Playwright Chromium 未下载（存在 mupdf 回退时不现场安装）")
            npx = shutil.which("npx")
            if not npx:
                raise RuntimeError("Playwright 已安装但 Chromium 缺失，且找不到 npx")
            print("[html_to_pdf] 下载 Playwright Chromium...", file=sys.stderr)
            install = subprocess.run(
                [npx, "playwright", "install", "chromium"], cwd=str(modules.parent),
                env=env, capture_output=True, text=True, timeout=_INSTALL_TIMEOUT_S,
            )
            if install.returncode != 0:
                raise RuntimeError(f"Chromium 安装失败: {install.stderr.strip()[-500:]}")
            proc = subprocess.run(
                cmd, env=env, capture_output=True, text=True,
                timeout=max(300, timeout_ms // 1000 + 30),
            )
        if proc.returncode != 0:
            raise RuntimeError(f"browser_pdf.js 失败: {proc.stderr.strip()[-500:]}")
    finally:
        if css_tmp is not None:
            css_tmp.unlink(missing_ok=True)
    with fitz.open(str(out)) as doc:
        return doc.page_count


def _render_browser(
    source: str,
    out: Path,
    css_text: str,
    timeout_ms: int,
    allow_install: bool,
) -> Tuple[int, str]:
    """browser 链路：系统 Chrome/Edge 优先（免下载），再用 Playwright 自带 Chromium。

    顺序：Playwright 驱动系统浏览器 → 系统浏览器命令行打印 → Playwright Chromium。
    allow_install=False 时不现场安装任何依赖，失败快速交给调用方回退 mupdf。
    返回 (页数, 实际渲染器)。
    """
    has_python = importlib.util.find_spec("playwright") is not None
    has_node = shutil.which("node") is not None
    node_modules = _node_playwright_modules() if has_node else None
    system = _find_system_browser()

    attempts = []
    if system:
        name, exe = system
        if has_python:
            attempts.append((f"playwright-python+{name}", lambda: _render_browser_python(
                source, out, css_text, timeout_ms, exe)))
        if node_modules is not None:
            attempts.append((f"playwright-node+{name}", lambda: _render_browser_node(
                source, out, css_text, timeout_ms, exe)))
        attempts.append((f"cli+{name}", lambda: _render_browser_cli(
            exe, source, out, css_text, timeout_ms)))
    if has_python:
        attempts.append(("playwright-python+chromium", lambda: _render_browser_python(
            source, out, css_text, timeout_ms, None, allow_install)))
    if node_modules is not None or (allow_install and has_node):
        attempts.append(("playwright-node+chromium", lambda: _render_browser_node(
            source, out, css_text, timeout_ms, None, allow_install)))
    if not attempts:
        raise RuntimeError("未找到系统 Chrome/Edge，且未安装 Playwright")

    errors = []
    for label, render in attempts:
        try:
            return render(), label
        except Exception as exc:  # noqa: BLE001
            out.unlink(missing_ok=True)
            reason = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            errors.append(f"{label}: {reason[:200]}")
            print(f"[html_to_pdf] {label} 失败: {reason}", file=sys.stderr)
    raise RuntimeError("browser 链路均失败: " + " | ".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="HTML 文件或网页 URL → PDF（MuPDF 轻量档 / Chromium 高保真档）"
    )
    parser.add_argument("input", help="本地 .html/.htm 文件、file:// URL 或 HTTP(S) URL")
    parser.add_argument("output_pdf", help="输出 PDF 路径")
    parser.add_argument(
        "--engine",
        choices=["auto", "mupdf", "browser"],
        default="auto",
        help="auto: 优先 browser，本地 HTML 失败时回退 mupdf（URL 不回退）；"
             "mupdf: 仅静态轻量档；browser: 仅 Chromium 高保真档（失败不回退）",
    )
    parser.add_argument("--css", default=None, help="追加自定义 CSS 文件（作者样式之后覆盖）")
    parser.add_argument("--font-size", type=float, default=11, help="mupdf 档默认正文字号(pt)，默认 11")
    parser.add_argument("--timeout", type=float, default=60, help="browser 页面加载超时秒数，默认 60")
    args = parser.parse_args()

    _ensure_deps()
    is_url = _is_url(args.input)
    src = None if is_url else _local_path(args.input)
    if src is not None and not src.is_file():
        _json_error(f"输入 HTML 文件不存在: {src}")
    if src is not None and src.suffix.lower() not in {".html", ".htm"}:
        _json_error(f"仅支持 .html/.htm 文件: {src}")
    if is_url and args.engine == "mupdf":
        _json_error("URL 输入需要执行网页资源与 JavaScript，不支持 --engine mupdf；请使用 auto 或 browser")
    if args.timeout <= 0:
        _json_error("--timeout 必须大于 0")

    custom_css = ""
    if args.css:
        css_path = Path(args.css).expanduser()
        if not css_path.is_file():
            _json_error(f"--css 文件不存在: {css_path}")
        custom_css = "\n/* user custom css */\n" + _read_text(css_path)

    out = Path(args.output_pdf).expanduser()
    if out.suffix.lower() != ".pdf":
        _json_error("输出文件必须以 .pdf 结尾")
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.engine == "auto":
        engines = ["browser"] if is_url else ["browser", "mupdf"]
    else:
        engines = [args.engine]
    source_kind = "url" if is_url else "file"
    local_html = _read_text(src) if src is not None else None
    fallback_reason = None
    for index, engine in enumerate(engines):
        font_name = "browser/system"
        renderer = None
        links = _count_links(local_html) if local_html is not None else None
        try:
            if engine == "browser":
                browser_source = args.input if is_url else str(src.resolve())
                pages, renderer = _render_browser(
                    browser_source,
                    out,
                    custom_css,
                    int(args.timeout * 1000),
                    allow_install=index + 1 == len(engines),
                )
            else:
                pages, font_name, links = _render_mupdf(
                    local_html,
                    src.resolve().parent,
                    out,
                    args.font_size,
                    custom_css,
                )
            break
        except Exception as exc:  # noqa: BLE001
            out.unlink(missing_ok=True)
            if index + 1 < len(engines):
                fallback_reason = str(exc)[:500]
                print(f"[html_to_pdf] browser 档失败，回退 mupdf: {exc}", file=sys.stderr)
                continue
            _json_error(f"渲染失败: {exc}", 2)

    print(json.dumps({
        "status": "ok",
        "output": str(out.resolve()),
        "pages": pages,
        "engine": engine,
        "source": source_kind,
        "font": font_name,
        "links": links,
        "renderer": renderer,
        "fallback_reason": fallback_reason,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
