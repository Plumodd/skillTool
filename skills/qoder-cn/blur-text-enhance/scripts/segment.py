"""Stage 5: character-run segmentation from the RL result.

Usage:
    py segment.py INPUT [--out deblur_out] [--bands r0:r1,...]

INPUT: image path or gray.npy cache. Runs RL(sigma=2.0, 400 iters), saves
rl20.npy, then per text band prints the column ink runs (>=6 px wide counts
as a character) and autocorrelation peaks of the column ink profile - the
peak lag is the character pitch, used to calibrate final.py --pitch.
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


def gauss_psf(sigma):
    r = max(1, int(round(3 * sigma)))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    k = np.exp(-(x * x + y * y) / (2 * sigma * sigma))
    return k / k.sum()


def rl(img, psf, iters):
    pm = psf[::-1, ::-1]
    rel = np.clip(img, 1e-6, None)
    est = np.full_like(img, img.mean())
    for _ in range(iters):
        c = np.clip(ndimage.convolve(est, psf, mode="nearest"), 1e-6, None)
        est = np.clip(est * ndimage.convolve(rel / c, pm, mode="nearest"), 0, 1)
    return est


def main():
    ap = argparse.ArgumentParser(description="character runs + pitch via column ink analysis")
    ap.add_argument("input", help="image path or gray.npy cache")
    ap.add_argument("--out", default="deblur_out", help="output directory")
    ap.add_argument("--bands", default=None, help="manual bands r0:r1,r0:r1 (default auto)")
    args = ap.parse_args()

    a = load_gray(args.input, args.out)
    bands = parse_bands(args.bands)
    if bands is None:
        bands = detect_bands(a)
    if not bands:
        bands = [(0, a.shape[0] - 1)]
    print("bands:", bands)

    est = rl(a, gauss_psf(2.0), 400)
    np.save(os.path.join(args.out, "rl20.npy"), est)

    for bi, (r0, r1) in enumerate(bands):
        seg = 1.0 - est[r0:r1 + 1]
        cp = seg.sum(axis=0)
        thr = max(cp.max() * 0.25, 1e-9)
        on = cp > thr
        runs = []
        i = 0
        while i < len(on):
            if on[i]:
                j = i
                while j + 1 < len(on) and on[j + 1]:
                    j += 1
                runs.append((i, j, j - i + 1))
                i = j + 1
            else:
                i += 1
        big = [r for r in runs if r[2] >= 6]
        print(f"BAND {bi+1} rows {r0}-{r1}: runs={len(runs)} chars>=6px={len(big)}")
        print("   runs:", [(x[0], x[1], x[2]) for x in runs])
        widths = [r[2] for r in big]
        if widths:
            print("   mean width", round(float(np.mean(widths)), 1))

    # autocorrelation of column ink (first band) to find character pitch
    r0, r1 = bands[0]
    seg = 1.0 - est[r0:r1 + 1]
    cp = seg.sum(axis=0)
    cp = cp - cp.mean()
    ac = np.correlate(cp, cp, "full")[len(cp) - 1:]
    ac = ac / max(ac[0], 1e-12)
    peaks = [(int(k), round(float(ac[k]), 3)) for k in range(3, min(40, len(ac) - 1))
             if ac[k] > ac[k - 1] and ac[k] > ac[k + 1]]
    print("\ncolumn autocorr peaks of first band (lag, corr):", peaks[:8])


if __name__ == "__main__":
    main()
