from PIL import Image, ImageDraw

from .layout import Component
from .motion import interpolate, linear


class Sequence:
    """Satu adegan. Menggambar ke layer RGBA sendiri supaya bisa ditransisikan."""

    def __init__(
        self,
        start_sec: float,
        duration_sec: float,
        root: Component,
        fade_out_sec: float = 0.35,
        transition: str = "cut",
        transition_sec: float = 0.0,
        cues: list | dict | None = None,
        silence: list | tuple | None = None,
    ):
        self.start_sec = start_sec
        self.duration_sec = duration_sec
        self.root = root
        self.fade_out_sec = fade_out_sec
        self.transition = transition
        self.transition_sec = transition_sec
        self.cues = cues
        # jeda dramatis: [(t0, t1), ...] dalam detik LOKAL scene; musik & SFX
        # dihentikan di rentang itu (VO tetap). Contoh: [(3.2, 3.8)]
        self.silence = silence

    def is_active(self, global_frame: int, fps: int) -> bool:
        start_f = int(self.start_sec * fps)
        end_f = int((self.start_sec + self.duration_sec) * fps)
        return start_f <= global_frame < end_f

    def local_frame(self, global_frame: int, fps: int) -> int:
        return global_frame - int(self.start_sec * fps)

    def render_layer(self, global_frame: int, fps: int, size: tuple[int, int]) -> Image.Image | None:
        if not self.is_active(global_frame, fps):
            return None
        local_frame = self.local_frame(global_frame, fps)
        total_frames = int(self.duration_sec * fps)
        fade_frames = int(self.fade_out_sec * fps)
        fade_start = max(0, total_frames - fade_frames)

        opacity = 1.0
        if fade_frames > 0 and local_frame >= fade_start:
            opacity = interpolate(local_frame, (fade_start, total_frames - 1), (1.0, 0.0), easing=linear)
            if opacity <= 0.0:
                return None

        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        if getattr(self.root, "max_width", None):
            draw = ImageDraw.Draw(layer)
            box_w, box_h = self.root.measure(draw)
            x = (size[0] - box_w) // 2
            y = (size[1] - box_h) // 2
        else:
            x = y = 0
        self.root.render(layer, x, y, local_frame, fps)
        if opacity < 1.0:
            a = layer.getchannel("A").point(lambda p: int(p * opacity))
            layer.putalpha(a)
        return layer

    def render(self, canvas: Image.Image, global_frame: int, fps: int):
        layer = self.render_layer(global_frame, fps, canvas.size)
        if layer is not None:
            canvas.paste(layer, (0, 0), layer)

    def all_cues(self) -> list[tuple[str, float]]:
        """Cue SFX lokal -> waktu global."""
        if not self.cues:
            return []
        items = list(self.cues.items()) if isinstance(self.cues, dict) else list(self.cues)
        out = []
        for name, local_sec in items:
            if isinstance(local_sec, (list, tuple)):
                out.extend((name, self.start_sec + float(t)) for t in local_sec)
            else:
                out.append((name, self.start_sec + float(local_sec)))
        return out

    def all_silence(self) -> list[tuple[float, float]]:
        """Rentang hening lokal -> waktu global (dipakai mix untuk jeda dramatis)."""
        if not self.silence:
            return []
        out = []
        for span in self.silence:
            t0, t1 = float(span[0]), float(span[1])
            if t1 <= t0:
                continue
            out.append((self.start_sec + t0, self.start_sec + t1))
        return out
