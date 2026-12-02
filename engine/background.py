"""Background: gradient, vignette, grain statis.

Grain dibuat sekali dengan seed tetap (bukan per frame), kalau tidak akan
berkedip seperti TV rusak.
"""
import numpy as np
from PIL import Image


def gradient(size: tuple[int, int], top: tuple, bottom: tuple, horizontal: bool = False) -> Image.Image:
    w, h = size
    n = w if horizontal else h
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    if horizontal:
        t = t[None, :, None]
    else:
        t = t[:, None, None]
    top_a = np.array(top[:3], dtype=np.float32)[None, None, :]
    bot_a = np.array(bottom[:3], dtype=np.float32)[None, None, :]
    arr = top_a * (1.0 - t) + bot_a * t
    arr = np.broadcast_to(arr, (h, w, 3))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def vignette(img: Image.Image, strength: float = 0.5) -> Image.Image:
    if strength <= 0:
        return img
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    mask = np.clip(1.0 - strength * np.clip((r - 0.55) / 0.85, 0, 1) ** 1.6, 0, 1)
    arr = np.asarray(img, dtype=np.float32) * mask[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), img.mode)


def grain(img: Image.Image, amount: float = 6.0, seed: int = 7) -> Image.Image:
    """amount = simpangan standar noise (0 = mati)."""
    if amount <= 0:
        return img
    rng = np.random.default_rng(seed)
    w, h = img.size
    noise = rng.normal(0.0, amount, (h, w, 1)).astype(np.float32)
    arr = np.asarray(img, dtype=np.float32) + noise
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), img.mode)
