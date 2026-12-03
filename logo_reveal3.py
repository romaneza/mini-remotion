"""Logo reveal 7 detik — 3 scene, hanya elemen logo (tanpa elemen tambahan).

Scene 1: play icon jatuh dari atas luar frame, bounce natural, mendarat di posisinya
Scene 2: "frame" slide up ease-in, disusul "pertama"
Scene 3: logo scale up perlahan
Latar maroon #7e1620 dari frame pertama (bukan hitam).
"""
import math

from PIL import Image, ImageDraw, ImageFont

from engine.core import Composition
from engine.sequence import Sequence
from engine.layout import Component
from engine.motion import clamp, ease_in_out_cubic

W, H, FPS = 1080, 1920, 30
MAROON = (126, 22, 32)   # #7e1620
GOLD = (247, 181, 56)    # #f7b538
FONT_PATH = "/Users/klerengvideo/Library/Fonts/PlusJakartaSans-VariableFont_wght.ttf"

X0 = 239                 # x kiri lockup (SVG)
BASE_FRAME = 967         # baseline "frame" (SVG)
BASE_PERTAMA = 1087      # baseline "pertama" (SVG)
TRACK = -3
SIZE_FRAME = 160
SIZE_PERTAMA = 150

# segitiga play: vertex tajam hasil rekonstruksi path SVG (tepi kiri vertikal + apex)
TRI = [(716.559, 844.3), (829.8, 909.6), (716.559, 974.9)]
TRI_CORNER_R = 11.0
TRI_TOP = min(p[1] for p in TRI)
TRI_H = max(p[1] for p in TRI) - TRI_TOP


def rounded_polygon(pts, r, steps=10):
    """Polygon dengan sudut membulat (quadratic bezier), selalu konveks."""
    out = []
    n = len(pts)
    for i in range(n):
        p, prev, nxt = pts[i], pts[i - 1], pts[(i + 1) % n]
        d1 = (prev[0] - p[0], prev[1] - p[1])
        l1 = math.hypot(*d1)
        d2 = (nxt[0] - p[0], nxt[1] - p[1])
        l2 = math.hypot(*d2)
        a = (p[0] + d1[0] / l1 * r, p[1] + d1[1] / l1 * r)
        b = (p[0] + d2[0] / l2 * r, p[1] + d2[1] / l2 * r)
        for s in range(steps + 1):
            t = s / steps
            out.append((
                (1 - t) ** 2 * a[0] + 2 * (1 - t) * t * p[0] + t ** 2 * b[0],
                (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * p[1] + t ** 2 * b[1],
            ))
    return out

TF = 0.55          # detik: icon menyentuh posisi
START_GAP = -1046  # px di atas posisi akhir (mulai di luar frame atas)
BOUNCE_A = 160.0   # amplitudo bounce pertama
BOUNCE_PERIOD = 0.55
BOUNCE_DECAY = 2.2

FRAME_START = 1.55
PERTAMA_START = 2.30
SLIDE_DUR = 0.55
ZOOM_START = 2.90
ZOOM_END = 7.0
ZOOM_MAX = 1.10


def load_jakarta(size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(FONT_PATH, size)
    f.set_variation_by_axes([700])
    return f


def ease_in_cubic(t: float) -> float:
    t = clamp(t)
    return t * t * t


def tri_dy(t: float) -> float:
    """Offset vertikal icon dari posisi akhir (0 = sudah mendarat)."""
    if t < TF:
        p = (t / TF) ** 2            # akselerasi gravitasi
        return START_GAP * (1.0 - p)
    bt = t - TF
    return -BOUNCE_A * abs(math.sin(math.pi * bt / BOUNCE_PERIOD)) * math.exp(-BOUNCE_DECAY * bt)


class LogoReveal7(Component):
    def __init__(self):
        self.font_frame = load_jakarta(SIZE_FRAME)
        self.font_pertama = load_jakarta(SIZE_PERTAMA)

        def layout(font, word):
            items, x = [], 0.0
            for ch in word:
                w = font.getlength(ch)
                items.append((ch, x))
                x += w + TRACK
            return items

        self.frame_letters = layout(self.font_frame, "frame")
        self.pertama_letters = layout(self.font_pertama, "pertama")

        # icon play: gambar supersampled lalu downscale (anti-alias, tanpa artefak cap garis)
        pad, ss = 4, 4
        xs = [p[0] for p in TRI]
        ys = [p[1] for p in TRI]
        x_min, y_min = min(xs) - pad, min(ys) - pad
        w = int(max(xs) - min(xs)) + 2 * pad
        h = int(max(ys) - min(ys)) + 2 * pad
        big = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        ImageDraw.Draw(big).polygon(
            [((px - x_min) * ss, (py - y_min) * ss) for px, py in rounded_polygon(TRI, TRI_CORNER_R)],
            fill=(*GOLD, 255))
        self.icon = big.resize((w, h), Image.Resampling.LANCZOS)
        self.icon_x, self.icon_y = int(x_min), int(y_min)

    def _draw_word(self, d, letters, font, baseline, prog):
        if prog <= 0:
            return
        a = int(min(255, max(0, prog * 2.2 * 255)))
        dy = int((1.0 - prog) * 90)      # slide up dari bawah
        for ch, off in letters:
            d.text((X0 + off, baseline + dy), ch, font=font,
                   fill=(*GOLD, a), anchor="ls")

    def render(self, canvas, x, y, local_frame, fps):
        t = local_frame / fps
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer, "RGBA")

        # Scene 1: icon jatuh + bounce
        dy = tri_dy(t)
        layer.paste(self.icon, (self.icon_x, self.icon_y + int(dy)), self.icon)

        # Scene 2: "frame" lalu "pertama" slide up ease-in
        p_frame = ease_in_cubic((t - FRAME_START) / SLIDE_DUR)
        p_pertama = ease_in_cubic((t - PERTAMA_START) / SLIDE_DUR)
        self._draw_word(d, self.frame_letters, self.font_frame, BASE_FRAME, p_frame)
        self._draw_word(d, self.pertama_letters, self.font_pertama, BASE_PERTAMA, p_pertama)

        # Scene 3: zoom pelan
        s = 1.0 + (ZOOM_MAX - 1.0) * ease_in_out_cubic(
            (t - ZOOM_START) / (ZOOM_END - ZOOM_START))
        if s > 1.001:
            nw, nh = int(W * s), int(H * s)
            layer = layer.resize((nw, nh), Image.Resampling.LANCZOS)
            layer = layer.crop(((nw - W) // 2, (nh - H) // 2,
                                (nw - W) // 2 + W, (nh - H) // 2 + H))

        canvas.paste(layer, (0, 0), layer)


comp = Composition(width=W, height=H, fps=FPS, bg_color=MAROON)
comp.add_sequence(Sequence(
    start_sec=0.0,
    duration_sec=7.0,
    root=LogoReveal7(),
    fade_out_sec=0.0,
))
