"""Galeri template diagram untuk komponen Shape.

Setiap template menghasilkan daftar `items` siap pakai + ukuran kanvas.
Pengguna memilih template, mengisi teks/warna, lalu Shape-nya bisa diedit
per bentuk di panel editor (studio/shape_editor.py).

Koordinat relatif terhadap kanvas Shape (0,0 = kiri atas).
"""
from dataclasses import dataclass, field

# Palet default (bisa diganti lewat parameter `colors`)
PALETTE = {
    "bg": [18, 20, 26],
    "line": [45, 55, 72],
    "text": [248, 250, 252],
    "muted": [148, 163, 184],
    "accent": [255, 115, 36],
    "gold": [255, 184, 77],
    "sky": [56, 189, 248],
    "mint": [74, 222, 128],
    "violet": [168, 85, 247],
    "rose": [239, 68, 68],
    "cream": [244, 240, 230],
}


@dataclass
class Diagram:
    name: str
    title: str
    hint: str
    width: int
    height: int
    build: callable
    slots: list[str] = field(default_factory=list)  # nama parameter teks


def _txt(at, text, size=28, color=None, anchor="la", bold=True):
    return {"kind": "text", "at": list(at), "text": str(text), "size": size,
            "color": list(color or PALETTE["text"]), "anchor": anchor,
            "bold": bold}


def _rect(xy, fill=None, radius=10, stroke=None, sw=0):
    return {"kind": "rect", "xy": list(xy), "fill": list(fill or PALETTE["line"]),
            "radius": radius,
            **({"stroke": list(stroke), "stroke_width": sw} if stroke else {})}


def _ell(xy, fill=None, stroke=None, sw=0):
    return {"kind": "ellipse", "xy": list(xy), "fill": list(fill or PALETTE["line"]),
            **({"stroke": list(stroke), "stroke_width": sw} if stroke else {})}


def _arrow(frm, to, color=None, width=5):
    return {"kind": "arrow", "from": list(frm), "to": list(to),
            "stroke": list(color or PALETTE["accent"]), "width": width}


def _line(frm, to, color=None, width=4):
    return {"kind": "line", "from": list(frm), "to": list(to),
            "stroke": list(color or PALETTE["muted"]), "width": width}


# ── template ───────────────────────────────────────────────────────────────

def tumpukan_lapisan(labels=None, accent=None, **kw):
    """Lapisan bertumpuk (film, arsitektur, protokol)."""
    labels = labels or ["Lapisan atas", "Lapisan tengah", "Lapisan bawah", "Dasar"]
    accent = accent or PALETTE["gold"]
    items = [_txt((16, 20), "STRUKTUR LAPISAN", 30, PALETTE["muted"])]
    y = 90
    for i, name in enumerate(labels):
        h = 96
        fill = [46 + i * 10, 54 + i * 8, 70 + i * 6]
        items.append(_txt((16, y + h / 2 - 18), name, 26, PALETTE["text"]))
        items.append(_rect([250, y, 860, y + h], fill, 12,
                           accent if i == 0 else None, 4 if i == 0 else 0))
        y += h + 26
    items.append(_arrow((120, y + 10), (120, y + 100), accent, 5))
    return items, 900, y + 140


def alur_proses(steps=None, accent=None, **kw):
    """Alur A -> B -> C mendatar atau menurun."""
    steps = steps or ["Langkah 1", "Langkah 2", "Langkah 3"]
    accent = accent or PALETTE["sky"]
    items = []
    h = 120
    y = 60
    for i, s in enumerate(steps):
        items.append(_rect([120, y, 780, y + h], [34 + i * 8, 42 + i * 8, 58 + i * 8], 16,
                           accent, 3))
        items.append(_txt((450, y + h / 2 - 16), f"{i + 1}. {s}", 30,
                          PALETTE["text"], "ma"))
        if i < len(steps) - 1:
            items.append(_arrow((450, y + h + 8), (450, y + h + 52), accent, 6))
        y += h + 60
    return items, 900, y + 40


def perbandingan(kiri="Opsi A", kanan="Opsi B", accent=None, **kw):
    """Dua kolom berdampingan."""
    accent = accent or PALETTE["accent"]
    items = [
        _rect([20, 40, 440, 120], accent, 14),
        _txt((230, 62), kiri, 32, [18, 20, 26], "ma"),
        _rect([460, 40, 880, 120], PALETTE["sky"], 14),
        _txt((670, 62), kanan, 32, [18, 20, 26], "ma"),
        _rect([20, 140, 440, 760], [30, 38, 52], 14, accent, 3),
        _rect([460, 140, 880, 760], [30, 38, 52], 14, PALETTE["sky"], 3),
        _line((450, 40), (450, 780), PALETTE["muted"], 3),
    ]
    return items, 900, 800


def foto_instan(reagen="reagen", accent=None, **kw):
    """Foto instan: bingkai putih, dagu tebal berisi kantong reagen."""
    accent = accent or PALETTE["gold"]
    items = [
        _rect([120, 40, 560, 560], PALETTE["cream"], 8, [200, 195, 182], 3),
        _rect([142, 62, 538, 448], [150, 152, 160], 4),
        _txt((340, 220), "GAMBAR", 42, [120, 124, 134], "ma"),
        _rect([142, 468, 538, 538], accent, 10),
        _ell([280, 482, 420, 524], [255, 205, 120]),
        _txt((350, 487), reagen, 26, [120, 80, 20], "ma"),
        _arrow((700, 340), (570, 500), PALETTE["accent"], 6),
        _txt((710, 310), "bingkai tebal", 28, PALETTE["accent"]),
        _txt((710, 345), "= kantong kimia", 24, accent),
    ]
    return items, 900, 620


def mekanisme_rol(accent=None, **kw):
    """Dua rol menekan lembar, cairan menyebar."""
    accent = accent or PALETTE["sky"]
    items = [
        _rect([130, 240, 800, 400], PALETTE["cream"], 8, [200, 195, 182], 3),
        _rect([142, 286, 788, 354], [255, 214, 140], 6),
        _ell([150, 190, 230, 270], PALETTE["muted"]),
        _ell([150, 370, 230, 450], PALETTE["muted"]),
        _txt((12, 218), "rol", 26, PALETTE["muted"]),
        _arrow((270, 205), (620, 205), accent, 6),
        _arrow((270, 435), (620, 435), accent, 6),
        _txt((640, 188), "lembar", 26, accent),
        _txt((640, 218), "ditarik", 26, accent),
        _txt((640, 418), "cairan", 26, PALETTE["gold"]),
        _txt((640, 448), "rata", 26, PALETTE["gold"]),
        _txt((465, 520), "dua rol menekan → kantong pecah", 30, PALETTE["text"], "ma"),
    ]
    return items, 900, 580


def perisai_blokir(accent=None, **kw):
    """Sumber → penghalang → area terlindung."""
    accent = accent or PALETTE["violet"]
    items = [
        _ell([60, 40, 200, 180], PALETTE["gold"]),
        _txt((130, 190), "sumber", 26, PALETTE["gold"], "ma"),
    ]
    import math
    for a in [i * 0.7854 for i in range(8)]:
        items.append(_line((130 + 90 * math.cos(a), 110 + 90 * math.sin(a)),
                           (130 + 140 * math.cos(a), 110 + 140 * math.sin(a)),
                           PALETTE["gold"], 4))
    for y in (90, 140, 190):
        items.append(_arrow((230, y), (400, y + 90), [255, 220, 140], 5))
    items += [
        _rect([380, 40, 560, 700], [52, 44, 78], 16, accent, 6),
        _txt((470, 340), "PENGHALANG", 28, accent, "ma"),
        _rect([590, 100, 860, 640], [14, 12, 22], 14, [70, 64, 96], 3),
        _txt((725, 340), "area terjaga", 28, PALETTE["mint"], "ma"),
        _txt((725, 380), "tetap aman", 26, PALETTE["mint"], "ma"),
    ]
    return items, 900, 740


def muncul_bertahap(accent=None, **kw):
    """Proses yang berakhir dengan hasil muncul."""
    accent = accent or PALETTE["mint"]
    items = [
        _rect([140, 40, 560, 560], PALETTE["cream"], 8, [200, 195, 182], 3),
        _rect([162, 62, 538, 448], [180, 186, 196], 4),
        _txt((350, 220), "HASIL", 44, PALETTE["text"], "ma"),
    ]
    for i, c in enumerate(([150, 160, 176], [176, 184, 198], [202, 208, 220],
                           [224, 229, 238], [240, 243, 248])):
        items.append(_rect([162, 300 + i * 32, 538, 300 + i * 32 + 28], c, 2))
    items += [
        _arrow((620, 200), (620, 440), accent, 6),
        _txt((640, 180), "proses", 26, accent),
        _txt((640, 212), "berjalan", 26, accent),
        _txt((350, 600), "semua selesai → hasil terlihat", 28, PALETTE["text"], "ma"),
    ]
    return items, 900, 660


def kamera(accent=None, **kw):
    """Badan kamera + lensa + mulut keluar."""
    accent = accent or PALETTE["gold"]
    items = [
        _rect([160, 60, 720, 420], [42, 46, 58], 28, PALETTE["muted"], 4),
        _rect([250, 120, 630, 250], [22, 26, 34], 14),
        _txt((440, 160), "KAMERA", 34, PALETTE["muted"], "ma"),
        _ell([320, 190, 560, 250], accent),
        _rect([400, 420, 480, 490], [58, 64, 80], 8),
        _ell([388, 452, 428, 492], PALETTE["muted"]),
        _ell([452, 452, 492, 492], PALETTE["muted"]),
        _rect([310, 495, 570, 690], PALETTE["cream"], 6, [200, 195, 182], 3),
        _rect([330, 512, 550, 630], [190, 186, 176], 4),
        _arrow((440, 600), (440, 720), PALETTE["accent"], 7),
        _txt((440, 740), "tekan · keluar", 26, PALETTE["accent"], "ma"),
    ]
    return items, 900, 780


def lingkaran_porsi(labels=None, accent=None, **kw):
    """Diagram pai sederhana (porsi digambar sebagai batang)."""
    labels = labels or ["Bagian A", "Bagian B", "Bagian C"]
    accent = accent or PALETTE["sky"]
    colors = [PALETTE["accent"], PALETTE["sky"], PALETTE["mint"],
              PALETTE["violet"], PALETTE["gold"]]
    items = [_txt((16, 20), "KOMPOSISI", 30, PALETTE["muted"])]
    n = len(labels)
    w = 860 / max(1, n)
    for i, name in enumerate(labels):
        x = 20 + i * w
        items.append(_rect([x + 6, 120, x + w - 16, 520],
                           colors[i % len(colors)], 12))
        items.append(_txt((x + w / 2, 540), name, 24, PALETTE["text"], "ma"))
    return items, 900, 620


def timeline_garis(points=None, accent=None, **kw):
    """Garis waktu dengan titik penanda."""
    points = points or ["Awal", "Tengah", "Akhir"]
    accent = accent or PALETTE["gold"]
    items = [_line((60, 300), (840, 300), PALETTE["muted"], 6)]
    n = len(points)
    for i, name in enumerate(points):
        x = 60 + i * (780 / max(1, n - 1)) if n > 1 else 450
        items.append(_ell([x - 18, 282, x + 18, 318], accent))
        items.append(_txt((x, 210 if i % 2 == 0 else 340), name, 26,
                          PALETTE["text"], "ma"))
    return items, 900, 460


def grafik_batang(values=None, labels=None, accent=None, **kw):
    """Grafik batang sederhana."""
    values = values or [40, 65, 30, 85, 55]
    labels = labels or [f"n{i + 1}" for i in range(len(values))]
    accent = accent or PALETTE["sky"]
    items = [_line((90, 620), (860, 620), PALETTE["muted"], 4),
             _line((90, 80), (90, 620), PALETTE["muted"], 4)]
    n = len(values)
    slot = 760 / max(1, n)
    vmax = max(values) or 1
    for i, v in enumerate(values):
        x = 100 + i * slot
        h = 520 * (v / vmax)
        items.append(_rect([x, 620 - h, x + slot * 0.65, 620], accent, 8))
        items.append(_txt((x + slot * 0.32, 640), str(labels[i]), 24,
                          PALETTE["muted"], "ma"))
        items.append(_txt((x + slot * 0.32, 620 - h - 34), str(v), 24,
                          PALETTE["text"], "ma"))
    return items, 900, 700


DIAGRAMS: list[Diagram] = [
    Diagram("tumpukan_lapisan", "Tumpukan Lapisan",
            "Lapisan bertumpuk: film, arsitektur, protokol jaringan",
            900, 640, tumpukan_lapisan,
            ["Label 1", "Label 2", "Label 3", "Label 4"]),
    Diagram("alur_proses", "Alur Proses",
            "Langkah berurutan dengan panah: cara kerja, prosedur",
            900, 660, alur_proses,
            ["Langkah 1", "Langkah 2", "Langkah 3"]),
    Diagram("perbandingan", "Perbandingan Dua Kolom",
            "Dua opsi berdampingan: A vs B, sebelum vs sesudah",
            900, 800, perbandingan,
            ["Judul kiri", "Judul kanan"]),
    Diagram("foto_instan", "Foto Instan",
            "Bingkai putih dengan dagu tebal berisi kantong reagen",
            900, 620, foto_instan,
            ["Label kantong"]),
    Diagram("mekanisme_rol", "Mekanisme Rol",
            "Dua rol menekan lembar dan menyebarkan cairan",
            900, 580, mekanisme_rol, []),
    Diagram("perisai_blokir", "Perisai / Penghalang",
            "Sumber terhalang, area di belakangnya terlindungi",
            900, 740, perisai_blokir, []),
    Diagram("muncul_bertahap", "Hasil Muncul",
            "Proses berjalan lalu hasil terlihat bertahap",
            900, 660, muncul_bertahap, []),
    Diagram("kamera", "Badan Kamera",
            "Kamera dengan lensa dan mulut keluarnya foto",
            900, 780, kamera, []),
    Diagram("lingkaran_porsi", "Komposisi / Porsi",
            "Beberapa bagian sejajar dengan warna berbeda",
            900, 620, lingkaran_porsi,
            ["Bagian 1", "Bagian 2", "Bagian 3"]),
    Diagram("timeline_garis", "Garis Waktu",
            "Peristiwa berurutan pada satu garis",
            900, 460, timeline_garis,
            ["Titik 1", "Titik 2", "Titik 3"]),
    Diagram("grafik_batang", "Grafik Batang",
            "Perbandingan angka antar kategori",
            900, 700, grafik_batang, []),
]


def get(name: str) -> Diagram | None:
    for d in DIAGRAMS:
        if d.name == name:
            return d
    return None


def build_shape(name: str, **kwargs) -> dict:
    """Hasilkan spec Shape (dict) dari nama template."""
    dg = get(name)
    if dg is None:
        raise ValueError(f"Template tidak dikenal: {name}")
    items, w, h = dg.build(**kwargs)
    return {
        "type": "Shape",
        "items": items,
        "width": w,
        "height": h,
        "background": list(PALETTE["bg"]),
        "radius": 20,
        "anim": "scale_in",
    }
