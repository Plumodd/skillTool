"""Flagship end-to-end blur-text enhancement.

Usage:
    py final.py INPUT [--out deblur_out] [--scale 10] [--chars 4] [--pitch 20]
                 [--sweep-iters 1200] [--iters 800] [--sigma 1.7] [--bands r0:r1,...]

INPUT: image path or gray.npy cache. Pipeline:
  1. estimate_sigma -> NLM denoise (patch 5 / distance 6 / h=0.01)
  2. Richardson-Lucy sigma sweep 1.0-4.0, contrast-recovery metrics per sigma
  3. RL at the best sigma (default 1.7) -> percentile stretch -> big LANCZOS
     upscale -> per-band character crops (G<tag>_<band>_<chunk>.png)
  4. per-band blank-column gap detection (>=5 px) for layout recovery
For large or slow inputs lower --sweep-iters (a 300-iteration coarse sweep is
usually enough to rank sigmas).
"""
import argparse
import os

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.restoration import denoise_nl_means, estimate_sigma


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


def gauss_psf(s):
    r = max(1, int(round(3 * s)))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    k = np.exp(-(x * x + y * y) / (2 * s * s))
    return k / k.sum()


def rl(img, psf, iters):
    pm = psf[::-1, ::-1]
    rel = np.clip(img, 1e-6, None)
    est = np.full_like(img, img.mean())
    for _ in range(iters):
        c = np.clip(ndimage.convolve(est, psf, mode="nearest"), 1e-6, None)
        est = np.clip(est * ndimage.convolve(rel / c, pm, mode="nearest"), 0, 1)
    return est


def save(arr, tag, out_dir, bands, scale=10, chars=4, pitch=20):
    lo, hi = np.percentile(arr, 0.5), np.percentile(arr, 99.5)
    u8 = (np.clip((arr - lo) / (hi - lo + 1e-9), 0, 1) * 255).astype(np.uint8)
    made = []
    for bi, (r0, r1) in enumerate(bands):
        seg = u8[max(0, r0 - 2):min(u8.shape[0], r1 + 3), :]
        p = Image.fromarray(seg).resize((seg.shape[1] * scale, seg.shape[0] * scale), Image.LANCZOS)
        w = p.width
        n = int(np.ceil(w / (chars * pitch * scale)))
        for ci in range(n):
            x0 = ci * chars * pitch * scale
            x1 = min(w, x0 + chars * pitch * scale + 30)
            if x0 >= w:
                break
            c = p.crop((x0, 0, x1, p.height))
            fp = os.path.join(out_dir, f"G{tag}_{bi+1}_{ci+1}.png")
            c.save(fp)
            made.append(fp)
    return made


def main():
    ap = argparse.ArgumentParser(description="NLM + Richardson-Lucy end-to-end text enhancement")
    ap.add_argument("input", help="image path or gray.npy cache")
    ap.add_argument("--out", default="deblur_out", help="output directory")
    ap.add_argument("--scale", type=int, default=10, help="crop upscale factor")
    ap.add_argument("--chars", type=int, default=4, help="characters per crop")
    ap.add_argument("--pitch", type=int, default=20, help="approx character pitch in px")
    ap.add_argument("--sweep-iters", type=int, default=1200, help="RL iterations during sigma sweep")
    ap.add_argument("--iters", type=int, default=800, help="RL iterations for the final render")
    ap.add_argument("--sigma", type=float, default=1.7, help="final RL sigma")
    ap.add_argument("--bands", default=None, help="manual bands r0:r1,r0:r1 (default auto)")
    args = ap.parse_args()

    a = load_gray(args.input, args.out)
    bands = parse_bands(args.bands)
    if bands is None:
        bands = detect_bands(a)
    if not bands:
        bands = [(0, a.shape[0] - 1)]
    print("bands:", bands)

    # --- 1. noise level ---
    es = estimate_sigma(a)
    print("estimated noise sigma:", round(float(es), 5),
          "-> contrast-normalised:", round(float(es) / 0.25, 4))

    # --- 2. NLM denoise then RL ---
    dn = np.clip(denoise_nl_means(a, patch_size=5, patch_distance=6, h=0.01, fast_mode=True,
                                  sigma=float(es), channel_axis=None), 0, 1)
    print("denoised; delta from raw:", round(float(np.abs(dn - a).mean()), 5))

    print("\n=== RL sigma sweep on denoised: contrast recovered ===")
    for s in [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]:
        e = rl(dn, gauss_psf(s), args.sweep_iters)
        ink = 1.0 - e
        frac_dark = float((ink > 0.6).mean())
        print(f"  sigma={s:<4} min={e.min():.3f} p5={np.percentile(e,5):.3f} "
              f"dark-pixels={frac_dark*100:.2f}%  inkmean={ink.mean():.4f}")

    est = rl(dn, gauss_psf(args.sigma), args.iters)
    made = save(est, "RL", args.out, bands, scale=args.scale, chars=args.chars, pitch=args.pitch)
    print(f"NLM+RL(sigma={args.sigma}) produced {len(made)} crops")

    # --- 3. layout / segmentation structure (honest, recoverable info) ---
    print("\n=== layout structure ===")
    for bi, (r0, r1) in enumerate(bands):
        ink = (1.0 - a[r0:r1 + 1]).sum(axis=0)
        blank = ink < 0.01 * (r1 - r0 + 1)
        runs = []
        i = 0
        while i < len(blank):
            if blank[i]:
                j = i
                while j + 1 < len(blank) and blank[j + 1]:
                    j += 1
                if j - i + 1 >= 5:
                    runs.append((i, j))
                i = j + 1
            else:
                i += 1
        print(f"BAND {bi+1}: low-ink gaps (>=5px): {runs}")
        print(f"  ink total {ink.sum():.0f}  peak {ink.max():.1f}  at x={int(np.argmax(ink))}")


if __name__ == "__main__":
    main()
