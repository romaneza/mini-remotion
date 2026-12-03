"""Style: kontrak visual berbasis file (STYLE.md) — palet, tipografi, aturan.

Mengikuti pendekatan Lemo-Opuscar: satu berkas STYLE.md berisi YAML frontmatter
(palet & tipografi) + prosa aturan. Agent membacanya supaya konsisten, dan
`apply_style()` menurunkan warna/tipografi ke seluruh komposisi.

Contoh STYLE.md:
    ---
    name: Kertas Teknis
    palette:
      bg: [243, 240, 234]
      ink: [37, 40, 45]
      muted: [140, 134, 125]
      accent: [232, 71, 42]
      power: [230, 185, 79]     # kuning = energi
      trans: [121, 176, 159]    # hijau = transmisi
      reg: [138, 151, 212]      # ungu = penangkap
    typography:
      size_title: 66
      size_body: 30
      size_caption: 42
      bold: true
      align: center
    ---
    ## Aturan
    - Satu aksen kuat per adegan.
    - Judul maksimal 6 kata.
"""
import re
from pathlib import Path

try:  # PyYAML sudah ada di .venv
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


DEFAULT_STYLE = {
    "name": "Default",
    "palette": {
        "bg": [18, 18, 22],
        "ink": [245, 245, 247],
        "muted": [170, 170, 180],
        "accent": [255, 107, 0],
        "power": [230, 185, 79],
        "trans": [121, 176, 159],
        "reg": [138, 151, 212],
    },
    "typography": {
        "size_title": 56, "size_body": 38, "size_caption": 52,
        "bold": True, "align": "center",
    },
}


def _color(v):
    if isinstance(v, str):
        s = v.strip().lstrip("#")
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        if len(s) == 6:
            return [int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)]
        raise ValueError(f"warna tidak dikenal: {v!r}")
    if isinstance(v, (list, tuple)) and len(v) >= 3:
        return [int(v[0]), int(v[1]), int(v[2])]
    raise ValueError(f"warna tidak dikenal: {v!r}")


def parse_style(text: str) -> dict:
    """Parse isi STYLE.md -> dict {name, palette, typography, rules}."""
    text = str(text or "")
    meta: dict = {}
    rules = ""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if m:
        front, rules = m.group(1), m.group(2)
        if yaml is not None:
            meta = yaml.safe_load(front) or {}
        else:  # fallback minimal kalau PyYAML tidak ada
            meta = _parse_simple_yaml(front)
    else:
        rules = text

    style = {
        "name": meta.get("name") or DEFAULT_STYLE["name"],
        "palette": dict(DEFAULT_STYLE["palette"]),
        "typography": dict(DEFAULT_STYLE["typography"]),
        "rules": rules.strip(),
    }
    for k, v in (meta.get("palette") or {}).items():
        try:
            style["palette"][str(k)] = _color(v)
        except ValueError:
            continue
    for k, v in (meta.get("typography") or {}).items():
        if str(k) in style["typography"]:
            style["typography"][str(k)] = v
    return style


def _parse_simple_yaml(text: str) -> dict:
    """Parser YAML mini untuk blok `palette:`/`typography:` sederhana."""
    out: dict = {}
    cur = None
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if not line.startswith(" ") and line.rstrip().endswith(":"):
            cur = line.strip()[:-1]
            out[cur] = {}
            continue
        if ":" in line and cur:
            k, v = line.split(":", 1)
            v = v.split("#")[0].strip()
            if v.startswith("[") and v.endswith("]"):
                out[cur][k.strip()] = [p.strip() for p in v[1:-1].split(",")]
            elif v.lower() in ("true", "false"):
                out[cur][k.strip()] = v.lower() == "true"
            else:
                try:
                    out[cur][k.strip()] = int(v)
                except ValueError:
                    try:
                        out[cur][k.strip()] = float(v)
                    except ValueError:
                        out[cur][k.strip()] = v.strip('"\'')
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def load_style(path: str) -> dict:
    return parse_style(Path(path).read_text(encoding="utf-8"))


def apply_style(project: dict, style: dict, *, force: bool = False) -> dict:
    """Terapkan palet & tipografi style ke spec proyek (dict), lalu kembalikan.

    `force=False`: hanya mengisi komponen yang belum punya warna/ukuran eksplisit
    (default). `force=True`: timpa semua (untuk mengganti tema menyeluruh).
    """
    pal = style.get("palette", {})
    typ = style.get("typography", {})
    root_bg = pal.get("bg")
    if root_bg:
        comp = project.setdefault("composition", {})
        if force or not comp.get("bg_color"):
            comp["bg_color"] = list(root_bg)
        if force:
            comp["bg_gradient"] = None

    def walk(node: dict):
        t = node.get("type")
        if t == "Text":
            if force or "color" not in node:
                node["color"] = list(pal.get("ink", [245, 245, 247]))
            if force or "size" not in node:
                node["size"] = typ.get("size_title", 56)
            if force:
                node["bold"] = typ.get("bold", True)
                node["align"] = typ.get("align", "center")
        elif t == "Badge":
            if force or "bg_color" not in node:
                node["bg_color"] = list(pal.get("accent", [255, 107, 0]))
            if force or "text_color" not in node:
                node["text_color"] = list(pal.get("bg", [18, 18, 22]))
        elif t == "CaptionHighlight":
            if force or "base_color" not in node:
                node["base_color"] = list(pal.get("ink", [245, 245, 247]))
            if force or "highlight_bg" not in node:
                node["highlight_bg"] = list(pal.get("accent", [255, 107, 0]))
            if force or "size" not in node:
                node["size"] = typ.get("size_caption", 52)
        elif t == "Shape":
            if force and "background" in node:
                node["background"] = list(pal.get("bg", [18, 20, 26]))
            for item in node.get("items") or []:
                if force:
                    if item.get("fill") in (None, [18, 20, 26]):
                        item["fill"] = list(pal.get("bg", [18, 20, 26]))
        for c in node.get("children") or []:
            walk(c)

    for seq in project.get("sequences", []) or []:
        if "root" in seq:
            walk(seq["root"])
    return project


def style_markdown(style: dict) -> str:
    """Sebaliknya: dict style -> teks STYLE.md (untuk menyimpan tema dari GUI)."""
    pal = style.get("palette", {})
    typ = style.get("typography", {})
    lines = ["---", f"name: {style.get('name', 'Default')}", "palette:"]
    for k in ("bg", "ink", "muted", "accent", "power", "trans", "reg"):
        if k in pal:
            lines.append(f"  {k}: [{pal[k][0]}, {pal[k][1]}, {pal[k][2]}]")
    lines.append("typography:")
    for k in ("size_title", "size_body", "size_caption"):
        if k in typ:
            lines.append(f"  {k}: {typ[k]}")
    lines.append(f"  bold: {str(bool(typ.get('bold', True))).lower()}")
    lines.append(f"  align: {typ.get('align', 'center')}")
    lines.append("---")
    rules = style.get("rules") or ""
    return "\n".join(lines) + "\n" + (rules + "\n" if rules else "")
