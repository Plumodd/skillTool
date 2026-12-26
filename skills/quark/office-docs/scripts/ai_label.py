#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF AI 生成标识工具

在 PDF 最后一页右下角添加"内容由 AI 生成"标识。
供 form_fields.py、annotation_form.py、add_watermark.py 等修改 PDF 内容的脚本调用。
"""

import io
from pathlib import Path, PurePath
from typing import Union

import fitz
from pypdf import PdfReader, PdfWriter

# 标识文字使用宿主系统 CJK 字体；库内不捆绑字体（见 references/fonts-and-cjk.md）
_SCRIPT_DIR = Path(__file__).resolve().parent


def _resolve_cjk_font() -> "Path | None":
    """在宿主系统字体目录中查找可用 CJK 字体，找不到返回 None。"""
    import os
    import sys
    names = ("msyh", "NotoSansCJK", "NotoSansSC", "wqy-microhei", "wqy-zenhei", "simsun", "songti")
    dirs = []
    if sys.platform == "win32":
        dirs.append(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts")
    elif sys.platform == "darwin":
        dirs += [Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
    else:
        dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                 Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
    for d in dirs:
        if not d.exists():
            continue
        for ext in ("*.ttc", "*.ttf", "*.otf"):
            for hit in sorted(d.rglob(ext)):
                if any(n.lower() in hit.name.lower() for n in names):
                    return hit
    return None


_FONT_PATH = _resolve_cjk_font()

_LABEL_TEXT = "内容由 AI 生成"
_LABEL_FONT_SIZE = 8
_LABEL_COLOR = (0.35, 0.35, 0.35)
_MARGIN_RIGHT = 10
_MARGIN_BOTTOM = 10


def add_ai_generated_label(target: Union[PdfWriter, str, "Path"]) -> None:
    """添加"内容由 AI 生成"标识，支持两种目标：

    1. PdfWriter 实例：在最后一页右下角绘制标识，应在 writer.write() 之前调用；
    2. PDF 文件路径（str / Path）：对该文件就地补加标识（幂等，已含标识则跳过）。
       适用于 doc.build() / writer.write() 已经落盘之后补调的场景。

    透明度（fill_opacity）仅作用于标识文字自身所在的内容流块（q/Q + 专属
    ExtGState），不会改动页面其余内容——正文颜色与透明度保持原样。

    Args:
        target: PdfWriter 实例，或 PDF 文件路径
    """
    if isinstance(target, (str, PurePath)):
        _label_pdf_file(Path(target))
        return

    writer = target
    if len(writer.pages) == 0:
        return

    # 序列化 writer → PyMuPDF 在最后一页右下角嵌入自带字体标签 → 写回 writer
    buf = io.BytesIO()
    writer.write(buf)
    doc = fitz.open(stream=buf.getvalue(), filetype="pdf")
    try:
        _draw_label_on_last_page(doc)
        out = io.BytesIO()
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()

    labeled = PdfReader(io.BytesIO(out.getvalue()))
    while len(writer.pages) > 0:
        writer.remove_page(0)
    for p in labeled.pages:
        writer.add_page(p)


def _draw_label_on_last_page(doc: "fitz.Document") -> bool:
    """在文档最后一页右下角绘制标识；已存在标识时不重复绘制。

    Returns:
        是否实际绘制了标识
    """
    page = doc[-1]
    if page.search_for(_LABEL_TEXT):
        return False
    if not _FONT_PATH.exists():
        return False
    font = fitz.Font(fontfile=str(_FONT_PATH))
    text_width = font.text_length(_LABEL_TEXT, _LABEL_FONT_SIZE)
    point = fitz.Point(
        page.rect.width - text_width - _MARGIN_RIGHT,
        page.rect.height - _MARGIN_BOTTOM,
    )
    page.insert_text(
        point, _LABEL_TEXT, fontname="ailabel", fontfile=str(_FONT_PATH),
        fontsize=_LABEL_FONT_SIZE, color=_LABEL_COLOR, fill_opacity=0.85,
    )
    return True


def _label_pdf_file(path: Path) -> None:
    """对已落盘的 PDF 文件就地补加标识（幂等）。"""
    if not path.exists():
        raise FileNotFoundError(f"PDF 文件不存在: {path}")
    doc = fitz.open(str(path))
    try:
        if not _draw_label_on_last_page(doc):
            return
        tmp = io.BytesIO()
        doc.save(tmp, garbage=3, deflate=True)
    finally:
        doc.close()
    path.write_bytes(tmp.getvalue())


def ensure_ai_label(input_path: str, output_path: str) -> None:
    """对已有 PDF 文件补加 AI 生成标识并写入新文件。

    用于兜底场景：临时脚本生成 PDF 时忘记调用 add_ai_generated_label，
    可用此函数对输出文件进行后处理。

    Args:
        input_path: 输入 PDF 文件路径
        output_path: 输出 PDF 文件路径（可与输入相同）
    """
    reader = PdfReader(input_path)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    add_ai_generated_label(writer)
    with open(output_path, "wb") as output_file:
        writer.write(output_file)


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("用法: python ai_label.py <input.pdf> <output.pdf>")
        print("  对已有 PDF 补加「内容由 AI 生成」标识")
        sys.exit(1)

    ensure_ai_label(sys.argv[1], sys.argv[2])
    print(f"已添加 AI 生成标识: {sys.argv[2]}")
