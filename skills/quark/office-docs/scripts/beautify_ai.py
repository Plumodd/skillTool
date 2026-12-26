from __future__ import annotations

import shutil
import sys
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas


def set_alpha(c: canvas.Canvas, fill: float | None = None, stroke: float | None = None) -> None:
    """Set transparency when supported by the ReportLab backend."""
    if fill is not None:
        c.setFillAlpha(fill)
    if stroke is not None:
        c.setStrokeAlpha(stroke)


def build_overlay(width: float, height: float) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height), pageCompression=1)

    cyan = (0.58, 0.86, 0.96)
    ice = (0.88, 0.95, 0.98)
    coral = (0.92, 0.40, 0.30)
    navy = (0.02, 0.08, 0.14)

    # A very light blue-black veil unifies the collage without obscuring the
    # existing artwork or its text.
    c.saveState()
    c.setFillColorRGB(*navy)
    set_alpha(c, fill=0.045)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.restoreState()

    # Editorial frame: a quiet outer keyline plus a thinner inner keyline.
    c.saveState()
    c.setStrokeColorRGB(*cyan)
    c.setLineWidth(0.55)
    set_alpha(c, stroke=0.58)
    c.rect(12, 12, width - 24, height - 24, fill=0, stroke=1)
    c.setStrokeColorRGB(*ice)
    c.setLineWidth(0.25)
    set_alpha(c, stroke=0.24)
    c.rect(17, 17, width - 34, height - 34, fill=0, stroke=1)
    c.restoreState()

    # Four restrained registration brackets give the page a more intentional,
    # exhibition-board finish while leaving the content area clear.
    bracket = 10
    inset = 12
    c.saveState()
    c.setLineWidth(1.1)
    c.setStrokeColorRGB(*cyan)
    set_alpha(c, stroke=0.80)
    for x, y, sx, sy in (
        (inset, height - inset, 1, -1),
        (width - inset, height - inset, -1, -1),
        (inset, inset, 1, 1),
        (width - inset, inset, -1, 1),
    ):
        c.line(x, y, x + sx * bracket, y)
        c.line(x, y, x, y + sy * bracket)
    c.restoreState()

    # Small running header in the dark upper-right area.
    c.saveState()
    c.setFillColorRGB(*cyan)
    set_alpha(c, fill=0.78)
    c.setFont("Helvetica", 5.2)
    c.drawRightString(width - 25, height - 20, "IMMERSIVE BREATH LAB  /  2026")
    c.setStrokeColorRGB(*coral)
    c.setLineWidth(1.0)
    set_alpha(c, stroke=0.86)
    c.line(width - 88, height - 29, width - 25, height - 29)
    c.restoreState()

    # Consistent section rules. Coordinates follow the original A4 grid and
    # intentionally sit in the existing dark gutters, rather than over text.
    rules = (
        (24, 698, 62),
        (360, 698, 62),
        (24, 560, 88),
        (360, 500, 72),
        (24, 425, 112),
        (360, 402, 72),
        (24, 280, 112),
        (282, 280, 112),
        (350, 128, 112),
    )
    c.saveState()
    c.setStrokeColorRGB(*cyan)
    c.setLineWidth(0.75)
    set_alpha(c, stroke=0.58)
    for x, y, length in rules:
        c.line(x, y, x + length, y)
        c.setLineWidth(1.6)
        c.line(x, y, x + 7, y)
        c.setLineWidth(0.75)
    c.restoreState()

    # A tiny footer keeps the identity visible even when the page is viewed
    # as a thumbnail or printed on a board.
    c.saveState()
    c.setFillColorRGB(*ice)
    set_alpha(c, fill=0.50)
    c.setFont("Helvetica", 4.7)
    c.drawString(24, 21, "A ROOM OF LUNGS  ·  MULTI-SENSORY BREATH INTERACTION")
    c.setFillColorRGB(*cyan)
    set_alpha(c, fill=0.72)
    c.drawRightString(width - 24, 21, "R01  /  CONCEPT BOARD")
    c.restoreState()

    c.showPage()
    c.save()
    return buf.getvalue()


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: beautify_ai.py SOURCE OUTPUT_PDF OUTPUT_AI")

    source = Path(sys.argv[1])
    output_pdf = Path(sys.argv[2])
    output_ai = Path(sys.argv[3])
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    output_ai.parent.mkdir(parents=True, exist_ok=True)

    source_reader = PdfReader(str(source))
    if len(source_reader.pages) != 1:
        raise ValueError(f"Expected one page, found {len(source_reader.pages)}")
    source_page = source_reader.pages[0]
    width = float(source_page.mediabox.width)
    height = float(source_page.mediabox.height)

    overlay_reader = PdfReader(BytesIO(build_overlay(width, height)))
    source_page.merge_page(overlay_reader.pages[0], over=True)

    writer = PdfWriter()
    for page in source_reader.pages:
        writer.add_page(page)
    writer.add_metadata(
        {
            "/Title": "<PROJECT> - 美化版",
            "/Subject": "A Room of Lungs / visual system refinement",
            "/Creator": "Illustrator-compatible visual refinement",
        }
    )
    with output_pdf.open("wb") as handle:
        writer.write(handle)

    # The AI format is PDF-compatible in the source file. Keep the same
    # validated PDF bytes under an .ai extension so it can be opened in
    # Illustrator as a visual, layered-on-top refinement.
    shutil.copyfile(output_pdf, output_ai)


if __name__ == "__main__":
    main()
