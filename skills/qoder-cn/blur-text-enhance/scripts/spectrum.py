"""Stage 2b: radial power spectrum -> implied blur sigma + honest renders.

Usage:
    py spectrum.py INPUT [--out deblur_out] [--scale 8] [--chunk 90] [--bands r0:r1,...]

INPUT: image path or gray.npy cache. Prints the radial power spectrum, the
knee radius (power < 1% of peak) and the implied sigma ~ H / (2*pi*knee).
Also renders mild high-boost and raw views per text band as reference
crops (no deconvolution) - useful as the "honest" comparison baseline.
"""
import argparse
import os

import numpy as np
from PIL import Image
from scipy import ndimage


def load_gray(src, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    if src.lower().endswith(".npy"):
        return np.load(src)
    im = Image.open(src).convert("L")
    a = np.asarray(im).astype(np.float64) / 255.0
    np.save(os.path.join(out_dir, "gray.npy"), a)
    return a


def detect_bands(a, thr=0.15):
    """Text line bands via row ink profile: (1-a).sum(axis=1) over 15% of peak."""
    prof = (1.0 - a).sum(axis=1)
    if prof.max() <= 0:
        return []
    rows = prof > prof.max() * thr
    bands = []
    i = 0
    while i < len(rows):
        if rows[i]:
            j = i
            while j + 1 < len(rows) and rows[j + 1]:
                j += 1
            bands.append((i, j))
            i = j + 1
        else:
            i += 1
    return bands


def parse_bands(spec):
    if not spec:
        return None
    bands = []
    for part in spec.split(","):
        r0, r1 = part.split(":")
        bands.append((int(r0), int(r1)))
    return bands


def render(name, arr, out_dir, bands, scale=8, chunk=90):
    lo, hi = np.percentile(arr, 0.5), np.percentile(arr, 99.5)
    u8 = (np.clip((arr - lo) / (hi - lo + 1e-9), 0, 1) * 255).astype(np.uint8)
    n_files = 0
    for bi, (r0, r1) in enumerate(bands):
        seg = u8[max(0, r0 - 3):min(u8.shape[0], r1 + 4), :]
        p = Image.fromarray(seg).resize((seg.shape[1] * scale, seg.shape[0] * scale), Image.LANCZOS)
        n = int(np.ceil(p.width / (chunk * scale)))
        for ci in range(n):
            x0 = ci * chunk * scale
            x1 = min(p.width, x0 + chunk * scale)
            if x0 >= p.width:
                break
            fp = os.path.join(out_dir, f"F{name}_{bi+1}_{ci+1}.png")
            p.crop((x0, 0, x1, p.height)).save(fp)
            n_files += 1
    print("rendered", name, "->", n_files, "crops")


def main():
    ap = argparse.ArgumentParser(description="radial power spectrum blur estimate + reference renders")
    ap.add_argument("input", help="image path or gray.npy cache")
    ap.add_argument("--out", default="deblur_out", help="output directory")
    ap.add_argument("--scale", type=int, default=8, help="crop upscale factor")
    ap.add_argument("--chunk", type=int, default=90, help="crop width in source px")
    ap.add_argument("--bands", default=None, help="manual bands r0:r1,r0:r1 (default auto)")
    args = ap.parse_args()

    a = load_gray(args.input, args.out)
    bands = parse_bands(args.bands)
    if bands is None:
        bands = detect_bands(a)
    if not bands:
        bands = [(0, a.shape[0] - 1)]
    print("bands:", bands)

    # ---- radial power spectrum: where does signal die? ----
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    F = np.fft.fftshift(np.fft.fft2((a - a.mean()) * win))
    P = np.abs(F) ** 2
    ny, nx = a.shape
    yy, xx = np.mgrid[0:ny, 0:nx]
    r = np.hypot(yy - ny / 2, (xx - nx / 2)).astype(int)
    tot = np.bincount(r.ravel(), P.ravel())
    cnt = np.bincount(r.ravel())
    rad = tot / np.maximum(cnt, 1)
    # normalise by the strongest non-DC radius: the DC bin is ~0 after mean
    # subtraction, so dividing by rad[0] would blow up the whole spectrum
    scale = max(float(rad[1:].max()) if len(rad) > 1 else 1.0, 1e-12)
    rad = rad / scale
    print("radial power spectrum (normalised to peak, freq = cycles/px along axis):")
    for k in range(1, min(24, len(rad))):
        print(f"  radius {k:>2}  (f~{k/ny:.3f} cyc/px, period {ny/max(k,1):.1f}px)  "
              f"power {rad[k]:.3e}  " + "*" * int(min(60, rad[k] * 400)))

    # Gaussian PSF implied by the spectral knee (search from k=1: DC is ~0)
    print("\nimplied blur: find radius where power < 1% of peak")
    thr = 0.01
    below = np.nonzero(rad[1:] < thr)[0]
    knee = int(below[0]) + 1 if len(below) else 0
    print("  knee radius =", knee, "-> sigma ~", round(ny / (2 * np.pi * max(knee, 1)), 2), "px")

    # ---- honest renders: no deconvolution, only mild processing ----
    mb = ndimage.gaussian_filter(a, 0.7)
    render("boost", np.clip(a + 3.0 * (a - mb), 0, 1), args.out, bands,
           scale=args.scale, chunk=args.chunk)
    render("raw", a, args.out, bands, scale=args.scale, chunk=args.chunk)
    print("files written")


if __name__ == "__main__":
    main()
