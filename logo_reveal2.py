"""Logo reveal 7 detik — 3 scene, tanpa VO, latar maroon langsung.

Scene 1 (0.0–2.0s): Play icon jatuh natural dari atas, bounce ke tempat
Scene 2 (1.8–4.5s): "frame" slide up ease in, baru "pertama" muncul di bawah
Scene 3 (4.0–7.0s): Logo scale up perlahan dari tengah
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from engine.core import Composition
from engine.sequence import Sequence
from engine.layout import Component
from engine.motion import (
    interpolate, spring, clamp, linear, ease_out_cubic, ease_in_out_cubic
)

W, H, FPS = 1080, 1920, 30
MAROON = (126, 22, 32)   # #7e1620
GOLD = (247, 181, 56)    # #f7b538
FONT_PATH = "/Users/klerengvideo/Library/Fonts/PlusJakartaSans-VariableFont_wght.ttf"

X0 = 239                 # x kiri lockup dari SVG
BASE_FRAME = 967         # baseline "frame"
BASE_PERTAMA = 1087      # baseline "pertama"
TRACK = -3

FONT_SIZE_FRAME = 160
FONT_SIZE_PERTAMA = 150


def ease_in_cubic(t: float) -> float:
    return t * t * t


def ease_out_cubic_t(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - pow(1.0 - t, 3)


# Triangle play vertices (dari SVG)
TRI = [(716.559, 855.56), (719.868, 846.368), (826.486, 911.443)]


class PlayFall(Component):
    """Play icon yang jatuh dari atas dan bounce ke posisi."""
    def __init__(self):
        f = ImageFont.truetype(FONT_PATH, 140)
        f.set_variation_by_axes([700])
        self.font = f
        xs = [p[0] for p in TRI]
        ys = [p[1] for p in TRI]
        self.tri_w = max(xs) - min(xs)
        self.tri_h = max(ys) - min(ys)

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        t = local_frame / fps
        # Phase 1: jatuh (0–0.8s), Phase 2: bounce & settle (0.8–1.4s)
        if t < 0.8:
            p = ease_out_cubic_t(t / 0.8)
            x_pos = W // 2 - self.tri_w // 2
            y_pos = int(p * 800 - 100)
        else:
            bt = t - 0.8
            b = 0.5 * math.sin(bt * 6 * math.pi) * math.exp(-bt * 3) + 0.5
            x_pos = W // 2 - self.tri_w // 2
            y_pos = int(80 * b)

        dl = ImageDraw.Draw(canvas, "RGBA")
        pts = [(p[0] + x_pos, p[1] + y_pos) for p in TRI]
        dl.polygon(pts, fill=(*GOLD, 255))


class SlideUpText(Component):
    """Text yang slide up dengan ease in cubic."""
    def __init__(self, text: str, font: ImageFont.FreeTypeFont, y_base: int, delay: float = 0.0):
        self.text = text
        self.font = font
        self.y_base = y_base
        self.delay = delay

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        t = local_frame / fps
        if t < self.delay:
            return
        p = ease_in_cubic(clamp((t - self.delay) / 0.5, 0, 1))
        offset = int((1 - p) * 80)
        a = int(min(255, max(0, p * 255)))
        dl = ImageDraw.Draw(canvas, "RGBA")
        dl.text((x, y + offset), self.text,
                font=self.font, fill=(*GOLD, a), anchor="ls")


class ScaleUp(Component):
    """Komponen utama yang scale up perlahan."""
    def __init__(self, delay: float = 0.0):
        self.delay = delay

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        t = local_frame / fps
        if t < self.delay:
            return
        p = ease_out_cubic_t(clamp((t - self.delay) / 3.0, 0, 1))
        s = 0.3 + 0.7 * p  # dari 30% menjadi 100%
        orig_w, orig_h = W, H
        new_w, new_h = int(orig_w * s), int(orig_h * s)
        img = canvas.copy()
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        dx = (W - new_w) // 2
        dy = (H - new_h) // 2
        canvas.paste(img, (dx, dy))


comp = Composition(width=W, height=H, fps=FPS, bg_color=MAROON)

# Scene 1: Play icon fall (0.0 – 2.0s)
comp.add_sequence(Sequence(
    start_sec=0.0,
    duration_sec=2.0,
    root=PlayFall(),
    fade_out_sec=0.0,
))

# Scene 2: "frame" slide up (mulai 1.8s, selesai 4.5s)
comp.add_sequence(Sequence(
    start_sec=1.8,
    duration_sec=2.7,
    root=SlideUpText("frame", __import__('PIL').ImageFont.truetype(FONT_PATH, FONT_SIZE_FRAME), BASE_FRAME, delay=0.0),
    fade_out_sec=0.0,
))

# "pertama" muncul setelah "frame" sebagian, delay 0.3s dari mulainya
comp.add_sequence(Sequence(
    start_sec=2.5,
    duration_sec=2.0,
    root=SlideUpText("pertama", __import__('PIL').ImageFont.truetype(FONT_PATH, FONT_SIZE_PERTAMA), BASE_PERTAMA, delay=0.3),
    fade_out_sec=0.0,
))

# Scene 3: Logo scale up (mulai 4.0s, selesai 7.0s)
comp.add_sequence(Sequence(
    start_sec=4.0,
    duration_sec=3.0,
    root=ScaleUp(delay=0.0),
    fade_out_sec=0.0,
))