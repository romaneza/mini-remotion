"""Deskripsi field tiap komponen.

Satu sumber kebenaran untuk:
  - membangun form di GUI (tipe input, opsi, label)
  - membuat scene/komponen baru dengan default yang benar

Setiap Field:
    name    nama parameter saat memanggil komponen (mis. "padding")
    kind    tipe input (lihat konstanta di bawah)
    default nilai default (list untuk color/pair)
    attr    nama atribut objek; None = sama dengan name.
            Bisa tuple dua nama kalau satu param tersimpan sebagai dua atribut
            (mis. Badge.padding -> pad_x, pad_y)
    options untuk kind ENUM
    label   teks yang tampil di GUI
"""
from collections import namedtuple

from engine.motion import ANIMS
from engine.transition import TRANSITIONS

Field = namedtuple("Field", "name kind default attr options label")

# --- kind -----------------------------------------------------------------
STR = "str"
TEXT = "text"          # multiline
INT = "int"
INTOPT = "int?"        # int atau None
FLOAT = "float"
BOOL = "bool"
COLOR = "color"        # [r, g, b]
COLOROPT = "color?"    # [r, g, b] atau None
PAIR = "pair"          # [a, b]
ENUM = "enum"
CHILDREN = "children"  # daftar komponen (rekursif)
WORDS = "words"        # daftar {word, start, end} (CaptionHighlight)
ITEMS = "items"        # daftar bentuk untuk Shape (JSON mentah)
PATH = "path"          # path file gambar

ALIGN = ("left", "center", "right")


def _anim_fields(anim_default: str, distance_default: float) -> list[Field]:
    """Field animasi bersama (dipasang ke semua komponen, lihat _apply_anim_kwargs)."""
    return [
        Field("anim", ENUM, anim_default, None, ANIMS, "Animasi masuk"),
        Field("delay_sec", FLOAT, 0.0, None, None, "Delay (detik)"),
        Field("distance", FLOAT, distance_default, None, None, "Jarak animasi (px)"),
        Field("anim_duration", FLOAT, 0.5, None, None, "Durasi animasi (detik)"),
        Field("opacity", FLOAT, 1.0, None, None, "Opasitas (0-1)"),
        Field("z", INT, 0, None, None, "Urutan Z (lapisan)"),
        Field("offset", PAIR, [0, 0], None, None, "Geser (x, y) px"),
    ]


SCHEMA: dict[str, list[Field]] = {
    "Text": [
        Field("text", TEXT, "", None, None, "Teks"),
        Field("size", INT, 56, None, None, "Ukuran font"),
        Field("color", COLOR, [245, 245, 247], None, None, "Warna teks"),
        Field("max_width", INT, 900, None, None, "Lebar maks (px)"),
        Field("max_height", INTOPT, None, None, None, "Tinggi maks (px)"),
        Field("line_spacing", INT, 14, None, None, "Jarak antar baris"),
        Field("bold", BOOL, True, None, None, "Tebal"),
        Field("align", ENUM, "center", None, ALIGN, "Perataan"),
        Field("min_size", INT, 24, None, None, "Ukuran min (auto-shrink)"),
    ] + _anim_fields("slide_up", 60.0),

    "Badge": [
        Field("label", STR, "BADGE", None, None, "Label"),
        Field("bg_color", COLOR, [255, 107, 0], None, None, "Warna latar"),
        Field("text_color", COLOR, [255, 255, 255], None, None, "Warna teks"),
        Field("size", INT, 32, "font.size", None, "Ukuran font"),
        Field("padding", PAIR, [28, 12], ("pad_x", "pad_y"), None, "Padding (x, y)"),
    ] + _anim_fields("slide_up", 25.0),

    "ImageBox": [
        Field("image_path", PATH, "", "_source_path", None, "File gambar"),
        Field("width", INT, 860, None, None, "Lebar (px)"),
        Field("height", INT, 540, None, None, "Tinggi (px)"),
        Field("radius", INT, 28, None, None, "Sudut membulat (px)"),
        Field("border_color", COLOROPT, [55, 55, 65], None, None, "Warna border"),
        Field("border_width", INT, 3, None, None, "Tebal border (px)"),
    ] + _anim_fields("scale_in", 60.0),

    "CaptionHighlight": [
        Field("words", WORDS, [], None, None, "Kata + waktu (otomatis)"),
        Field("size", INT, 58, "font.size", None, "Ukuran font"),
        Field("max_width", INT, 900, None, None, "Lebar maks (px)"),
        Field("word_spacing", INT, 16, None, None, "Jarak antar kata"),
        Field("line_spacing", INT, 20, None, None, "Jarak antar baris"),
        Field("base_color", COLOR, [230, 230, 235], None, None, "Warna teks dasar"),
        Field("active_text_color", COLOR, [255, 255, 255], None, None, "Warna kata aktif"),
        Field("highlight_bg", COLOR, [255, 107, 0], None, None, "Sorot kata aktif"),
        Field("pill_pad", PAIR, [14, 6], ("pill_pad_x", "pill_pad_y"), None, "Padding sorot"),
        Field("pill_radius", INT, 14, None, None, "Radius sorot (px)"),
        Field("align", ENUM, "center", None, ALIGN, "Perataan"),
    ] + _anim_fields("none", 60.0),

    "VStack": [
        Field("gap", INT, 28, None, None, "Jarak antar anak (px)"),
        Field("children", CHILDREN, [], None, None, "Anak"),
    ] + _anim_fields("none", 60.0),

    "Stack": [
        Field("gap", INT, 0, None, None, "Jarak antar anak (px)"),
        Field("children", CHILDREN, [], None, None, "Anak"),
    ] + _anim_fields("none", 60.0),

    "Shape": [
        Field("items", ITEMS, [], None, None, "Bentuk (JSON)"),
        Field("width", INT, 880, None, None, "Lebar (px)"),
        Field("height", INT, 760, None, None, "Tinggi (px)"),
        Field("background", COLOROPT, [18, 20, 26], None, None, "Latar (opsional)"),
        Field("radius", INT, 20, None, None, "Sudut latar (px)"),
    ] + _anim_fields("scale_in", 60.0),
}

# Tipe yang bisa ditambah sebagai anak di dalam container.
ADDABLE_TYPES = ("Badge", "Text", "ImageBox", "Shape", "VStack", "Stack")

# Tipe container (punya anak).
CONTAINER_TYPES = ("VStack", "Stack")


def default_component(ctype: str) -> dict:
    """Komponen baru (dict spec) untuk tipe tertentu, nilai default dari schema."""
    if ctype not in SCHEMA:
        raise ValueError(f"Tipe komponen tidak dikenal: {ctype}")
    out: dict = {"type": ctype}
    for f in SCHEMA[ctype]:
        out[f.name] = f.default if not isinstance(f.default, list) else list(f.default)
    return out


# Field untuk metadata scene (bukan komponen).
SCENE_FIELDS = [
    Field("start_sec", FLOAT, 0.0, None, None, "Mulai (detik)"),
    Field("duration_sec", FLOAT, 3.0, None, None, "Durasi (detik)"),
    Field("fade_out_sec", FLOAT, 0.35, None, None, "Fade out (detik)"),
    Field("transition", ENUM, "cut", None, TRANSITIONS, "Transisi masuk"),
    Field("transition_sec", FLOAT, 0.0, None, None, "Durasi transisi (detik)"),
    Field("cues", TEXT, "", None, None, "SFX cue: nama@detik (1 per baris)"),
    Field("silence", TEXT, "", None, None, "Jeda dramatis: t0-t1 (1 per baris)"),
]


# --- pengaturan proyek ----------------------------------------------------
# Di GUI, bagian bersarang (gradient, camera) diratakan jadi field sederhana.
# app.py mengonversi bolak-balik lewat to_flat/from_flat.

BGM_OPTIONS = ("(none)", "calm", "energetic")

COMPOSITION_EDIT_FIELDS = [
    Field("width", INT, 1080, None, None, "Lebar (px)"),
    Field("height", INT, 1920, None, None, "Tinggi (px)"),
    Field("fps", INT, 30, None, None, "FPS"),
    Field("bg_color", COLOR, [18, 18, 22], None, None, "Warna latar"),
    Field("use_gradient", BOOL, False, None, None, "Pakai gradient"),
    Field("grad_top", COLOR, [12, 14, 32], None, None, "Gradient atas"),
    Field("grad_bottom", COLOR, [48, 20, 12], None, None, "Gradient bawah"),
    Field("bg_grain", FLOAT, 0.0, None, None, "Grain (0-30)"),
    Field("bg_vignette", FLOAT, 0.0, None, None, "Vignette (0-1)"),
    Field("bg_seed", INT, 7, None, None, "Seed noise"),
    Field("use_camera", BOOL, False, None, None, "Pakai gerak kamera"),
    Field("zoom0", FLOAT, 1.0, None, None, "Zoom awal"),
    Field("zoom1", FLOAT, 1.0, None, None, "Zoom akhir"),
    Field("pan_x0", FLOAT, 0.0, None, None, "Geser X awal"),
    Field("pan_y0", FLOAT, 0.0, None, None, "Geser Y awal"),
    Field("pan_x1", FLOAT, 0.0, None, None, "Geser X akhir"),
    Field("pan_y1", FLOAT, 0.0, None, None, "Geser Y akhir"),
    Field("anchor0", FLOAT, 0.5, None, None, "Anchor X"),
    Field("anchor1", FLOAT, 0.5, None, None, "Anchor Y"),
]

AUDIO_FIELDS = [
    Field("voiceover", PATH, "", None, None, "Voiceover"),
    Field("bgm", ENUM, "(none)", None, BGM_OPTIONS, "Musik latar"),
    Field("bgm_file", PATH, "", None, None, "File BGM (opsional)"),
    Field("bgm_volume", FLOAT, 0.35, None, None, "Volume BGM (0-1)"),
    Field("sfx", TEXT, "", None, None, "SFX tambahan: nama@detik"),
]

RENDER_FIELDS = [
    Field("out", STR, "output.mp4", None, None, "File output"),
    Field("chunk_sec", FLOAT, 0.0, None, None, "Chunk render (0=nonaktif)"),
    Field("crf", INT, 18, None, None, "Kualitas (CRF)"),
    Field("preset", ENUM, "medium", None,
          ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium",
           "slow", "slower", "veryslow"), "Preset encoder"),
]
