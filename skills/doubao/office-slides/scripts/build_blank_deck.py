#!/usr/bin/env python3
"""生成一份空白（或带标题占位）的 .pptx，用于最小任务验证与起步骨架。

用法：
    python build_blank_deck.py --slides 3 --out ./deck.pptx
    python build_blank_deck.py --slides 3 --title "汇报标题" --out ./deck.pptx

依赖 python-pptx；产物落在调用方指定路径，不写进技能目录。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
except ImportError as exc:  # 给出可操作的提示，不裸奔 traceback
    sys.exit(f"缺少 python-pptx：请先安装（pip install python-pptx）。原始错误：{exc}")


def build(slide_count: int, title: str | None, out_path: Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for index in range(slide_count):
        slide = prs.slides.add_slide(blank)
        if index == 0 and title:
            box = slide.shapes.add_textbox(Inches(1), Inches(2.6), Inches(11.3), Inches(1.5))
            para = box.text_frame.paragraphs[0]
            para.text = title
            para.font.size = Pt(36)
            para.font.bold = True
        else:
            box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(11.3), Inches(1))
            box.text_frame.paragraphs[0].text = f"第 {index + 1} 页"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="生成空白 .pptx 骨架")
    parser.add_argument("--slides", type=int, default=3, help="页数（默认 3）")
    parser.add_argument("--title", default=None, help="首页标题（可选）")
    parser.add_argument("--out", required=True, help="输出 .pptx 路径")
    args = parser.parse_args()

    if args.slides < 1:
        sys.exit("页数必须 ≥ 1")
    out = build(args.slides, args.title, Path(args.out))
    print(f"OK: 已生成 {args.slides} 页 -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
