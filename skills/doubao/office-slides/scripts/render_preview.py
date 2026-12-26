#!/usr/bin/env python3
"""把 .pptx 渲染成逐页 JPG 与网格图，供版式核对。

链路：PPTX -> PDF（LibreOffice headless；本机有 WPS/PowerPoint 时可在后续版本接入）
-> 逐页 JPG（PyMuPDF）-> Pillow 拼带页码标签的 contact sheet。

用法：
    python render_preview.py deck.pptx ./preview [--dpi 100] [--cols 3]

缺渲染引擎或缺依赖时，脚本明确报错并退出；不要自行重试、杀 Office 进程或手造配置。
文本级核对（抽内容、结构校验）见 references/render-and-check.md。
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_soffice() -> str | None:
    # 只走 PATH 探测，不写死任何库外安装目录；渲染引擎缺失时按降级流程处理。
    return shutil.which("soffice") or shutil.which("libreoffice")


def pptx_to_pdf(pptx: Path, pdf: Path, soffice: str) -> None:
    profile = Path(tempfile.mkdtemp(prefix="slides-lo-profile-"))
    try:
        cmd = [
            soffice, "--headless", "--nologo", "--nodefault", "--norestore",
            f"-env:UserInstallation={profile.resolve().as_uri()}",
            "--convert-to", "pdf", "--outdir", str(pdf.parent), str(pptx),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0 or not pdf.exists():
            detail = (result.stderr or result.stdout).strip() or f"exit {result.returncode}"
            sys.exit(f"LibreOffice 渲染失败：{detail}")
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def pdf_to_pages(pdf: Path, pages_dir: Path, dpi: int) -> list[Path]:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        try:
            import pymupdf as fitz
        except ImportError as exc:
            sys.exit(f"缺少 PyMuPDF：pip install PyMuPDF 后再出图（{exc}）")
    try:
        from PIL import Image
    except ImportError as exc:
        sys.exit(f"缺少 Pillow：pip install Pillow 后再出图（{exc}）")

    pages_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(pdf))
    pages: list[Path] = []
    try:
        width = max(2, len(str(doc.page_count)))
        zoom = dpi / 72.0
        for index in range(doc.page_count):
            page = doc.load_page(index)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            out = pages_dir / f"page-{index + 1:0{width}d}.jpg"
            Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(out, quality=88)
            pages.append(out)
    finally:
        doc.close()
    return pages


def contact_sheet(pages: list[Path], out: Path, cols: int) -> None:
    from PIL import Image, ImageDraw

    if not pages:
        sys.exit("无页面图像")
    label_h, pad, thumb_w = 28, 10, 480
    first = Image.open(pages[0])
    thumb_h = int(first.height * thumb_w / first.width)
    rows = (len(pages) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (thumb_w + pad) + pad,
                              rows * (thumb_h + label_h + pad) + pad), "#e8e8e8")
    draw = ImageDraw.Draw(sheet)
    for i, page in enumerate(pages):
        im = Image.open(page).resize((thumb_w, thumb_h))
        x = pad + (i % cols) * (thumb_w + pad)
        y = pad + (i // cols) * (thumb_h + label_h + pad)
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + thumb_h + 6), f"slide {i + 1}", fill="#333333")
    sheet.save(out, quality=88)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("output_dir")
    ap.add_argument("--dpi", type=int, default=100)
    ap.add_argument("--cols", type=int, default=3)
    args = ap.parse_args()

    pptx = Path(args.pptx).resolve()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / (pptx.stem + ".pdf")

    soffice = find_soffice()
    if not soffice:
        sys.exit("本机未找到 LibreOffice（soffice）：无法渲染预览。"
                 "可安装 LibreOffice 后重试；当前请用 extract_text.py 做文本级核对。")

    pptx_to_pdf(pptx, pdf, soffice)
    pages = pdf_to_pages(pdf, out / "pages", args.dpi)
    contact_sheet(pages, out / "contact_sheet.jpg", args.cols)
    print(f"OK: {len(pages)} 页 -> {out}")
    for page in pages:
        print(f"  {page}")
    print(f"网格图: {out / 'contact_sheet.jpg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
