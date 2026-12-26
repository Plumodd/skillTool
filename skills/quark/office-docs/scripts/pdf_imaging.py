#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF 页面图片处理模块

提供两个子命令：
  render   - 将 PDF 每页渲染为 PNG 图片（使用 PyMuPDF，纯 Python，无需 poppler）
  overlay  - 在页面图片上叠加边界框标注，生成验证图
"""

import argparse
import json
import os
import sys

import fitz  # PyMuPDF
from PIL import Image, ImageDraw


class PdfPageRenderer:
    """将 PDF 页面渲染为图片，并支持在图片上叠加标注"""

    DEFAULT_DPI = 200
    DEFAULT_MAX_SIZE = 1000

    def __init__(self, pdf_path: str):
        self._pdf_path = pdf_path

    def render_all_pages(self, dest_dir: str, max_size: int = DEFAULT_MAX_SIZE):
        """将 PDF 所有页面渲染为 PNG 并保存到目标目录

        使用 PyMuPDF（纯 pip 安装，无需 poppler 等系统级依赖）进行渲染。
        """
        os.makedirs(dest_dir, exist_ok=True)
        pdf_doc = fitz.open(self._pdf_path)
        total_pages = len(pdf_doc)
        zoom = self.DEFAULT_DPI / 72
        matrix = fitz.Matrix(zoom, zoom)

        for idx in range(total_pages):
            page = pdf_doc[idx]
            pixmap = page.get_pixmap(matrix=matrix)
            img = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            img = self._fit_within(img, max_size)
            out_path = os.path.join(dest_dir, f"page_{idx + 1}.png")
            img.save(out_path)
            print(f"\u7b2c {idx + 1} \u9875 \u2192 {out_path} ({img.size[0]}x{img.size[1]})")

        pdf_doc.close()
        print(f"\u5171\u6e32\u67d3 {total_pages} \u9875")

    @staticmethod
    def draw_field_boxes(
        page_num: int,
        fields_json_path: str,
        source_image_path: str,
        output_image_path: str,
    ):
        """在页面图片上绘制表单字段的边界框

        输入区域用红色标注，标签区域用蓝色标注。
        """
        with open(fields_json_path, "r", encoding="utf-8") as fp:
            data = json.load(fp)

        canvas = Image.open(source_image_path).copy()
        painter = ImageDraw.Draw(canvas)
        drawn = 0

        for item in data["form_fields"]:
            if item["page_number"] != page_num:
                continue
            painter.rectangle(item["entry_bounding_box"], outline="red", width=2)
            painter.rectangle(item["label_bounding_box"], outline="blue", width=2)
            drawn += 2

        canvas.save(output_image_path)
        print(f"\u9a8c\u8bc1\u56fe\u5df2\u4fdd\u5b58: {output_image_path} (\u6807\u6ce8 {drawn} \u4e2a\u6846)")

    @staticmethod
    def _fit_within(img: Image.Image, limit: int) -> Image.Image:
        """等比缩放图片使宽高均不超过 limit"""
        w, h = img.size
        if w <= limit and h <= limit:
            return img
        ratio = min(limit / w, limit / h)
        return img.resize((int(w * ratio), int(h * ratio)))


def _build_parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description="PDF \u9875\u9762\u56fe\u7247\u5904\u7406\u5de5\u5177")
    sub = top.add_subparsers(dest="command", required=True)

    p_render = sub.add_parser("render", help="\u6e32\u67d3 PDF \u9875\u9762\u4e3a PNG")
    p_render.add_argument("pdf", help="PDF \u6587\u4ef6\u8def\u5f84")
    p_render.add_argument("output_dir", help="\u8f93\u51fa\u76ee\u5f55")

    p_overlay = sub.add_parser("overlay", help="\u5728\u9875\u9762\u56fe\u7247\u4e0a\u53e0\u52a0\u8fb9\u754c\u6846\u6807\u6ce8")
    p_overlay.add_argument("page", type=int, help="\u9875\u7801\uff08\u4ece1\u5f00\u59cb\uff09")
    p_overlay.add_argument("fields_json", help="fields.json \u8def\u5f84")
    p_overlay.add_argument("input_image", help="\u8f93\u5165\u56fe\u7247\u8def\u5f84")
    p_overlay.add_argument("output_image", help="\u8f93\u51fa\u56fe\u7247\u8def\u5f84")

    return top


if __name__ == "__main__":
    args = _build_parser().parse_args()

    if args.command == "render":
        PdfPageRenderer(args.pdf).render_all_pages(args.output_dir)

    elif args.command == "overlay":
        PdfPageRenderer.draw_field_boxes(
            args.page, args.fields_json, args.input_image, args.output_image
        )
