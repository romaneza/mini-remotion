"""Rakit / uraikan Composition dari project dict.

project dict berbentuk:
    {
      "version": 1,
      "composition": {...},   # width/height/fps/bg_*/camera
      "audio": {...},         # voiceover/bgm/bgm_file/bgm_volume/sfx
      "render": {...},        # out/chunk_sec/crf/preset
      "sequences": [ {...}, ... ]
    }
"""
from engine import Composition, Sequence

from .adapt import enrich_captions
from .spec import component_from_dict, component_to_dict

CUE_EXAMPLE = "whoosh@0.1\nclick@3.2"


# --- gambar placeholder ---------------------------------------------------

_PLACEHOLDER_CACHE: dict[tuple[int, int, str], str] = {}


def placeholder_image(width: int, height: int, label: str = "") -> str:
    """Buat (sekali) PNG placeholder untuk ImageBox yang gambarnya belum ada.

    Ditulis ke folder temp; dipakai supaya proyek tetap bisa dibuka/dipratinjau
    walaupun gambar belum disiapkan. Jelas terlihat sebagai placeholder.
    """
    key = (int(width), int(height), str(label))
    if key in _PLACEHOLDER_CACHE:
        return _PLACEHOLDER_CACHE[key]

    from PIL import Image, ImageDraw, ImageFont

    w, h = max(16, int(width)), max(16, int(height))
    img = Image.new("RGB", (w, h), (26, 28, 36))
    d = ImageDraw.Draw(img)
    # bingkai putus-putus supaya kelihatan jelas ini bukan gambar asli
    step = 18
    for x in range(0, w, step * 2):
        d.line([(x, 1), (min(x + step, w - 1), 1)], fill=(90, 96, 116), width=2)
        d.line([(x, h - 2), (min(x + step, w - 1), h - 2)], fill=(90, 96, 116), width=2)
    for y in range(0, h, step * 2):
        d.line([(1, y), (1, min(y + step, h - 1))], fill=(90, 96, 116), width=2)
        d.line([(w - 2, y), (w - 2, min(y + step, h - 1))], fill=(90, 96, 116), width=2)

    def _font(size, bold=True):
        import os
        names = ["Arial Bold.ttf" if bold else "Arial.ttf"]
        for n in names:
            p = f"/System/Library/Fonts/Supplemental/{n}"
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except OSError:
                    pass
        return ImageFont.load_default()

    big = _font(max(14, min(w, h) // 12))
    small = _font(max(10, min(w, h) // 22), bold=False)
    lines = ["GAMBAR BELUM ADA"]
    if label:
        base = label.split("/")[-1]
        lines.append(base if len(base) <= 44 else base[:41] + "...")
    total_h = big.size + 10 + (small.size + 8 if len(lines) > 1 else 0)
    y = (h - total_h) // 2
    for i, text in enumerate(lines):
        f = big if i == 0 else small
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2, y), text, font=f,
               fill=(190, 196, 214) if i == 0 else (130, 137, 158))
        y += f.size + (10 if i == 0 else 8)

    import hashlib
    import tempfile
    from pathlib import Path
    tag = hashlib.md5(f"{w}x{h}:{label}".encode()).hexdigest()[:10]
    path = Path(tempfile.gettempdir()) / f"mini_remotion_placeholder_{tag}.png"
    if not path.exists():
        img.save(path)
    _PLACEHOLDER_CACHE[key] = str(path)
    return str(path)


# --- cues -----------------------------------------------------------------

def cues_from_text(text: str) -> list[list]:
    """'whoosh@0.1, click@3.2' (boleh dipisah koma atau baris) -> [['whoosh', 0.1], ...]"""
    if not text:
        return []
    parts: list[str] = []
    for line in str(text).replace(",", "\n").splitlines():
        line = line.strip()
        if line:
            parts.append(line)
    out = []
    for item in parts:
        if "@" not in item:
            raise ValueError(f"Cue SFX tidak valid: {item!r} (format: nama@detik)")
        name, _, t = item.rpartition("@")
        out.append([name.strip(), round(float(t), 3)])
    return out


def silence_from_text(text: str) -> list[list]:
    """'3.2-3.8' (satu per baris) -> [[3.2, 3.8], ...] detik lokal scene."""
    out = []
    if not text:
        return out
    for line in str(text).replace(",", "\n").splitlines():
        line = line.strip()
        if not line:
            continue
        if "-" not in line:
            raise ValueError(f"Jeda tidak valid: {line!r} (format: t0-t1, mis. 3.2-3.8)")
        a, _, b = line.partition("-")
        t0, t1 = float(a.strip()), float(b.strip())
        if t1 <= t0:
            raise ValueError(f"Jeda {line!r}: t1 harus lebih besar dari t0")
        out.append([round(t0, 3), round(t1, 3)])
    return out


def silence_to_text(spans) -> str:
    if not spans:
        return ""
    return "\n".join(f"{float(a):g}-{float(b):g}" for a, b in spans)


def cues_to_text(cues) -> str:
    if not cues:
        return ""
    lines = []
    for name, t in cues:
        if isinstance(t, (list, tuple)):
            lines.extend(f"{name}@{float(x):g}" for x in t)
        else:
            lines.append(f"{name}@{float(t):g}")
    return "\n".join(lines)


def _build_silence(raw):
    if not raw:
        return None
    if isinstance(raw, str):
        return silence_from_text(raw) or None
    return [[float(x[0]), float(x[1])] for x in raw]


def _build_cues(raw):
    if not raw:
        return None
    if isinstance(raw, str):
        return cues_from_text(raw) or None
    out = []
    for item in raw:
        name, t = item[0], item[1]
        if isinstance(t, (list, tuple)):
            out.append((str(name), [float(x) for x in t]))
        else:
            out.append((str(name), float(t)))
    return out


# --- composition ----------------------------------------------------------

def _opt_color(v):
    if v is None:
        return None
    return (int(v[0]), int(v[1]), int(v[2]))


def _gradient(v):
    if v is None:
        return None
    return (_opt_color(v[0]), _opt_color(v[1]))


def _camera(v):
    if not v:
        return None
    cam = {}
    if "zoom" in v and v["zoom"] is not None:
        cam["zoom"] = (float(v["zoom"][0]), float(v["zoom"][1]))
    if "pan" in v and v["pan"] is not None:
        cam["pan"] = ((float(v["pan"][0][0]), float(v["pan"][0][1])),
                      (float(v["pan"][1][0]), float(v["pan"][1][1])))
    if "anchor" in v and v["anchor"] is not None:
        cam["anchor"] = (float(v["anchor"][0]), float(v["anchor"][1]))
    return cam or None


def build_sequence(s: dict, warn=None) -> Sequence:
    if "root" not in s:
        raise ValueError("Scene tidak punya 'root'.")
    duration = float(s.get("duration_sec", 3.0))
    root = s["root"]
    if isinstance(root, dict):
        # CaptionHighlight yang masih berupa kalimat dipecah jadi kata bertiming.
        enrich_captions(root, duration, warn=warn)
    return Sequence(
        start_sec=float(s.get("start_sec", 0.0)),
        duration_sec=duration,
        root=component_from_dict(root, warn=warn, placeholder=placeholder_image),
        fade_out_sec=float(s.get("fade_out_sec", 0.35)),
        transition=str(s.get("transition", "cut")),
        transition_sec=float(s.get("transition_sec", 0.0)),
        cues=_build_cues(s.get("cues")),
        silence=_build_silence(s.get("silence")),
    )


def build_composition(project: dict, warn=None) -> Composition:
    c = project.get("composition", {}) or {}
    for key in c:
        if key not in _KNOWN_COMPOSITION:
            if warn:
                warn(f"composition: field '{key}' tidak dikenal, diabaikan")
    comp = Composition(
        width=int(c.get("width", 1080)),
        height=int(c.get("height", 1920)),
        fps=int(c.get("fps", 30)),
        bg_color=tuple(c.get("bg_color") or (18, 18, 22)),
        bg_gradient=_gradient(c.get("bg_gradient")),
        bg_grain=float(c.get("bg_grain", 0.0)),
        bg_vignette=float(c.get("bg_vignette", 0.0)),
        bg_seed=int(c.get("bg_seed", 7)),
        camera=_camera(c.get("camera")),
    )
    for s in project.get("sequences", []) or []:
        comp.add_sequence(build_sequence(s, warn=warn))
    return comp


_KNOWN_COMPOSITION = {
    "width", "height", "fps", "bg_color", "bg_gradient", "bg_grain",
    "bg_vignette", "bg_seed", "camera",
    # metadata yang sah disimpan walau tidak dipakai engine:
    "title", "duration_sec", "version",
}


def composition_to_dict(comp: Composition) -> dict:
    """Composition -> {'composition': ..., 'sequences': [...]} (tanpa audio/render)."""
    cam = None
    if comp.camera:
        cam = {
            "zoom": list(comp.camera["zoom"]) if comp.camera.get("zoom") else None,
            "pan": [list(p) for p in comp.camera["pan"]] if comp.camera.get("pan") else None,
            "anchor": list(comp.camera["anchor"]) if comp.camera.get("anchor") else None,
        }
    composition = {
        "width": comp.width,
        "height": comp.height,
        "fps": comp.fps,
        "bg_color": list(comp.bg_color),
        "bg_gradient": (
            [list(comp.bg_gradient[0]), list(comp.bg_gradient[1])]
            if comp.bg_gradient else None
        ),
        "bg_grain": comp.bg_grain,
        "bg_vignette": comp.bg_vignette,
        "bg_seed": comp.bg_seed,
        "camera": cam,
    }
    sequences = []
    for seq in comp.sequences:
        sequences.append({
            "start_sec": seq.start_sec,
            "duration_sec": seq.duration_sec,
            "fade_out_sec": seq.fade_out_sec,
            "transition": seq.transition,
            "transition_sec": seq.transition_sec,
            "cues": _cues_to_local(seq),
            "silence": ([[t0 - seq.start_sec, t1 - seq.start_sec]
                         for t0, t1 in seq.all_silence()] or []),
            "root": component_to_dict(seq.root),
        })
    return {"composition": composition, "sequences": sequences}


def _cues_to_local(seq) -> list[list]:
    """Kembalikan cue dalam waktu LOKAL scene (seperti ditulis di spec)."""
    if not seq.cues:
        return []
    items = list(seq.cues.items()) if isinstance(seq.cues, dict) else list(seq.cues)
    out = []
    for name, local in items:
        if isinstance(local, (list, tuple)):
            out.append([name, [round(float(x), 3) for x in local]])
        else:
            out.append([name, round(float(local), 3)])
    return out


# --- bentuk datar untuk GUI (gradient & camera dipecah jadi field sederhana) ---

def composition_to_flat(spec: dict) -> dict:
    grad = spec.get("bg_gradient")
    cam = spec.get("camera") or {}
    zoom = cam.get("zoom") or (1.0, 1.0)
    pan = cam.get("pan") or ((0.0, 0.0), (0.0, 0.0))
    anchor = cam.get("anchor") or (0.5, 0.5)
    return {
        "width": spec.get("width", 1080),
        "height": spec.get("height", 1920),
        "fps": spec.get("fps", 30),
        "bg_color": spec.get("bg_color") or [18, 18, 22],
        "use_gradient": bool(grad),
        "grad_top": (grad[0] if grad else [12, 14, 32]),
        "grad_bottom": (grad[1] if grad else [48, 20, 12]),
        "bg_grain": spec.get("bg_grain", 0.0),
        "bg_vignette": spec.get("bg_vignette", 0.0),
        "bg_seed": spec.get("bg_seed", 7),
        "use_camera": bool(cam),
        "zoom0": float(zoom[0]), "zoom1": float(zoom[1]),
        "pan_x0": float(pan[0][0]), "pan_y0": float(pan[0][1]),
        "pan_x1": float(pan[1][0]), "pan_y1": float(pan[1][1]),
        "anchor0": float(anchor[0]), "anchor1": float(anchor[1]),
    }


def composition_from_flat(flat: dict, base: dict | None = None) -> dict:
    """Bentuk datar -> spec composition.

    `base` = spec asli; field yang tidak diedit di GUI (mis. `title`,
    `duration_sec`) dipertahankan, tidak dihapus.
    """
    out = dict(base or {})
    out.update({
        "width": int(flat.get("width", 1080)),
        "height": int(flat.get("height", 1920)),
        "fps": int(flat.get("fps", 30)),
        "bg_color": [int(x) for x in flat.get("bg_color", [18, 18, 22])],
        "bg_gradient": None,
        "bg_grain": float(flat.get("bg_grain", 0.0)),
        "bg_vignette": float(flat.get("bg_vignette", 0.0)),
        "bg_seed": int(flat.get("bg_seed", 7)),
        "camera": None,
    })
    if flat.get("use_gradient"):
        out["bg_gradient"] = [
            [int(x) for x in flat.get("grad_top", [12, 14, 32])],
            [int(x) for x in flat.get("grad_bottom", [48, 20, 12])],
        ]
    if flat.get("use_camera"):
        out["camera"] = {
            "zoom": [float(flat.get("zoom0", 1.0)), float(flat.get("zoom1", 1.0))],
            "pan": [[float(flat.get("pan_x0", 0.0)), float(flat.get("pan_y0", 0.0))],
                    [float(flat.get("pan_x1", 0.0)), float(flat.get("pan_y1", 0.0))]],
            "anchor": [float(flat.get("anchor0", 0.5)), float(flat.get("anchor1", 0.5))],
        }
    return out


def audio_to_flat(audio: dict) -> dict:
    return {
        "voiceover": audio.get("voiceover") or "",
        "bgm": audio.get("bgm") or "(none)",
        "bgm_file": audio.get("bgm_file") or "",
        "bgm_volume": audio.get("bgm_volume", 0.35),
        "sfx": cues_to_text(audio.get("sfx") or []),
    }


def audio_from_flat(flat: dict) -> dict:
    bgm = flat.get("bgm") or "(none)"
    return {
        "voiceover": flat.get("voiceover") or None,
        "bgm": None if bgm in ("", "(none)") else bgm,
        "bgm_file": flat.get("bgm_file") or None,
        "bgm_volume": float(flat.get("bgm_volume", 0.35)),
        "sfx": cues_from_text(flat.get("sfx") or ""),
    }
