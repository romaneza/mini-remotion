"""Codec dua arah: komponen engine <-> dict JSON.

JSON tidak punya tuple, jadi:
    warna (r,g,b)  -> [r,g,b]
    padding/offset (a,b) -> [a,b]
    camera nested tuple -> list

Aturan: serialisasi membaca atribut objek (lihat Field.attr), deserialisasi
memanggil constructor dengan parameter yang sudah dikoersi.
"""
from engine import Badge, CaptionHighlight, ImageBox, Shape, Stack, Text, VStack

from .schema import (
    BOOL,
    CHILDREN,
    COLOR,
    COLOROPT,
    ENUM,
    FLOAT,
    INT,
    INTOPT,
    ITEMS,
    PAIR,
    PATH,
    SCHEMA,
    STR,
    TEXT,
    WORDS,
    Field,
)

# Registry tipe -> kelas. Nama tipe = nama kelas (dipakai sebagai "type" di JSON).
COMPONENTS = {
    "Text": Text,
    "Badge": Badge,
    "ImageBox": ImageBox,
    "CaptionHighlight": CaptionHighlight,
    "Shape": Shape,
    "VStack": VStack,
    "Stack": Stack,
}

# Nama field pada dialek JSON lain (mis. tulisan AI lain) -> nama field Studio.
# nil = dikenal tapi tidak bisa dipetakan otomatis (diberi peringatan).
ALIASES: dict[str, dict[str, str | None]] = {
    "Badge": {"text": "label"},
    "Text": {"font_size": "size", "font": None, "font_weight": None},
    "ImageBox": {"src": "image_path", "border_radius": "radius"},
    "CaptionHighlight": {
        "text": None,              # kalimat -> dipecah di build.py
        "color": "base_color",
        "highlight_color": "highlight_bg",
        "highlight_words": None,   # daftar kata tetap; engine menyorot per waktu
    },
    "Shape": {},
}


# --- helper konversi ------------------------------------------------------

def to_color(v) -> tuple[int, int, int]:
    return (int(v[0]), int(v[1]), int(v[2]))


def to_pair(v) -> tuple[int, int]:
    return (int(v[0]), int(v[1]))


def _coerce(kind: str, raw, warn=None, placeholder=None):
    if kind == COLOR:
        return to_color(raw)
    if kind == COLOROPT:
        return None if raw is None else to_color(raw)
    if kind == PAIR:
        return to_pair(raw)
    if kind == INT:
        return int(raw)
    if kind == INTOPT:
        return None if raw is None or raw == "" else int(raw)
    if kind == FLOAT:
        return float(raw)
    if kind == BOOL:
        return bool(raw)
    if kind == CHILDREN:
        return [component_from_dict(c, warn=warn, placeholder=placeholder)
                for c in (raw or [])]
    if kind == WORDS:
        out = []
        for w in raw or []:
            out.append({
                "word": str(w.get("word", "")),
                "start": float(w.get("start", 0.0)),
                "end": float(w.get("end", 0.0)),
            })
        return out
    if kind == ITEMS:
        # Boleh list, atau string JSON (mis. ditempel manual / dari file lama).
        if isinstance(raw, str):
            s = raw.strip()
            if not s:
                return []
            import json as _json
            try:
                data = _json.loads(s)
            except ValueError as e:
                raise ValueError(f"JSON bentuk tidak valid: {e}") from None
        else:
            data = raw or []
        if not isinstance(data, list):
            raise ValueError("'items' harus berupa daftar bentuk")
        out = []
        for it in data:
            if not isinstance(it, dict):
                raise ValueError(f"Setiap bentuk harus objek, dapat: {type(it).__name__}")
            out.append(dict(it))
        return out
    if kind in (STR, TEXT, ENUM, PATH):
        return raw
    raise ValueError(f"kind tidak dikenal: {kind}")


def _getattr_path(obj, path):
    """Ambil atribut, dukung jalur bertitik mis. 'font.size'."""
    cur = obj
    for part in str(path).split("."):
        cur = getattr(cur, part)
    return cur


def _read(obj, f: Field):
    """Baca nilai dari objek sesuai Field.

    Kalau atributnya tidak ada (mis. parameter yang tidak disimpan engine seperti
    ImageBox.image_path, atau size pada Badge), pakai default field — supaya
    serialisasi tidak pernah crash karena satu field yang hilang.
    """
    try:
        return _read_strict(obj, f)
    except AttributeError:
        return f.default if not isinstance(f.default, list) else list(f.default)


def _read_strict(obj, f: Field):
    attr = f.attr or f.name
    if f.kind == CHILDREN:
        return [component_to_dict(c) for c in _getattr_path(obj, attr)]
    if f.kind == WORDS:
        return [dict(w) for w in _getattr_path(obj, attr)]
    if f.kind == ITEMS:
        return [dict(i) for i in _getattr_path(obj, attr)]
    if f.kind == PAIR:
        if isinstance(attr, tuple):
            return [int(_getattr_path(obj, attr[0])), int(_getattr_path(obj, attr[1]))]
        v = _getattr_path(obj, attr)
        return [int(v[0]), int(v[1])]
    if f.kind == COLOR:
        return list(_getattr_path(obj, attr))
    if f.kind == COLOROPT:
        v = _getattr_path(obj, attr)
        return None if v is None else list(v)
    return _getattr_path(obj, attr)


# --- API publik -----------------------------------------------------------

def component_to_dict(obj) -> dict:
    """Komponen engine -> dict JSON."""
    ctype = type(obj).__name__
    if ctype not in SCHEMA:
        raise ValueError(
            f"Komponen '{ctype}' tidak didukung spec JSON. "
            f"Tipe yang didukung: {', '.join(sorted(SCHEMA))}"
        )
    out: dict = {"type": ctype}
    for f in SCHEMA[ctype]:
        out[f.name] = _read(obj, f)
    return out


def _check_image_path(path):
    """Pesan yang jelas kalau ImageBox tidak punya file gambar yang benar."""
    p = str(path or "").strip()
    if not p:
        return "ImageBox tanpa 'image_path'"
    from pathlib import Path
    if not Path(p).exists():
        return f"gambar tidak ditemukan: {p}"
    return None


def _normalize_keys(ctype: str, d: dict, warn) -> dict:
    """Petakan alias dialek lain -> nama field Studio, dan laporkan field asing."""
    aliases = ALIASES.get(ctype, {})
    known = {f.name for f in SCHEMA[ctype]}
    out: dict = {}
    for k, v in d.items():
        if k == "type":
            continue
        target = aliases.get(k, k)
        if target is None:
            # Alias khusus yang ditangani di tempat lain (bukan dibuang):
            # CaptionHighlight.text -> dipecah jadi `words` oleh build.py
            if ctype == "CaptionHighlight" and k == "text":
                continue
            if warn:
                warn(f"{ctype}: field '{k}' tidak bisa dipetakan otomatis "
                     f"(nilainya diabaikan)")
            continue
        if target not in known:
            if warn:
                warn(f"{ctype}: field '{k}' tidak dikenal, diabaikan")
            continue
        if target != k and warn:
            warn(f"{ctype}: '{k}' dibaca sebagai '{target}'")
        out[target] = v
    return out


def component_from_dict(d: dict, *, warn=None, placeholder=None):
    """Dict JSON -> komponen engine.

    - Field yang dihilangkan diisi default schema, jadi JSON boleh minimal
      ({"type": "Badge"}) — termasuk parameter wajib seperti Text.text,
      Badge.label, ImageBox.image_path.
    - Alias dialek lain dipetakan (lihat ALIASES); field asing dilaporkan lewat `warn`
      supaya isi tidak pernah hilang diam-diam.
    - Gambar yang tidak ada: kalau `placeholder` diberi, dipakai sebagai pengganti;
      kalau tidak, muncul error dengan pesan jelas.
    """
    if not isinstance(d, dict) or "type" not in d:
        raise ValueError(f"Spec komponen tidak valid: {d!r}")
    ctype = d["type"]
    if ctype not in COMPONENTS:
        raise ValueError(
            f"Tipe komponen tidak dikenal: {ctype!r}. "
            f"Tersedia: {', '.join(sorted(COMPONENTS))}"
        )
    fields = {f.name: f for f in SCHEMA[ctype]}
    given = _normalize_keys(ctype, d, warn)

    merged = {
        f.name: (list(f.default) if isinstance(f.default, list) else f.default)
        for f in SCHEMA[ctype]
    }
    merged.update(given)

    if ctype == "ImageBox":
        problem = _check_image_path(merged.get("image_path"))
        if problem:
            if placeholder is None:
                raise ValueError(
                    f"Komponen ImageBox butuh field 'image_path' berisi path file gambar.\n"
                    f"({problem})\n"
                    f"Isi lewat form Studio (tombol '...' di sebelah field File gambar).")
            merged["image_path"] = placeholder(
                int(merged.get("width") or 860),
                int(merged.get("height") or 540),
                str(merged.get("image_path") or ""),
            )
            if warn:
                warn(f"ImageBox: {problem} -> dipakai gambar placeholder")

    kwargs = {
        name: _coerce(fields[name].kind, val, warn=warn, placeholder=placeholder)
        for name, val in merged.items()
    }
    obj = COMPONENTS[ctype](**kwargs)
    if ctype == "ImageBox":
        obj._source_path = str(d.get("image_path") or d.get("src") or "")
    return obj
