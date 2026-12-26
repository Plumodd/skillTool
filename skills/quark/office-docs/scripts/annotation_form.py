#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
非可填充 PDF 表单处理模块

提供两个子命令：
  validate - 校验 fields.json 中边界框的合法性（重叠、高度等）
  fill     - 根据 fields.json 在 PDF 上添加文本注解
"""

import argparse
import json
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import FreeText


class AnnotationFormFiller:
    """通过 FreeText 注解在非可填充 PDF 上填写表单内容"""

    def __init__(self, pdf_path: str):
        self._pdf_path = pdf_path

    def fill(self, fields_json_path: str, output_path: str):
        """读取 fields.json，将文本注解写入 PDF 并保存"""
        with open(fields_json_path, "r", encoding="utf-8") as fp:
            spec = json.load(fp)

        reader = PdfReader(self._pdf_path)
        writer = PdfWriter()
        writer.append(reader)

        # 预计算每页的 PDF 物理尺寸
        page_sizes = {}
        for i, pg in enumerate(reader.pages):
            mb = pg.mediabox
            page_sizes[i + 1] = (float(mb.width), float(mb.height))

        written = 0
        for item in spec["form_fields"]:
            pg_num = item["page_number"]
            entry = item.get("entry_text")
            if not entry or not entry.get("text"):
                continue

            pg_info = next(p for p in spec["pages"] if p["page_number"] == pg_num)
            pw, ph = page_sizes[pg_num]
            iw, ih = pg_info["image_width"], pg_info["image_height"]
            bbox = item["entry_bounding_box"]

            # 坐标系转换：图片坐标 (左上原点, y向下) → PDF坐标 (左下原点, y向上)
            sx, sy = pw / iw, ph / ih
            pdf_rect = (
                bbox[0] * sx,
                ph - bbox[3] * sy,
                bbox[2] * sx,
                ph - bbox[1] * sy,
            )

            note = FreeText(
                text=entry["text"],
                rect=pdf_rect,
                font=entry.get("font", "Arial"),
                font_size=f"{entry.get('font_size', 14)}pt",
                font_color=entry.get("font_color", "000000"),
                border_color=None,
                background_color=None,
            )
            writer.add_annotation(page_number=pg_num - 1, annotation=note)
            written += 1

        from ai_label import add_ai_generated_label
        add_ai_generated_label(writer)

        with open(output_path, "wb") as out:
            writer.write(out)
        print(f"已添加 {written} 条注解，保存到 {output_path}")


def validate_field_layout(fields_json_path: str) -> list[str]:
    """校验 fields.json 中的边界框布局，返回诊断消息列表

    检查项：
    1. 同页内任意两个边界框不能重叠（边缘接触不算）
    2. 输入区域高度不能小于字体大小
    """
    with open(fields_json_path, "r", encoding="utf-8") as fp:
        spec = json.load(fp)

    items = spec["form_fields"]
    log = [f"共 {len(items)} 个字段"]

    # 展开所有矩形：每个字段产生 label + entry 两个矩形
    rects = []
    for item in items:
        rects.append(("label", item["label_bounding_box"], item))
        rects.append(("entry", item["entry_bounding_box"], item))

    ok = True
    n = len(rects)
    for i in range(n):
        kind_i, box_i, field_i = rects[i]

        # 与后续矩形做碰撞检测
        for j in range(i + 1, n):
            kind_j, box_j, field_j = rects[j]
            if field_i["page_number"] != field_j["page_number"]:
                continue
            if not _boxes_collide(box_i, box_j):
                continue

            ok = False
            if field_i is field_j:
                log.append(
                    f"FAILURE: `{field_i['description']}` 的标签框与输入框重叠 "
                    f"({box_i}, {box_j})"
                )
            else:
                log.append(
                    f"FAILURE: `{field_i['description']}` 的{kind_i}框 ({box_i}) "
                    f"与 `{field_j['description']}` 的{kind_j}框 ({box_j}) 重叠"
                )
            if len(log) >= 20:
                log.append("错误过多，请先修正后重试")
                return log

        # 输入框高度校验
        if kind_i == "entry" and "entry_text" in field_i:
            fs = field_i["entry_text"].get("font_size", 14)
            box_h = box_i[3] - box_i[1]
            if box_h < fs:
                ok = False
                log.append(
                    f"FAILURE: `{field_i['description']}` 输入框高度 {box_h} "
                    f"不足以容纳字号 {fs}"
                )
                if len(log) >= 20:
                    log.append("错误过多，请先修正后重试")
                    return log

    if ok:
        log.append("SUCCESS: All bounding boxes are valid")
    return log


def _boxes_collide(a: list, b: list) -> bool:
    """判断两个 [left, top, right, bottom] 矩形是否有面积重叠"""
    if a[0] >= b[2] or b[0] >= a[2]:
        return False
    if a[1] >= b[3] or b[1] >= a[3]:
        return False
    return True


def _build_parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description="非可填充 PDF 表单处理工具")
    sub = top.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="校验 fields.json 边界框")
    p_val.add_argument("fields_json", help="fields.json 路径")

    p_fill = sub.add_parser("fill", help="在 PDF 上添加文本注解")
    p_fill.add_argument("pdf", help="输入 PDF 路径")
    p_fill.add_argument("fields_json", help="fields.json 路径")
    p_fill.add_argument("output_pdf", help="输出 PDF 路径")

    return top


if __name__ == "__main__":
    args = _build_parser().parse_args()

    if args.command == "validate":
        messages = validate_field_layout(args.fields_json)
        for m in messages:
            print(m)

    elif args.command == "fill":
        AnnotationFormFiller(args.pdf).fill(args.fields_json, args.output_pdf)
