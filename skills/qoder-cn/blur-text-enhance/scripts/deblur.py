"""Stage 1: load image -> grayscale cache + full-frame enhancement baselines.

Usage:
    py deblur.py INPUT [--out deblur_out] [--scale 6]

INPUT: image path (png/jpg/...) or an existing gray.npy cache; passing an
image writes <out>/gray.npy for the other scripts. Outputs: plain upscale
baseline, Richardson-Lucy at several sigmas, Wiener inverse filter and a
high-boost sharpened render.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy import ndimage


def load_gray(src, out_dir):
    """Load grayscale float64 [0,1] from an image path or .npy; cache gray.npy."""
    os.makedirs(out_dir, exist_ok=True)
    if src.lower().endswith(".npy"):
        return np.load(src)
    im = Image.open(src).convert("L")
    a = np.asarray(im).astype(np.float64) / 255.0
    np.save(os.path.join(out_dir, "gray.npy"), a)
    return a


def gauss_psf(sigma, radius=None):
    """Normalised Gaussian PSF, kernel radius 3*sigma."""
    if radius is None:
        radius = max(1, int(round(3 * sigma)))
    y, x = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    k = np.exp(-(x * x + y * y) / (2 * sigma * sigma))
    return k / k.sum()


def richardson_lucy(img, psf, iterations=120, clip=True):
    psf = psf / psf.sum()
    psf_mirror = psf[::-1, ::-1]
    rel = np.clip(img, 1e-6, None)
    est = np.full_like(img, img.mean())
    for _ in range(iterations):
        conv = ndimage.convolve(est, psf, mode="nearest")
        conv = np.clip(conv, 1e-6, None)
        ratio = rel / conv
        est = est * ndimage.convolve(ratio, psf_mirror, mode="nearest")
        if clip:
            est = np.clip(est, 0, 1)
    return est


def wiener(img, psf, snr=0.01):
    # centre the PSF at the origin (ifftshift) so Fourier phases align and the
    # result is not circularly shifted by half the kernel
    P = np.fft.fft2(np.fft.ifftshift(psf), img.shape)
    I = np.fft.fft2(img)
    W = np.conj(P) / (np.abs(P) ** 2 + snr)
    out = np.real(np.fft.ifft2(I * W))
    return np.clip(out, 0, 1)


def save(arr, name, out_dir, scale=6, extra_sharp=True):
    arr = np.asarray(arr, dtype=np.float64)
    lo, hi = arr.min(), arr.max()
    u8 = (np.clip((arr - lo) / (hi - lo + 1e-12), 0, 1) * 255).astype(np.uint8)
    p = Image.fromarray(u8)
    p = p.resize((p.width * scale, p.height * scale), Image.LANCZOS)
    p = ImageOps.autocontrast(p, cutoff=1)
    if extra_sharp:
        p = p.filter(ImageFilter.UnsharpMask(radius=6, percent=220, threshold=1))
    path = os.path.join(out_dir, name)
    p.save(path)
    print("saved", path, p.size)
    return path


def main():
    ap = argparse.ArgumentParser(description="full-frame deblur baselines (RL / Wiener / high-boost)")
    ap.add_argument("input", help="image path or gray.npy cache")
    ap.add_argument("--out", default="deblur_out", help="output directory")
    ap.add_argument("--scale", type=int, default=6, help="upscale factor for renders")
    args = ap.parse_args()

    a = load_gray(args.input, args.out)
    print("shape", a.shape, "min", round(float(a.min()), 4), "max", round(float(a.max()), 4),
          "mean", round(float(a.mean()), 4))

    # 1) plain upscale baseline
    base = Image.fromarray((a * 255).astype(np.uint8))
    big = base.resize((base.width * args.scale, base.height * args.scale), Image.LANCZOS)
    ImageOps.autocontrast(big, cutoff=1).save(os.path.join(args.out, "00_upscale6.png"))
    print("saved upscale baseline")

    # 2) Richardson-Lucy at several sigmas
    for sigma, iters in [(1.0, 150), (1.6, 200), (2.2, 250)]:
        est = richardson_lucy(a, gauss_psf(sigma), iters)
        save(est, f"10_rl_sigma{sigma}_{iters}.png", args.out, scale=args.scale)

    # 3) Wiener / regularised inverse filter in Fourier domain
    for sigma, snr in [(1.6, 0.02), (2.2, 0.005)]:
        save(wiener(a, gauss_psf(sigma), snr), f"20_wiener_sigma{sigma}_{snr}.png",
             args.out, scale=args.scale)

    # 4) unsharp + high-boost on the raw small image, then big upscale
    hs = ndimage.gaussian_filter(a, 1.2)
    boost = np.clip(a + 3.5 * (a - hs), 0, 1)
    save(boost, "30_highboost.png", args.out, scale=args.scale)
    print("DONE")


if __name__ == "__main__":
    main()
