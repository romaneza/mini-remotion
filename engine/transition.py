"""Transisi antar scene: crossfade, slide/push, wipe, iris, door.

Layer scene baru ditempel di atas isi canvas yang sudah ada, dibatasi mask,
jadi transisi bisa dipakai tanpa mengubah cara Sequence menggambar.
"""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .motion import clamp, ease_in_out_cubic

TRANSITIONS = (
    "cut", "crossfade",
    "slide_left", "slide_right", "slide_up", "slide_down",
    "wipe_left", "wipe_right", "wipe_up", "wipe_down",
    "iris", "door", "blur",
)


def _mask(size: tuple[int, int], kind: str, p: float) -> Image.Image | None:
    w, h = size
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    if kind == "wipe_left":
        d.rectangle([0, 0, int(w * p), h], fill=255)
    elif kind == "wipe_right":
        d.rectangle([w - int(w * p), 0, w, h], fill=255)
    elif kind == "wipe_up":
        d.rectangle([0, 0, w, int(h * p)], fill=255)
    elif kind == "wipe_down":
        d.rectangle([0, h - int(h * p), w, h], fill=255)
    elif kind == "iris":
        r = p * (w * w + h * h) ** 0.5 / 2.0
        cx, cy = w / 2.0, h / 2.0
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    elif kind == "door":
        half = int(w * p / 2.0)
        d.rectangle([w // 2 - half, 0, w // 2 + half, h], fill=255)
    else:
        return None
    return m


def blend(canvas: Image.Image, layer: Image.Image, kind: str, p: float) -> Image.Image:
    """Tempel `layer` (RGBA) ke `canvas` (RGB/RGBA) sesuai transisi di progress p (0..1)."""
    p = clamp(p)
    kind = kind or "cut"
    if kind not in TRANSITIONS:
        raise ValueError(f"Transisi '{kind}' tidak dikenal. Pilihan: {', '.join(TRANSITIONS)}")
    if kind == "cut" or p >= 1.0:
        canvas.paste(layer, (0, 0), layer)
        return canvas
    if p <= 0.0:
        return canvas

    p = ease_in_out_cubic(p)

    if kind == "crossfade":
        a = layer.getchannel("A").point(lambda v: int(v * p))
        canvas.paste(layer, (0, 0), a)
        return canvas

    if kind.startswith("slide_"):
        w, h = canvas.size
        offset = {
            "slide_left": (int((1.0 - p) * w), 0),
            "slide_right": (-int((1.0 - p) * w), 0),
            "slide_up": (0, int((1.0 - p) * h)),
            "slide_down": (0, -int((1.0 - p) * h)),
        }[kind]
        canvas.paste(layer, offset, layer)
        return canvas

    if kind == "blur":
        base = canvas.filter(ImageFilter.GaussianBlur(radius=(1.0 - p) * 18.0))
        canvas.paste(base, (0, 0))
        a = layer.getchannel("A").point(lambda v: int(v * p))
        canvas.paste(layer, (0, 0), a)
        return canvas

    m = _mask(canvas.size, kind, p)
    if m is None:
        canvas.paste(layer, (0, 0), layer)
        return canvas
    a = ImageChops.multiply(layer.getchannel("A"), m)
    canvas.paste(layer, (0, 0), a)
    return canvas
