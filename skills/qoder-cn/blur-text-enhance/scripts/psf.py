"""Stage 2: pick the Gaussian PSF sigma with objective RL metrics.

Usage:
    py psf.py INPUT [--out deblur_out]

INPUT: image path or gray.npy cache (whole frame, no bands needed).
Prints a forward-model contrast check (reblur the input by each sigma) and
an RL sigma sweep scored by bimodality (Otsu between-class variance ratio,
higher = ink and paper separate better), total variation and reblur
residual. Choose the sigma with the best bimodality.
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


def bimodality(arr):
    v = arr.ravel()
    hist, edges = np.histogram(v, bins=64, range=(0, 1))
    p = hist / hist.sum()
    m = (p * ((edges[:-1] + edges[1:]) / 2)).sum()
    var = (p * (((edges[:-1] + edges[1:]) / 2) - m) ** 2).sum()
    centers = (edges[:-1] + edges[1:]) / 2
    between = 0.0
    for t in range(1, 63):
        w0 = p[:t].sum(); w1 = p[t:].sum()
        if w0 <= 0 or w1 <= 0:
            continue
        mu0 = (p[:t] * centers[:t]).sum() / w0
        mu1 = (p[t:] * centers[t:]).sum() / w1
        between = max(between, w0 * w1 * (mu0 - mu1) ** 2)
    return between / (var + 1e-12)


def main():
    ap = argparse.ArgumentParser(description="Gaussian PSF sigma sweep with objective metrics")
    ap.add_argument("input", help="image path or gray.npy cache")
    ap.add_argument("--out", default="deblur_out", help="output directory (gray.npy cache)")
    args = ap.parse_args()

    a = load_gray(args.input, args.out)

    print("forward-model check: blur sigma that reproduces observed contrast")
    print("observed min/mean/max:", round(a.min(), 4), round(a.mean(), 4), round(a.max(), 4))
    for sigma in [1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
        synth = ndimage.gaussian_filter(a, sigma)
        print(f"  reblur a by {sigma}: min {synth.min():.4f} range {synth.max()-synth.min():.4f}")

    print("\n=== RL sigma sweep, objective metrics ===")
    results = []
    for sigma in [1.0, 1.5, 2.0, 2.5, 3.0]:
        est = rl(a, gauss_psf(sigma), 400)
        b = bimodality(est)
        tv = float(np.mean(np.abs(np.diff(est, axis=1))) + np.mean(np.abs(np.diff(est, axis=0))))
        # residual: reblurred estimate vs observed
        res = float(np.sqrt(np.mean((ndimage.convolve(est, gauss_psf(sigma), mode="nearest") - a) ** 2)))
        results.append((b, sigma, tv, res))
        print(f"sigma={sigma:<4} bimod={b:.3f} TV={tv:.4f} residual={res:.5f} min={est.min():.3f}")
    print("BEST bimodality:", max(results))


if __name__ == "__main__":
    main()
