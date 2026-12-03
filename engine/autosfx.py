"""SFX otomatis dari timeline: cue diturunkan dari struktur scene.

Kenapa: cue yang ditulis tangan (`whoosh@0.5`) menjadi salah begitu durasi
scene berubah — persis kejadian pada proyek nyata (cue 10.4 s padahal scene
kini 8.45 s). Dengan `--sfx auto`, cue dihitung ulang dari timeline setiap
kali render, jadi selalu pas.
"""
from .audiosynth import SFX_LIB

# transisi -> suara masuk
TRANSITION_SFX = {
    "crossfade": "whoosh",
    "slide_left": "whoosh",
    "slide_right": "whoosh",
    "slide_up": "whoosh",
    "slide_down": "whoosh",
    "wipe_left": "whoosh",
    "wipe_right": "whoosh",
    "wipe_up": "whoosh",
    "wipe_down": "whoosh",
    "iris": "iris",
    "door": "whoosh",
    "blur": "whoosh",
    "cut": None,
}


def auto_cues(comp, *, enter: bool = True, badge: bool = False,
              outro: bool = False) -> list[tuple[str, float]]:
    """Turunkan daftar cue (nama, detik global) dari struktur komposisi.

    enter : suara transisi di awal tiap scene (kecuali cut)
    badge : "click" saat Badge pertama muncul di scene (delay_sec-nya)
    outro : "riser" 1 detik sebelum scene terakhir berakhir
    """
    out: list[tuple[str, float]] = []
    seqs = list(comp.sequences)
    for i, seq in enumerate(seqs):
        start = float(seq.start_sec)
        dur = float(seq.duration_sec)
        end = start + dur

        if enter:
            name = TRANSITION_SFX.get(str(seq.transition), "whoosh")
            if name and name in SFX_LIB and (seq.transition_sec or 0) > 0:
                out.append((name, round(start + 0.02, 3)))

        if badge:
            delay = _first_badge_delay(seq.root)
            if delay is not None and delay < dur:
                out.append(("click", round(start + delay + 0.02, 3)))

        if outro and i == len(seqs) - 1 and dur > 1.6:
            out.append(("riser", round(max(start + 0.1, end - 1.0), 3)))

    # buang duplikat & urutkan
    seen = set()
    clean = []
    for name, t in sorted(out, key=lambda x: x[1]):
        key = (name, round(t, 2))
        if key in seen:
            continue
        seen.add(key)
        clean.append((name, t))
    return clean


def _first_badge_delay(root):
    """delay_sec Badge pertama yang ditemukan (rekursif), atau None."""
    for c in root.walk():
        if type(c).__name__ == "Badge":
            return float(getattr(c, "delay_sec", 0.0) or 0.0)
    return None


def to_spec(cues) -> str:
    """[('whoosh', 1.2)] -> 'whoosh@1.200,...' untuk --sfx."""
    return ",".join(f"{n}@{float(t):.3f}" for n, t in cues)
