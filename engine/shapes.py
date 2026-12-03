"""Shape: komponen gambar prosedural — diagram/bentuk digambar dengan Pillow.

Tidak butuh file aset. Satu komponen `Shape` menampung daftar `items`; tiap item
adalah bentuk sederhana, digambar berurutan (yang terakhir di atas).

Contoh:
    Shape(items=[
        {"kind": "rect", "xy": [80, 120, 800, 300], "fill": [30, 34, 44],
         "radius": 28, "stroke": [255, 115, 36], "stroke_width": 6},
        {"kind": "text", "at": [120, 170], "text": "Lapisan peka cahaya",
         "size": 42, "color": [248, 250, 252], "anchor": "left"},
        {"kind": "arrow", "from": [400, 460], "to": [400, 620], "color": [255, 184, 77]},
    ], width=880, height=900)

Koordinat item relatif terhadap area Shape (0,0 = pojok kiri atas), jadi
komponennya bisa digeser/dianimasikan seperti komponen lain.
"""
from PIL import Image, ImageDraw

from .layout import Component, _apply_anim_kwargs, load_font


def _color(value, default=None):
    if value is None:
        return None
    if len(value) == 4:
        return (int(value[0]), int(value[1]), int(value[2]), int(value[3]))
    return (int(value[0]), int(value[1]), int(value[2]), 255)


class Shape(Component):
    """Gambar bentuk/diagram prosedural (rect, ellipse, line, arrow, polygon, text)."""

    KINDS = ("rect", "ellipse", "line", "arrow", "polygon", "text")

    def __init__(
        self,
        items: list[dict],
        width: int = 880,
        height: int = 760,
        background: tuple | None = None,
        radius: int = 0,
        delay_sec: float = 0.0,
        anim: str = "scale_in",
        **kwargs,
    ):
        self.items = list(items or [])
        self.width = int(width)
        self.height = int(height)
        self.background = background
        self.radius = int(radius)
        self.delay_sec = delay_sec
        self.anim = anim
        _apply_anim_kwargs(self, kwargs)
        self._tile: Image.Image | None = None

    # -- geometri -----------------------------------------------------------
    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        return self.width, self.height

    @staticmethod
    def _arrow_head(draw, start, end, color, width, size=26):
        import math
        x0, y0 = start
        x1, y1 = end
        ang = math.atan2(y1 - y0, x1 - x0)
        for delta in (math.radians(150), math.radians(-150)):
            hx = x1 + size * math.cos(ang + delta)
            hy = y1 + size * math.sin(ang + delta)
            draw.line([(x1, y1), (hx, hy)], fill=color, width=width, joint="curve")

    def _draw_items(self, draw: ImageDraw.ImageDraw):
        for item in self.items:
            kind = str(item.get("kind") or "rect").lower()
            fill = _color(item.get("fill"))
            stroke = _color(item.get("stroke"))
            sw = int(item.get("stroke_width") or 0)
            if kind == "rect":
                xy = [float(v) for v in (item.get("xy") or [0, 0, 10, 10])]
                r = int(item.get("radius") or 0)
                if r > 0:
                    draw.rounded_rectangle(xy, radius=r, fill=fill,
                                           outline=stroke, width=sw or 1)
                else:
                    draw.rectangle(xy, fill=fill, outline=stroke, width=sw or 1)
            elif kind == "ellipse":
                draw.ellipse([float(v) for v in (item.get("xy") or [0, 0, 10, 10])],
                             fill=fill, outline=stroke, width=sw or 1)
            elif kind in ("line", "arrow"):
                p0 = [float(v) for v in (item.get("from") or [0, 0])]
                p1 = [float(v) for v in (item.get("to") or [0, 0])]
                color = stroke or fill or (255, 255, 255, 255)
                w = int(item.get("width") or sw or 4)
                draw.line([tuple(p0), tuple(p1)], fill=color, width=w, joint="curve")
                if kind == "arrow":
                    self._arrow_head(draw, p0, p1, color, w,
                                     size=int(item.get("head") or 26))
            elif kind == "polygon":
                pts = [(float(p[0]), float(p[1])) for p in (item.get("points") or [])]
                if len(pts) >= 3:
                    draw.polygon(pts, fill=fill, outline=stroke)
            elif kind == "text":
                at = [float(v) for v in (item.get("at") or [0, 0])]
                size = int(item.get("size") or 40)
                font = load_font(size, bold=bool(item.get("bold", True)))
                draw.text(tuple(at), str(item.get("text") or ""), font=font,
                          fill=_color(item.get("color"), (255, 255, 255)),
                          anchor=str(item.get("anchor") or "la"),
                          spacing=int(item.get("line_spacing") or 8))

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        if self._tile is None:
            tile = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(tile)
            if self.background:
                bg = _color(self.background)
                if self.radius > 0:
                    draw.rounded_rectangle([0, 0, self.width - 1, self.height - 1],
                                           radius=self.radius, fill=bg)
                else:
                    draw.rectangle([0, 0, self.width - 1, self.height - 1], fill=bg)
            self._draw_items(draw)
            self._tile = tile
        return self._tile
