"""Poster: pilih satu frame terbaik sebagai thumbnail.

Kriteria (dari praktik poster film):
  - berada di tengah scene (bukan transisi, bukan fade-out)
  - teks sudah tampil penuh
  - jumlah teks terlihat paling banyak (= paling informatif)
  - menghindari frame yang isinya hampir sama dengan poster lain (variasi)
"""
from .readcheck import _is_full, _text_content
from .motion import anim_state


def _score_frame(comp, frame: int) -> tuple[float, int, int]:
    """Skor kelayakan frame: (skor, jumlah teks penuh, jumlah karakter)."""
    fps = comp.fps
    score = 0.0
    n_full = 0
    chars = 0
    for seq in comp.sequences:
        if not seq.is_active(frame, fps):
            continue
        local = seq.local_frame(frame, fps)
        dur_f = max(1, int(seq.duration_sec * fps))
        # buang 12% awal/akhir (animasi masuk, fade-out)
        if local < dur_f * 0.12 or local > dur_f * 0.88:
            score -= 2.0
        # makin ke tengah makin baik
        center = dur_f / 2
        score += 1.0 - abs(local - center) / max(center, 1)
        for c in seq.root.walk():
            text = _text_content(c)
            if not text.strip():
                continue
            state = anim_state(c.anim, local, fps, c.delay_sec,
                               getattr(c, "distance", 60.0),
                               getattr(c, "anim_duration", 0.5))
            if _is_full(c, state):
                n_full += 1
                chars += len(text.replace(" ", ""))
    return score, n_full, chars


def best_frame(comp, *, every: float = 0.25, min_chars: int = 0) -> int:
    """Indeks frame terbaik untuk poster."""
    total = max(1, int(comp.total_duration * comp.fps))
    step = max(1, int(every * comp.fps))
    best = (float("-inf"), 0, 0)
    best_f = 0
    for f in range(0, total, step):
        sc = _score_frame(comp, f)
        if sc[2] < min_chars:
            continue
        # utamakan teks penuh, lalu karakter, lalu skor posisi
        rank = (sc[1], sc[2], sc[0])
        if rank > (best[1], best[2], best[0]):
            best, best_f = sc, f
    return best_f


def save_poster(comp, path: str, *, at_sec: float | None = None,
                every: float = 0.25, max_side: int | None = None) -> str:
    """Simpan frame poster ke path (PNG/JPG sesuai ekstensi)."""
    from PIL import Image

    frame = int(at_sec * comp.fps) if at_sec is not None else best_frame(comp, every=every)
    img = comp.render_image(frame)
    if max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    img.save(path)
    return path
