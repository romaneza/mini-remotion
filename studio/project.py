"""Simpan/muat file proyek JSON + nilai default."""
import copy
import json
import os
from pathlib import Path

from .schema import default_component

VERSION = 1

DEFAULT_PROJECT: dict = {
    "version": VERSION,
    "composition": {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "bg_color": [18, 18, 22],
        "bg_gradient": None,
        "bg_grain": 0.0,
        "bg_vignette": 0.0,
        "bg_seed": 7,
        "camera": None,
    },
    "audio": {
        "voiceover": None,
        "bgm": None,        # "calm" | "energetic" | None
        "bgm_file": None,
        "bgm_volume": 0.35,
        "sfx": [],          # [["whoosh", 0.1], ...] — di luar cues scene
        "sfx_mode": "manual",  # "manual" | "auto" (turunkan dari timeline)
    },
    "render": {
        "out": "output.mp4",
        "chunk_sec": 0.0,
        "crf": 18,
        "preset": "medium",
    },
    "sequences": [],
}


def _merge_defaults(data: dict, defaults: dict) -> dict:
    """Isi field yang hilang dari default (tanpa menimpa yang sudah ada)."""
    out = copy.deepcopy(defaults)
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge_defaults(v, out[k])
        else:
            out[k] = v
    return out


def new_project() -> dict:
    """Proyek kosong dengan satu scene pembuka."""
    proj = copy.deepcopy(DEFAULT_PROJECT)
    proj["sequences"] = [_new_scene()]
    return proj


def _new_scene() -> dict:
    return {
        "start_sec": 0.0,
        "duration_sec": 3.0,
        "fade_out_sec": 0.35,
        "transition": "cut",
        "transition_sec": 0.0,
        "cues": [],
        "root": default_component("VStack"),
    }


def example_project() -> dict:
    """Proyek contoh 3 scene yang mendemokan gradient, transisi, kamera, cue."""
    proj = copy.deepcopy(DEFAULT_PROJECT)
    proj["composition"].update({
        "bg_gradient": [[12, 14, 32], [48, 20, 12]],
        "bg_grain": 4,
        "bg_vignette": 0.45,
        "camera": {"zoom": [1.0, 1.08], "pan": [[0, 0], [0, -30]], "anchor": [0.5, 0.5]},
    })
    proj["audio"].update({"bgm": "calm"})

    def scene(start, dur, root, transition="cut", tsec=0.0, cues=None):
        return {
            "start_sec": start, "duration_sec": dur, "fade_out_sec": 0.35,
            "transition": transition, "transition_sec": tsec,
            "cues": cues or [], "root": root,
        }

    badge1 = default_component("Badge")
    badge1.update({"label": "CONTOH", "bg_color": [255, 107, 0]})
    text1 = default_component("Text")
    text1.update({"text": "Tiga scene,\ntiga transisi", "size": 84, "anim": "zoom_in"})
    text2 = default_component("Text")
    text2.update({"text": "gradient + grain + kamera", "size": 40, "anim": "slide_up",
                  "delay_sec": 0.3, "color": [200, 200, 210]})
    st1 = default_component("VStack")
    st1.update({"gap": 36, "children": [badge1, text1, text2]})

    badge2 = default_component("Badge")
    badge2.update({"label": "IRIS", "bg_color": [0, 140, 255]})
    text3 = default_component("Text")
    text3.update({"text": "Transisi iris", "size": 84, "anim": "pop"})
    st2 = default_component("VStack")
    st2.update({"gap": 36, "children": [badge2, text3]})

    t_a = default_component("Text")
    t_a.update({"text": "Tumpang tindih", "size": 96, "anim": "none", "z": 0})
    b_c = default_component("Badge")
    b_c.update({"label": "z = 1", "bg_color": [255, 107, 0], "anim": "pop",
                "delay_sec": 0.4, "z": 1, "offset": [0, -110]})
    st3 = default_component("Stack")
    st3.update({"children": [t_a, b_c]})

    proj["sequences"] = [
        scene(0.0, 3.0, st1, cues=[["whoosh", 0.1]]),
        scene(3.0, 3.0, st2, transition="iris", tsec=0.7, cues=[["iris", 0.05]]),
        scene(6.0, 2.0, st3, transition="wipe_left", tsec=0.5, cues=[["shutter", 0.0]]),
    ]
    return proj


_BGM_MOODS = ("calm", "energetic")


def normalize_audio(audio: dict, warn=None) -> dict:
    """Rapikan bentuk audio dari dialek lain supaya dipahami Studio.

    Yang ditangani:
      - `bgm` berupa objek {"src": ..., "volume": ...} -> bgm_file + bgm_volume
      - `bgm` berupa path file (bukan mood)             -> bgm_file
      - `voiceover` berupa daftar klip                  -> dilaporkan, diisi manual
    """
    out = dict(audio or {})

    bgm = out.get("bgm")
    if isinstance(bgm, dict):
        src = bgm.get("src") or bgm.get("file")
        if src:
            out["bgm_file"] = src
            if warn:
                warn(f"audio.bgm berupa objek: dipakai sebagai file BGM ({src})")
        if bgm.get("volume") is not None:
            out["bgm_volume"] = float(bgm["volume"])
        out["bgm"] = None
    elif isinstance(bgm, str) and bgm and bgm not in _BGM_MOODS:
        out["bgm_file"] = bgm
        out["bgm"] = None
        if warn:
            warn(f"audio.bgm '{bgm}' bukan mood calm/energetic -> dibaca sebagai file BGM")

    vo = out.get("voiceover")
    if isinstance(vo, list):
        srcs = [c.get("src") for c in vo if isinstance(c, dict) and c.get("src")]
        out["voiceover"] = None
        out["voiceover_clips"] = vo
        if warn:
            warn(f"audio.voiceover berupa daftar {len(vo)} klip — VO per-scene belum "
                 f"didukung otomatis. Isi satu file Voiceover di Pengaturan Proyek"
                 + (f" (mis. {srcs[0]})" if srcs else ""))
    elif vo is not None and not isinstance(vo, str):
        out["voiceover"] = None
        if warn:
            warn(f"audio.voiceover bertipe {type(vo).__name__}, bukan path -> diabaikan")

    return out


def load_project(path: str, warn=None) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    merged = _merge_defaults(data, DEFAULT_PROJECT)
    merged["audio"] = normalize_audio(merged.get("audio"), warn)
    return merged


def save_project(path: str, project: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(project, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)
