#!/usr/bin/env python3
"""img-to-vector: raster image -> editable vector SVG (vtracer wrapper).

Run with the Python environment that has vtracer + resvg_py + Pillow:
  python trace.py <input> [opts]

CRITICAL RULE: trace quality is bounded by SOURCE RESOLUTION. Always use the
largest source the user has (e.g. a 1024px file beats a 144px file). A small
source loses every thin line no matter the settings.

Presets:
  standard  small file, blocky color patches, easy to edit in CorelDRAW
  hd        high detail, keeps thin neon lines / glow / whiskers
  light     lightweight (few paths) for heavy editing of big sources

The --preview flag renders the SVG to a PNG via resvg so you can QC the result.
"""
import argparse
import os
import sys
import io

import vtracer
try:
    import resvg_py
    from PIL import Image
    HAVE_PREVIEW = True
except Exception:
    HAVE_PREVIEW = False


PRESETS = {
    "standard": dict(filter_speckle=4, color_precision=6, layer_difference=16),
    "hd":       dict(filter_speckle=6, color_precision=8, layer_difference=12),
    "light":    dict(filter_speckle=8, color_precision=4, layer_difference=24),
}


def trace(input_path, out_path, preset, extra=None):
    p = dict(PRESETS[preset])
    if extra:
        p.update(extra)
    vtracer.convert_image_to_svg_py(
        input_path, out_path,
        colormode="color",
        hierarchical="stacked",
        mode="spline",
        corner_threshold=45,
        length_threshold=2.5,
        max_iterations=12,
        splice_threshold=32,
        path_precision=2,
        **p,
    )
    return out_path


def make_preview(svg_path, preview_path, size=512):
    if not HAVE_PREVIEW:
        print("(preview skipped: resvg_py/Pillow unavailable)")
        return None
    png = resvg_py.svg_to_bytes(svg_string=open(svg_path).read(), width=size)
    open(preview_path, "wb").write(bytes(png))
    return preview_path


def main():
    ap = argparse.ArgumentParser(description="Trace a raster image to vector SVG.")
    ap.add_argument("input", help="source PNG/JPG (use the LARGEST version available)")
    ap.add_argument("--out", help="output SVG (default: <input-stem>-矢量.svg)")
    ap.add_argument("--preset", choices=list(PRESETS), default="hd")
    ap.add_argument("--preview", action="store_true", help="also render a QC PNG")
    ap.add_argument("--filter-speckle", type=int)
    ap.add_argument("--color-precision", type=int)
    ap.add_argument("--layer-difference", type=int)
    args = ap.parse_args()

    out = args.out or (os.path.splitext(args.input)[0] + "-矢量.svg")
    extra = {k: v for k, v in dict(
        filter_speckle=args.filter_speckle,
        color_precision=args.color_precision,
        layer_difference=args.layer_difference,
    ).items() if v is not None}

    trace(args.input, out, args.preset, extra)
    size = os.path.getsize(out)
    print(f"SVG   -> {out}  ({size//1024} KB, preset={args.preset})")

    if args.preview:
        prev = os.path.splitext(out)[0] + "-preview.png"
        make_preview(out, prev)
        print(f"PREVIEW-> {prev}")


if __name__ == "__main__":
    main()
