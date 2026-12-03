"""Logo reveal 5 detik "frame pertama" — 1080x1920 @30fps.

Tema: kamera/foto — garis emas nembak dari tengah -> rana (shutter) maroon
kebuka -> huruf naik per-huruf -> play icon "stamp" -> wipe "pertama" ->
shimmer lewat logo -> fade out.
"""
import math
import random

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
BLACK = (18, 9, 11)
FONT_PATH = "/Users/klerengvideo/Library/Fonts/PlusJakartaSans-VariableFont_wght.ttf"

X0 = 239                 # x kiri lockup (dari SVG)
BASE_FRAME = 967         # baseline baris "frame"
BASE_PERTAMA = 1087      # baseline baris "pertama"
TRACK = -3               # letter-spacing
TRI = [(717, 856), (717, 973), (826, 914.5)]  # segitiga play (dari SVG)
TRI_CX, TRI_CY = 771.5, 914.5


def load_jakarta(size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(FONT_PATH, size)
    f.set_variation_by_axes([700])
    return f


class LogoReveal(Component):
    def __init__(self):
        self.font_frame = load_jakarta(160)
        self.font_pertama = load_jakarta(150)

        # layout per-huruf "frame"
        self.frame_letters = []
        x = 0.0
        for ch in "frame":
            w = self.font_frame.getlength(ch)
            self.frame_letters.append((ch, x, w))
            x += w + TRACK
        self.frame_w = x - TRACK
        self.pertama_w = self.font_pertama.getlength("pertama") + TRACK * 6

        # partikel emas melayang
        rng = random.Random(7)
        self.particles = [
            dict(x=rng.uniform(60, 1020), y=rng.uniform(200, 1800),
                 sp=rng.uniform(18, 46), r=rng.uniform(2, 5),
                 ph=rng.uniform(0, 6.28), fq=rng.uniform(1.5, 3.5),
                 base=rng.uniform(50, 140))
            for _ in range(26)
        ]

        # vignette statis (precompute sekali)
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2)
        dmax = math.sqrt((W / 2) ** 2 + (H / 2) ** 2)
        vig_a = ((d / dmax) ** 1.8 * 110).clip(0, 255).astype(np.uint8)
        self.vig_rgb = Image.fromarray(np.zeros((H, W, 3), np.uint8))
        self.vig_a = Image.fromarray(vig_a)

        # proyeksi diagonal buat shimmer (dipakai berulang tiap frame)
        self.proj = (xx + (H - yy) * 0.55).astype(np.float32)

    # ---------------------------------------------------------------- helpers
    def _draw_bg(self, d: ImageDraw.ImageDraw, t: float, local_frame: int):
        cy = H // 2
        if t >= 1.2:
            d.rectangle([0, 0, W, H], fill=(*MAROON, 255))
            return
        d.rectangle([0, 0, W, H], fill=(*BLACK, 255))

        if t < 0.35:  # garis emas nembak dari tengah
            p = ease_out_cubic(t / 0.35)
            hw = int(p * W / 2)
            d.rectangle([W // 2 - hw, cy - 3, W // 2 + hw, cy + 3], fill=(*GOLD, 255))
            return

        h = int(ease_in_out_cubic(clamp((t - 0.35) / 0.5)) * cy)
        if h <= 0:
            return
        d.rectangle([0, cy - h, W, cy + h], fill=(*MAROON, 255))  # rana kebuka
        ea = 255 if t <= 0.85 else int(interpolate(
            local_frame, (int(0.85 * FPS), int(1.15 * FPS)), (255, 0), easing=linear))
        if ea > 0:  # tepi rana nge-glow
            d.rectangle([0, cy - h - 3, W, cy - h + 3], fill=(*GOLD, ea))
            d.rectangle([0, cy + h - 3, W, cy + h + 3], fill=(*GOLD, ea))

    def _draw_brackets(self, d: ImageDraw.ImageDraw, t: float):
        """Bracket viewfinder kamera di sekeliling lockup."""
        if t < 0.95 or t > 2.85:
            return
        if t < 1.15:
            br = ease_out_cubic((t - 0.95) / 0.2)
        elif t <= 2.5:
            br = 1.0
        else:
            br = 1.0 - ease_in_out_cubic((t - 2.5) / 0.35)
        if br <= 0:
            return
        a = int(200 * br)
        inset = int((1 - br) * 16)
        bx0, by0, bx1, by1 = 150 - inset, 795 - inset, 930 + inset, 1165 + inset
        arm, wdt = 66, 6
        col = (*GOLD, a)
        for sx, sy in ((bx0, by0), (bx1, by0), (bx0, by1), (bx1, by1)):
            dx = arm if sx == bx0 else -arm
            dy = arm if sy == by0 else -arm
            d.line([sx, sy, sx + dx, sy], fill=col, width=wdt)
            d.line([sx, sy, sx, sy + dy], fill=col, width=wdt)

    def _draw_particles(self, canvas: Image.Image, t: float):
        if t < 0.75:
            return
        d = ImageDraw.Draw(canvas, "RGBA")
        fade = clamp((t - 0.75) / 0.4)
        for pt in self.particles:
            y = (pt["y"] - pt["sp"] * (t - 0.75)) % (H + 80) - 40
            tw = 0.6 + 0.4 * math.sin(pt["fq"] * 2 * math.pi * t + pt["ph"])
            a = int(pt["base"] * tw * fade)
            if a <= 0:
                continue
            r = pt["r"]
            d.ellipse([pt["x"] - r, y - r, pt["x"] + r, y + r], fill=(*GOLD, a))

    def _draw_lockup(self, local_frame: int, fps: int) -> Image.Image:
        L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(L, "RGBA")
        t = local_frame / fps

        # "frame" — per-huruf naik dengan spring (ada overshoot)
        for i, (ch, off, _w) in enumerate(self.frame_letters):
            p = spring(local_frame, fps=fps, delay_sec=0.62 + i * 0.07)
            if p <= 0:
                continue
            a = int(min(255, max(0, p * 255)))
            dy = int((1 - p) * 70)
            dl.text((X0 + off, BASE_FRAME + dy), ch,
                    font=self.font_frame, fill=(*GOLD, a), anchor="ls")

        # play icon "stamp" + flash ring
        tp = spring(local_frame, fps=fps, delay_sec=1.30, damping=10, stiffness=200)
        if tp > 0:
            s = 1.9 - 0.9 * tp
            pts = [(TRI_CX + (px - TRI_CX) * s, TRI_CY + (py - TRI_CY) * s)
                   for px, py in TRI]
            a = int(min(255, tp * 400))
            dl.line([*pts, pts[0]], fill=(*GOLD, a), width=30, joint="curve")
            dl.polygon(pts, fill=(*GOLD, a))
        if 1.30 <= t <= 1.62:
            rp = ease_out_cubic((t - 1.30) / 0.32)
            r = int(50 + 150 * rp)
            ra = int(220 * (1 - rp))
            dl.ellipse([TRI_CX - r, TRI_CY - r, TRI_CX + r, TRI_CY + r],
                       outline=(*GOLD, ra), width=max(1, int(6 - 4 * rp)))

        # "pertama" — wipe kiri ke kanan
        wp = interpolate(local_frame, (int(1.6 * fps), int(2.25 * fps)), (0, 1))
        if wp > 0:
            txt = Image.new("RGBA", (int(self.pertama_w) + 10, 240), (0, 0, 0, 0))
            ImageDraw.Draw(txt).text(
                (0, 200), "pertama", font=self.font_pertama,
                fill=(*GOLD, 255), anchor="ls")
            cw = max(1, int((self.pertama_w + 10) * wp))
            piece = txt.crop((0, 0, cw, 240))
            L.paste(piece, (X0, BASE_PERTAMA - 200), piece)

        # shimmer lewat (hanya kena pixel logo)
        if 2.35 <= t <= 3.15:
            sp = (t - 2.35) / 0.8
            xs = -200 + sp * 2536
            band = np.exp(-((self.proj - xs) ** 2) / (2 * 190.0 ** 2)) * 170
            la = np.asarray(L.split()[3], dtype=np.float32)
            ma = np.clip(band * la / 255.0, 0, 255).astype(np.uint8)
            if ma.max() > 0:
                L.paste(Image.new("RGB", (W, H), (255, 251, 240)),
                        (0, 0), Image.fromarray(ma))
        return L

    def render(self, canvas, x, y, local_frame: int, fps: int):
        t = local_frame / fps
        d = ImageDraw.Draw(canvas, "RGBA")

        self._draw_bg(d, t, local_frame)
        canvas.paste(self.vig_rgb, (0, 0), self.vig_a)
        self._draw_particles(canvas, t)
        self._draw_brackets(d, t)

        L = self._draw_lockup(local_frame, fps)

        # zoom pelan di ending
        s = 1.0 + 0.035 * clamp((t - 2.5) / 2.5)
        if s > 1.001:
            nw, nh = int(W * s), int(H * s)
            L = L.resize((nw, nh), Image.Resampling.LANCZOS)
            L = L.crop(((nw - W) // 2, (nh - H) // 2,
                        (nw - W) // 2 + W, (nh - H) // 2 + H))
        canvas.paste(L, (0, 0), L)

        # fade out hitam
        fa = int(interpolate(local_frame, (int(4.6 * fps), int(4.95 * fps)),
                             (0, 255), easing=linear))
        if fa > 0:
            d.rectangle([0, 0, W, H], fill=(0, 0, 0, fa))


comp = Composition(width=W, height=H, fps=FPS, bg_color=BLACK)
comp.add_sequence(Sequence(
    start_sec=0.0,
    duration_sec=5.0,
    root=LogoReveal(),
    fade_out_sec=0.0,
))
