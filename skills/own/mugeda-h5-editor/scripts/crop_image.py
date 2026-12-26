#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按目标宽高比裁切图片，避免把原图直接拉伸变形。

用法：
    python crop_image.py 输入图片 输出图片 --ratio 320/626 --anchor center
    python crop_image.py 输入图片 输出图片 --ratio 0.511 --anchor top
"""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover
    raise SystemExit("需要 Pillow：python -m pip install Pillow") from exc


def parse_ratio(text: str) -> float:
    if "/" in text:
        w, h = text.split("/", 1)
        return float(w) / float(h)
    return float(text)


def crop_to_ratio(src: Path, dst: Path, ratio: float, anchor: str, quality: int) -> None:
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        current = w / h
        if abs(current - ratio) < 1e-6:
            box = (0, 0, w, h)
        elif current > ratio:
            # 原图更宽：按高度裁左右
            new_w = round(h * ratio)
            if anchor == "left":
                left = 0
            elif anchor == "right":
                left = w - new_w
            else:
                left = (w - new_w) // 2
            box = (left, 0, left + new_w, h)
        else:
            # 原图更高：按宽度裁上下
            new_h = round(w / ratio)
            if anchor == "top":
                top = 0
            elif anchor == "bottom":
                top = h - new_h
            else:
                top = (h - new_h) // 2
            box = (0, top, w, top + new_h)

        cropped = im.crop(box)
        dst.parent.mkdir(parents=True, exist_ok=True)
        cropped.save(dst, "JPEG", quality=quality, optimize=True)
        print(f"{src.name} -> {dst.name}  crop={box}  size={cropped.size}")


def main() -> int:
    parser = argparse.ArgumentParser(description="按目标宽高比裁切图片")
    parser.add_argument("src", type=Path, help="输入图片路径")
    parser.add_argument("dst", type=Path, help="输出图片路径")
    parser.add_argument("--ratio", default="320/626", help="目标宽高比，如 320/626 或 0.511")
    parser.add_argument(
        "--anchor",
        choices=["center", "left", "right", "top", "bottom"],
        default="center",
        help="裁切锚点，默认 center",
    )
    parser.add_argument("--quality", type=int, default=94, help="JPEG 质量，默认 94")
    args = parser.parse_args()
    crop_to_ratio(args.src, args.dst, parse_ratio(args.ratio), args.anchor, args.quality)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
