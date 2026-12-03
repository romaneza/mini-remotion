"""Readcheck: cek keterbacaan teks — apakah penonton punya cukup waktu membaca.

Aturan (mengikuti praktik broadcast/DIRECTOR):
    waktu tampil penuh >= (jumlah karakter non-spasi / cps) + pad

Default 15 karakter/detik untuk Latin. Teks yang muncul dari animasi dihitung
mulai saat benar-benar tampil penuh (opasitas ~1 dan ukuran mendekati final).

Dipakai lewat CLI:
    python cli.py readcheck scene.py
    python cli.py readcheck --spec project.json --min 2.0
"""
from PIL import ImageDraw

from .layout import CaptionHighlight, Text, _scratch_draw
from .motion import clamp

# Ambang "teks sudah tampil penuh"
FULL_OPACITY = 0.92
FULL_SCALE = 0.96
FULL_REVEAL = 0.98


def _text_content(c) -> str:
    if isinstance(c, Text):
        return str(getattr(c, "text", "") or "")
    if isinstance(c, CaptionHighlight):
        # caption dibaca kata per kata: ambil teks terpanjang satu layar
        words = getattr(c, "words", None) or []
        return " ".join(str(w.get("word", "")) for w in words)
    return ""


def _read_seconds(text: str, latin_cps: float = 15.0, cjk_cps: float = 4.5,
                  pad: float = 1.5, minimum: float = 1.5) -> float:
    """Perkiraan waktu baca minimum untuk sepotong teks."""
    cjk = 0
    other = 0
    for ch in str(text):
        if ch.isspace():
            continue
        # CJK & sejenisnya dibaca jauh lebih lambat
        if "\u3000" <= ch <= "\u9fff" or "\uac00" <= ch <= "\ud7af" \
                or "\uff00" <= ch <= "\uffef":
            cjk += 1
        else:
            other += 1
    need = cjk / max(cjk_cps, 1e-6) + other / max(latin_cps, 1e-6) + pad
    return max(minimum, need)


def _is_full(c, state: dict) -> bool:
    """True kalau komponen sudah tampil penuh pada frame itu."""
    alpha = state.get("alpha", 1.0) * getattr(c, "opacity", 1.0)
    if alpha < FULL_OPACITY:
        return False
    scale = state.get("scale", 1.0)
    if abs(float(scale) - 1.0) > (1.0 - FULL_SCALE):
        return False
    # mask reveal: hanya sebagian wilayah yang tampak
    dx, dy = state.get("dx", 0), state.get("dy", 0)
    if abs(dx) > 2 or abs(dy) > 2:
        return False
    return True


def readcheck(comp, *, cps: float = 15.0, cjk_cps: float = 4.5,
              pad: float = 1.5, min_sec: float = 1.5, step: float = 0.05,
              verbose: bool = True) -> dict:
    """Periksa keterbacaan semua teks dalam komposisi.

    Return:
        {"items": [...], "failed": [...], "passed": [...], "ok": bool}
    """
    from .motion import anim_state

    draw = _scratch_draw()
    fps = comp.fps
    dur = float(comp.total_duration)
    # daftar teks unik per sequence (id stabil: id(seq), id(komponen), teks)
    entries: dict[tuple, dict] = {}

    n_steps = max(1, int(dur / max(step, 1e-3)))
    for i in range(n_steps + 1):
        t = min(dur, i * step)
        frame = int(t * fps)
        for si, seq in enumerate(comp.sequences):
            if not seq.is_active(frame, fps):
                continue
            local = seq.local_frame(frame, fps)
            seq_end = seq.start_sec + seq.duration_sec
            for c in seq.root.walk():
                text = _text_content(c)
                if not text.strip():
                    continue
                key = (si, id(c), text)
                state = anim_state(c.anim, local, fps, c.delay_sec,
                                   getattr(c, "distance", 60.0),
                                   getattr(c, "anim_duration", 0.5))
                full = _is_full(c, state)
                e = entries.get(key)
                if e is None:
                    e = entries[key] = {
                        "text": text, "scene": si + 1,
                        "kind": type(c).__name__,
                        "first_seen": round(t, 2), "full_from": None,
                        "full_to": None, "seen_any": True,
                        "scene_end": round(seq_end, 2),
                    }
                if full:
                    if e["full_from"] is None:
                        e["full_from"] = round(t, 2)
                    e["full_to"] = round(t + step, 2)

    items, failed, passed = [], [], []
    for e in entries.values():
        need = _read_seconds(e["text"], cps, cjk_cps, pad, min_sec)
        if e["full_from"] is None:
            have = 0.0
            status = "never_full"
        else:
            have = max(0.0, (e["full_to"] or e["full_from"]) - e["full_from"])
            status = "ok" if have + 1e-6 >= need else "too_short"
        item = {
            "scene": e["scene"], "kind": e["kind"],
            "text": (e["text"][:60] + "…") if len(e["text"]) > 60 else e["text"],
            "need_sec": round(need, 2), "have_sec": round(have, 2),
            "status": status,
            "chars": len(e["text"].replace(" ", "")),
        }
        items.append(item)
        if status == "ok":
            passed.append(item)
        else:
            failed.append(item)

    if verbose:
        for it in failed:
            why = ("tidak pernah tampil penuh" if it["status"] == "never_full"
                   else f"kurang {it['need_sec'] - it['have_sec']:.2f}s")
            print(f"  [baca] scene {it['scene']} {it['kind']}: "
                  f"butuh {it['need_sec']}s, ada {it['have_sec']}s — {why}")
            print(f"         \"{it['text']}\"")
        print(f"Readcheck: {len(passed)}/{len(items)} teks cukup waktu baca "
              f"(cps {cps}, pad {pad}s, min {min_sec}s)"
              + ("" if not failed else f" | {len(failed)} bermasalah"))

    return {"items": items, "failed": failed, "passed": passed,
            "ok": not failed, "cps": cps, "pad": pad, "min_sec": min_sec}
