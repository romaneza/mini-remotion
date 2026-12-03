import json
import math
import os
import subprocess

from PIL import Image

from .background import gradient, grain, vignette
from .motion import clamp
from .sequence import Sequence
from .transform import camera_crop
from .transition import blend


def get_audio_duration(audio_path: str) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        audio_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


class Composition:
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        fps: int = 30,
        bg_color: tuple[int, int, int] = (18, 18, 22),
        bg_gradient: tuple[tuple, tuple] | None = None,
        bg_grain: float = 0.0,
        bg_vignette: float = 0.0,
        bg_seed: int = 7,
        camera: dict | None = None,
    ):
        self.width = width
        self.height = height
        self.fps = fps
        self.bg_color = bg_color
        self.bg_gradient = bg_gradient
        self.bg_grain = bg_grain
        self.bg_vignette = bg_vignette
        self.bg_seed = bg_seed
        self.camera = camera
        self.sequences: list[Sequence] = []
        self._bg = self._build_bg()

    def _build_bg(self) -> Image.Image:
        if self.bg_gradient:
            img = gradient((self.width, self.height), *self.bg_gradient)
        else:
            img = Image.new("RGB", (self.width, self.height), self.bg_color)
        if self.bg_vignette:
            img = vignette(img, self.bg_vignette)
        if self.bg_grain:
            img = grain(img, self.bg_grain, self.bg_seed)
        return img

    def add_sequence(self, seq: Sequence):
        self.sequences.append(seq)

    @property
    def total_duration(self) -> float:
        if not self.sequences:
            return 1.0
        return max(s.start_sec + s.duration_sec for s in self.sequences)

    def _apply_camera(self, img: Image.Image, frame_idx: int) -> Image.Image:
        if not self.camera:
            return img
        dur = max(1e-6, self.total_duration)
        t = clamp(frame_idx / self.fps / dur)
        zoom = self.camera.get("zoom", (1.0, 1.0))
        z = zoom[0] + (zoom[1] - zoom[0]) * t
        pan = self.camera.get("pan", ((0.0, 0.0), (0.0, 0.0)))
        px = pan[0][0] + (pan[1][0] - pan[0][0]) * t
        py = pan[0][1] + (pan[1][1] - pan[0][1]) * t
        return camera_crop(img, z, (px, py), self.camera.get("anchor", (0.5, 0.5)))

    def render_image(self, frame_idx: int) -> Image.Image:
        canvas = self._bg.copy()
        size = (self.width, self.height)
        for seq in self.sequences:
            layer = seq.render_layer(frame_idx, self.fps, size)
            if layer is None:
                continue
            # Hitung dari frame start yang sama dengan yang dipakai is_active().
            # Kalau pakai frame_idx/fps - start_sec, frame pertama tiap scene bisa
            # local_sec negatif (start_sec bukan kelipatan 1/fps) -> transisi dilewati
            # dan scene baru nempel full 1 frame alias flash.
            local_sec = (frame_idx - int(seq.start_sec * self.fps)) / self.fps
            if (seq.transition and seq.transition != "cut"
                    and seq.transition_sec > 0
                    and 0.0 <= local_sec < seq.transition_sec):
                blend(canvas, layer, seq.transition, local_sec / seq.transition_sec)
            else:
                canvas.paste(layer, (0, 0), layer)
        return self._apply_camera(canvas, frame_idx)

    def render_frame(self, frame_idx: int) -> bytes:
        return self.render_image(frame_idx).tobytes()

    def all_cues(self) -> list[tuple[str, float]]:
        cues = []
        for seq in self.sequences:
            cues.extend(seq.all_cues())
        return cues

    def export(
        self,
        output_path: str = "output.mp4",
        audio_path: str | None = None,
        fit_to_audio: bool = True,
        tail_pad_sec: float = 0.25,
        chunk_sec: float = 0.0,
        resume: bool = True,
        crf: int = 18,
        preset: str = "medium",
    ):
        duration = self.total_duration
        if audio_path and fit_to_audio:
            duration = get_audio_duration(audio_path) + tail_pad_sec
        total_frames = int(duration * self.fps)
        if chunk_sec > 0 and total_frames > int(chunk_sec * self.fps):
            self._export_chunked(output_path, audio_path, duration, total_frames,
                                 chunk_sec, resume, crf, preset)
        else:
            self._encode(0, total_frames, output_path, audio_path, duration, crf, preset)
            print(f"Render selesai ({duration:.2f}s / {total_frames} frames) -> {output_path}")

    def _encode(self, start_f: int, end_f: int, out_path: str, audio_path: str | None,
                duration: float, crf: int, preset: str):
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", "rgb24",
            "-r", str(self.fps),
            "-i", "-",
        ]
        if audio_path and out_path.endswith((".mp4", ".mov")):
            cmd.extend(["-i", audio_path])
        cmd.extend(["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"])
        if audio_path:
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}"])
        cmd.append(out_path)

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for frame in range(start_f, end_f):
                proc.stdin.write(self.render_frame(frame))
        finally:
            proc.stdin.close()
            proc.wait()

    def _export_chunked(self, output_path, audio_path, duration, total_frames,
                        chunk_sec, resume, crf, preset):
        chunk_frames = max(1, int(chunk_sec * self.fps))
        stem, _ = os.path.splitext(output_path)
        parts = []
        count = math.ceil(total_frames / chunk_frames)
        for i in range(count):
            start_f = i * chunk_frames
            end_f = min(total_frames, start_f + chunk_frames)
            part = f"{stem}.part{i:02d}.mp4"
            parts.append(part)
            if resume and os.path.exists(part):
                print(f"[{i + 1}/{count}] skip (sudah ada) {part}")
                continue
            print(f"[{i + 1}/{count}] render frame {start_f}-{end_f} -> {part}")
            self._encode(start_f, end_f, part, None, end_f / self.fps, crf, preset)

        list_path = f"{stem}.parts.txt"
        with open(list_path, "w", encoding="utf-8") as f:
            for part in parts:
                f.write(f"file '{os.path.abspath(part)}'\n")

        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path]
        if audio_path:
            cmd.extend(["-i", audio_path, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-t", f"{duration:.3f}"])
        else:
            cmd.extend(["-c", "copy"])
        cmd.append(output_path)
        subprocess.run(cmd, check=True)

        for part in parts:
            try:
                os.unlink(part)
            except OSError:
                pass
        try:
            os.unlink(list_path)
        except OSError:
            pass
        print(f"Render selesai ({duration:.2f}s / {total_frames} frames, {count} potongan) -> {output_path}")
