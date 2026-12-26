#!/usr/bin/env python3
"""Extract plain-text / Markdown from a .pptx file using python-pptx only.

This is a drop-in replacement for `python -m markitdown deck.pptx` for the pptx
skill's text-extraction / diff / QA workflow. It intentionally reproduces
markitdown's PPTX-to-Markdown output shape (slide markers, `# title`, image alt
text, Markdown tables, chart tables, `### Notes:`) so that existing reference
diffs and placeholder greps keep working — but without pulling in markitdown's
heavy, here-unused dependencies (magika/onnxruntime ~70M, pdfminer, etc.).

Usage:
    python scripts/shared/extract_text.py presentation.pptx           # -> stdout
    python scripts/shared/extract_text.py presentation.pptx out.md    # -> file
"""

import html
import re
import sys

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


def _is_picture(shape) -> bool:
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        return True
    if shape.shape_type == MSO_SHAPE_TYPE.PLACEHOLDER and hasattr(shape, "image"):
        return True
    return False


def _is_table(shape) -> bool:
    return shape.shape_type == MSO_SHAPE_TYPE.TABLE


def _alt_text(shape) -> str:
    """Read the deck-embedded alt text (cNvPr/@descr), namespace-agnostic."""
    try:
        nodes = shape._element.xpath(".//*[local-name()='cNvPr']")
        if nodes:
            return nodes[0].get("descr", "") or ""
    except Exception:
        pass
    return ""


def _table_to_markdown(table) -> str:
    # Mirror markitdown: build an HTML table, then emit a standard Markdown
    # table (identical to what its html->markdown pass produces).
    rows = list(table.rows)
    lines = []
    for i, row in enumerate(rows):
        cells = [html.escape(cell.text) for cell in row.cells]
        lines.append("| " + " | ".join(cells) + " |")
        if i == 0:
            lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
    return "\n".join(lines) + "\n"


def _chart_to_markdown(chart) -> str:
    try:
        md = "\n\n### Chart"
        if chart.has_title:
            md += f": {chart.chart_title.text_frame.text}"
        md += "\n\n"
        category_names = [c.label for c in chart.plots[0].categories]
        series_names = [s.name for s in chart.series]
        data = [["Category"] + series_names]
        for idx, category in enumerate(category_names):
            row = [category]
            for series in chart.series:
                row.append(series.values[idx])
            data.append(row)
        table = ["| " + " | ".join(map(str, row)) + " |" for row in data]
        separator = "|" + "|".join(["---"] * len(data[0])) + "|"
        return md + "\n".join([table[0], separator] + table[1:])
    except ValueError as e:
        if "unsupported plot type" in str(e):
            return "\n\n[unsupported chart]\n\n"
        return "\n\n[unsupported chart]\n\n"
    except Exception:
        return "\n\n[unsupported chart]\n\n"


def _sort_key(shape):
    return (
        float("-inf") if not shape.top else shape.top,
        float("-inf") if not shape.left else shape.left,
    )


def convert(path: str) -> str:
    presentation = Presentation(path)
    md = ""
    slide_num = 0
    for slide in presentation.slides:
        slide_num += 1
        md += f"\n\n<!-- Slide number: {slide_num} -->\n"
        title = slide.shapes.title

        def render(shape):
            nonlocal md
            if _is_picture(shape):
                alt_text = _alt_text(shape) or shape.name
                alt_text = re.sub(r"[\r\n\[\]]", " ", alt_text)
                alt_text = re.sub(r"\s+", " ", alt_text).strip()
                filename = re.sub(r"\W", "", shape.name) + ".jpg"
                md += "\n![" + alt_text + "](" + filename + ")\n"

            if _is_table(shape):
                md += _table_to_markdown(shape.table)

            if shape.has_chart:
                md += _chart_to_markdown(shape.chart)
            elif shape.has_text_frame:
                if shape == title:
                    md += "# " + shape.text.lstrip() + "\n"
                else:
                    md += shape.text + "\n"

            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                for subshape in sorted(shape.shapes, key=_sort_key):
                    render(subshape)

        for shape in sorted(slide.shapes, key=_sort_key):
            render(shape)

        md = md.strip()

        if slide.has_notes_slide:
            md += "\n\n### Notes:\n"
            notes_frame = slide.notes_slide.notes_text_frame
            if notes_frame is not None:
                md += notes_frame.text
            md = md.strip()

    return md.strip()


def main(argv):
    if len(argv) < 2:
        sys.stderr.write("usage: extract_text.py <deck.pptx> [out.md]\n")
        return 2
    # Trailing newline matches `python -m markitdown`'s CLI print behavior,
    # so redirected diffs (`... > ref.md`) stay byte-identical.
    text = convert(argv[1]) + "\n"
    if len(argv) >= 3:
        with open(argv[2], "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
