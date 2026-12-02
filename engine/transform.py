"""Transform layer: satu tempat untuk geser, scale, rotate, opacity, dan reveal.

Semua komponen menggambar dirinya ke tile RGBA lalu memanggil `composite()`,
jadi animasi apa pun bisa dipakai di komponen apa pun.
"""
from PIL import Image

RESAMPLE = Image.Resampling.LANCZOS


def _apply_reveal(tile: Image.Image, direction: str, p: float) -> tuple[Image.Image, int, int]:
    """Potong tile sesuai arah reveal. Return (tile, geser_x, geser_y)."""
    w, h = tile.size
    p = max(0.0, min(1.0, p))
    if direction == "left":
        cw = int(w * p)
        return tile.crop((0, 0, cw, h)), 0, 0
    if direction == "right":
        cw = int(w * p)
        return tile.crop((w - cw, 0, w, h)), w - cw, 0
    if direction == "up":
        ch = int(h * p)
        return tile.crop((0, 0, w, ch)), 0, 0
    if direction == "down":
        ch = int(h * p)
        return tile.crop((0, h - ch, w, h)), 0, h - ch
    return tile, 0, 0


def composite(
    canvas: Image.Image,
    tile: Image.Image,
    x: int,
    y: int,
    state: dict | None = None,
    opacity: float = 1.0,
) -> tuple[int, int, int, int]:
    """Tempel tile ke canvas dengan transform. Return box yang benar-benar digambar."""
    state = state or {}
    w, h = tile.size
    alpha = state.get("alpha", 1.0) * opacity
    if alpha <= 0.004 or w <= 0 or h <= 0:
        return (x, y, 0, 0)

    scale = state.get("scale", 1.0)
    if abs(scale - 1.0) > 1e-4:
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        tile = tile.resize((nw, nh), RESAMPLE)

    rot = state.get("rotate", 0.0)
    if abs(rot) > 1e-4:
        tile = tile.rotate(rot, resample=Image.Resampling.BICUBIC, expand=True)

    if alpha < 0.999:
        tile = tile.copy()
        a = tile.getchannel("A").point(lambda v: int(v * alpha))
        tile.putalpha(a)

    tw, th = tile.size
    px = x + (w - tw) // 2 + int(state.get("dx", 0.0))
    py = y + (h - th) // 2 + int(state.get("dy", 0.0))

    reveal = state.get("reveal")
    if reveal:
        direction, p = reveal
        tile, sx, sy = _apply_reveal(tile, direction, p)
        px += sx
        py += sy
        tw, th = tile.size
        if tw <= 0 or th <= 0:
            return (px, py, 0, 0)

    canvas.paste(tile, (int(px), int(py)), tile)
    return (int(px), int(py), tw, th)


def camera_crop(
    img: Image.Image,
    zoom: float = 1.0,
    pan: tuple[float, float] = (0.0, 0.0),
    anchor: tuple[float, float] = (0.5, 0.5),
) -> Image.Image:
    """Zoom + geser kamera seluruh frame, lalu kembalikan ukuran asli."""
    if abs(zoom - 1.0) < 1e-4 and abs(pan[0]) < 0.5 and abs(pan[1]) < 0.5:
        return img
    w, h = img.size
    zoom = max(1.0, zoom)
    cw, ch = int(w / zoom), int(h / zoom)
    left = (w - cw) * anchor[0] + pan[0]
    top = (h - ch) * anchor[1] + pan[1]
    left = max(0, min(w - cw, left))
    top = max(0, min(h - ch, top))
    return img.crop((int(left), int(top), int(left) + cw, int(top) + ch)).resize((w, h), RESAMPLE)
