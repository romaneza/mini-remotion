from PIL import Image, ImageDraw, ImageFont, ImageOps

from .motion import anim_state
from .transform import composite


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except IOError:
            continue
    return ImageFont.load_default()


def _scratch_draw() -> ImageDraw.ImageDraw:
    return ImageDraw.Draw(Image.new("L", (1, 1)))


class Component:
    """Dasar semua elemen. Gambar ke tile RGBA, lalu transform + tempel ke canvas."""

    anim = "none"
    delay_sec = 0.0
    distance = 60.0
    anim_duration = 0.5
    opacity = 1.0
    z = 0
    offset = (0, 0)
    last_box: tuple[int, int, int, int] | None = None

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        raise NotImplementedError

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        raise NotImplementedError

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        tile = self.draw_tile(local_frame, fps)
        if tile is None:
            return
        state = anim_state(
            self.anim, local_frame, fps,
            self.delay_sec, self.distance, self.anim_duration,
        )
        ox, oy = self.offset
        self.last_box = composite(canvas, tile, x + ox, y + oy, state, self.opacity)

    def walk(self):
        yield self
        for child in getattr(self, "children", []):
            yield from child.walk()


def _apply_anim_kwargs(obj, kwargs: dict):
    for key in ("anim", "delay_sec", "distance", "anim_duration", "opacity", "z", "offset"):
        if key in kwargs:
            setattr(obj, key, kwargs.pop(key))
    if kwargs:
        raise TypeError(f"Parameter tidak dikenal: {', '.join(kwargs)}")


class Text(Component):
    def __init__(
        self,
        text: str,
        size: int = 56,
        color: tuple[int, int, int] = (245, 245, 247),
        max_width: int = 900,
        max_height: int | None = None,
        line_spacing: int = 14,
        bold: bool = True,
        align: str = "center",
        delay_sec: float = 0.0,
        anim: str = "slide_up",
        min_size: int = 24,
        **kwargs,
    ):
        self.text = text
        self.size = size
        self.bold = bold
        self.color = color
        self.max_width = max_width
        self.max_height = max_height
        self.line_spacing = line_spacing
        self.align = align
        self.min_size = min_size
        self.delay_sec = delay_sec
        self.anim = anim
        _apply_anim_kwargs(self, kwargs)
        self.font = load_font(size, bold=bold)
        self._lines: list[str] = []
        self._tile: Image.Image | None = None

    def _wrap(self, draw: ImageDraw.ImageDraw, font, max_width: int) -> list[str]:
        words = self.text.split(" ")
        lines, current = [], []
        for word in words:
            test = " ".join(current + [word])
            bbox = draw.textbbox((0, 0), test, font=font)
            if (bbox[2] - bbox[0]) <= max_width or not current:
                current.append(word)
            else:
                lines.append(" ".join(current))
                current = [word]
        if current:
            lines.append(" ".join(current))
        return lines

    def _fit(self):
        """Auto-shrink: perkecil font sampai muat max_width & max_height."""
        draw = _scratch_draw()
        size = self.size
        while True:
            font = load_font(size, bold=self.bold)
            lines = self._wrap(draw, font, self.max_width)
            bboxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
            heights = [b[3] - b[1] for b in bboxes]
            total_h = sum(heights) + self.line_spacing * max(0, len(lines) - 1)
            fits_w = max((b[2] - b[0] for b in bboxes), default=0) <= self.max_width
            fits_h = self.max_height is None or total_h <= self.max_height
            if (fits_w and fits_h) or size <= self.min_size:
                return font, lines, bboxes, total_h
            size = max(self.min_size, size - 2)

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        if getattr(self, "_cached_size", None):
            return self._cached_size
        _, lines, _, total_h = self._fit()
        self._lines = lines
        self._cached_size = (self.max_width, total_h)
        return self._cached_size

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        if self._tile is not None:
            return self._tile
        font, lines, bboxes, total_h = self._fit()
        self._lines = lines
        tile = Image.new("RGBA", (self.max_width, max(1, total_h)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        curr_y = 0
        for line, bbox in zip(lines, bboxes):
            line_w = bbox[2] - bbox[0]
            if self.align == "center":
                draw_x = (self.max_width - line_w) // 2
            elif self.align == "right":
                draw_x = self.max_width - line_w
            else:
                draw_x = 0
            draw.text((draw_x - bbox[0], curr_y - bbox[1]), line,
                      font=font, fill=(*self.color, 255))
            curr_y += (bbox[3] - bbox[1]) + self.line_spacing
        self._tile = tile
        return tile


class Badge(Component):
    def __init__(
        self,
        label: str,
        bg_color: tuple[int, int, int] = (255, 107, 0),
        text_color: tuple[int, int, int] = (255, 255, 255),
        size: int = 32,
        padding: tuple[int, int] = (28, 12),
        delay_sec: float = 0.0,
        anim: str = "slide_up",
        distance: float = 25.0,
        **kwargs,
    ):
        self.label = label
        self.bg_color = bg_color
        self.text_color = text_color
        self.font = load_font(size, bold=True)
        self.pad_x, self.pad_y = padding
        self.delay_sec = delay_sec
        self.anim = anim
        self.distance = distance
        _apply_anim_kwargs(self, kwargs)
        self._tile: Image.Image | None = None

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        bbox = draw.textbbox((0, 0), self.label, font=self.font)
        return (bbox[2] - bbox[0]) + self.pad_x * 2, (bbox[3] - bbox[1]) + self.pad_y * 2

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        if self._tile is not None:
            return self._tile
        draw_h = _scratch_draw()
        bbox = draw_h.textbbox((0, 0), self.label, font=self.font)
        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        w, h = text_w + self.pad_x * 2, text_h + self.pad_y * 2
        tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=(*self.bg_color, 255))
        draw.text(
            (self.pad_x - bbox[0], (h - text_h) // 2 - bbox[1]),
            self.label,
            font=self.font,
            fill=(*self.text_color, 255),
        )
        self._tile = tile
        return tile


class ImageBox(Component):
    def __init__(
        self,
        image_path: str,
        width: int = 860,
        height: int = 540,
        radius: int = 28,
        border_color: tuple[int, int, int] | None = (55, 55, 65),
        border_width: int = 3,
        delay_sec: float = 0.0,
        anim: str = "scale_in",
        **kwargs,
    ):
        self.width = width
        self.height = height
        self.radius = radius
        self.border_color = border_color
        self.border_width = border_width
        self.delay_sec = delay_sec
        self.anim = anim
        _apply_anim_kwargs(self, kwargs)

        raw_img = Image.open(image_path).convert("RGBA")
        fitted = ImageOps.fit(raw_img, (width, height), method=Image.Resampling.LANCZOS)

        mask = Image.new("L", (width * 2, height * 2), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle([0, 0, width * 2, height * 2], radius=radius * 2, fill=255)
        mask = mask.resize((width, height), Image.Resampling.LANCZOS)

        fitted.putalpha(mask)
        self._prepared_img = fitted

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        return self.width, self.height

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        img = self._prepared_img.copy()
        if self.border_color and self.border_width > 0:
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle(
                [0, 0, self.width - 1, self.height - 1],
                radius=self.radius,
                outline=(*self.border_color, 255),
                width=self.border_width,
            )
        return img


class CaptionHighlight(Component):
    def __init__(
        self,
        words: list[dict],
        size: int = 58,
        max_width: int = 900,
        word_spacing: int = 16,
        line_spacing: int = 20,
        base_color: tuple[int, int, int] = (230, 230, 235),
        active_text_color: tuple[int, int, int] = (255, 255, 255),
        highlight_bg: tuple[int, int, int] = (255, 107, 0),
        pill_pad: tuple[int, int] = (14, 6),
        pill_radius: int = 14,
        align: str = "center",
        **kwargs,
    ):
        self.words = words
        self.font = load_font(size, bold=True)
        self.max_width = max_width
        self.word_spacing = word_spacing
        self.line_spacing = line_spacing
        self.base_color = base_color
        self.active_text_color = active_text_color
        self.highlight_bg = highlight_bg
        self.pill_pad_x, self.pill_pad_y = pill_pad
        self.pill_radius = pill_radius
        self.align = align
        self._wrapped_lines: list[list[dict]] = []
        _apply_anim_kwargs(self, kwargs)

    def _layout_words(self, draw: ImageDraw.ImageDraw) -> list[list[dict]]:
        lines: list[list[dict]] = []
        current_line: list[dict] = []
        current_w = 0

        for item in self.words:
            bbox = draw.textbbox((0, 0), item["word"], font=self.font)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            word_info = {**item, "w": w, "h": h, "ox": bbox[0], "oy": bbox[1]}

            added_w = w if not current_line else (self.word_spacing + w)
            if current_w + added_w <= self.max_width or not current_line:
                current_line.append(word_info)
                current_w += added_w
            else:
                lines.append(current_line)
                current_line = [word_info]
                current_w = w

        if current_line:
            lines.append(current_line)
        return lines

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        if not self._wrapped_lines:
            self._wrapped_lines = self._layout_words(draw)
        total_h = 0
        for i, line in enumerate(self._wrapped_lines):
            line_h = max((w["h"] for w in line), default=0)
            total_h += line_h + (self.line_spacing if i < len(self._wrapped_lines) - 1 else 0)
        return self.max_width, total_h

    def draw_tile(self, local_frame: int, fps: int) -> Image.Image:
        draw_h = _scratch_draw()
        if not self._wrapped_lines:
            self.measure(draw_h)

        current_sec = local_frame / fps
        total_h = sum(
            max((w["h"] for w in line), default=0)
            + (self.line_spacing if i < len(self._wrapped_lines) - 1 else 0)
            for i, line in enumerate(self._wrapped_lines)
        )
        tile = Image.new("RGBA", (self.max_width, max(1, total_h)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        curr_y = 0

        for line in self._wrapped_lines:
            line_w = sum(w["w"] for w in line) + self.word_spacing * max(0, len(line) - 1)
            line_h = max((w["h"] for w in line), default=0)

            if self.align == "center":
                curr_x = (self.max_width - line_w) // 2
            elif self.align == "right":
                curr_x = self.max_width - line_w
            else:
                curr_x = 0

            for w_info in line:
                is_active = w_info["start"] <= current_sec <= w_info["end"]

                if is_active:
                    draw.rounded_rectangle(
                        [
                            curr_x - self.pill_pad_x,
                            curr_y - self.pill_pad_y,
                            curr_x + w_info["w"] + self.pill_pad_x,
                            curr_y + line_h + self.pill_pad_y + 4,
                        ],
                        radius=self.pill_radius,
                        fill=(*self.highlight_bg, 255),
                    )
                    text_color = (*self.active_text_color, 255)
                else:
                    text_color = (*self.base_color, 255)

                draw.text((curr_x - w_info["ox"], curr_y - w_info["oy"]), w_info["word"],
                          font=self.font, fill=text_color)
                curr_x += w_info["w"] + self.word_spacing

            curr_y += line_h + self.line_spacing
        return tile


class VStack(Component):
    def __init__(self, children: list[Component], gap: int = 28, delay_sec: float = 0.0,
                 anim: str = "none", **kwargs):
        self.children = children
        self.gap = gap
        self.delay_sec = delay_sec
        self.anim = anim
        _apply_anim_kwargs(self, kwargs)

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        max_w, total_h = 0, 0
        for i, child in enumerate(self.children):
            w, h = child.measure(draw)
            max_w = max(max_w, w)
            total_h += h + (self.gap if i < len(self.children) - 1 else 0)
        return max_w, total_h

    def _draw_children(self, layer: Image.Image, local_frame: int, fps: int) -> int:
        draw = ImageDraw.Draw(layer)
        _, total_h = self.measure(draw)
        canvas_w, canvas_h = layer.size
        top = (canvas_h - total_h) // 2

        curr_y = top
        for child in self.children:
            child_w, child_h = child.measure(draw)
            box_w = child.max_width if isinstance(child, (Text, CaptionHighlight)) else child_w
            child_x = (canvas_w - box_w) // 2
            child.render(layer, child_x, curr_y, local_frame, fps)
            curr_y += child_h + self.gap
        return top

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        if self.anim in ("none", "cut"):
            top = self._draw_children(canvas, local_frame, fps)
            self.last_box = (0, top, canvas.size[0], canvas.size[1] - top * 2)
            return
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        top = self._draw_children(layer, local_frame, fps)
        state = anim_state(self.anim, local_frame, fps, self.delay_sec,
                           self.distance, self.anim_duration)
        composite(canvas, layer, 0, 0, state, self.opacity)
        self.last_box = (0, top, canvas.size[0], canvas.size[1] - top * 2)


class Stack(Component):
    """Semua anak digambar di titik yang sama, urut `z` (kecil dulu)."""

    def __init__(self, children: list[Component], gap: int = 0, delay_sec: float = 0.0,
                 anim: str = "none", **kwargs):
        self.children = children
        self.gap = gap
        self.delay_sec = delay_sec
        self.anim = anim
        _apply_anim_kwargs(self, kwargs)

    def _sorted(self) -> list[Component]:
        return sorted(self.children, key=lambda c: c.z)

    def measure(self, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
        max_w, max_h = 0, 0
        for child in self.children:
            w, h = child.measure(draw)
            max_w, max_h = max(max_w, w), max(max_h, h)
        return max_w, max_h

    def _draw_children(self, layer: Image.Image, local_frame: int, fps: int):
        draw = ImageDraw.Draw(layer)
        w, h = self.measure(draw)
        canvas_w, canvas_h = layer.size
        top = (canvas_h - h) // 2
        for child in self._sorted():
            cw, ch = child.measure(draw)
            box_w = child.max_width if isinstance(child, (Text, CaptionHighlight)) else cw
            child.render(layer, (canvas_w - box_w) // 2, top + (h - ch) // 2, local_frame, fps)
        return top

    def render(self, canvas: Image.Image, x: int, y: int, local_frame: int, fps: int):
        if self.anim in ("none", "cut"):
            self._draw_children(canvas, local_frame, fps)
            return
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        self._draw_children(layer, local_frame, fps)
        state = anim_state(self.anim, local_frame, fps, self.delay_sec,
                           self.distance, self.anim_duration)
        composite(canvas, layer, 0, 0, state, self.opacity)
