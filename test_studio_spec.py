"""Uji codec spec: Composition -> dict -> Composition harus identik piksel.

Jalankan: .venv/bin/python test_studio_spec.py
"""
import importlib.util
import sys
from pathlib import Path

from studio.build import build_composition, composition_to_dict, cues_from_text, cues_to_text
from studio.project import example_project, load_project, save_project, new_project
from studio.spec import component_from_dict, component_to_dict


def _load_module(path: str):
    spec = importlib.util.spec_from_file_location("_scene_mod", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).parent))
    spec.loader.exec_module(mod)
    return mod


def frames_equal(comp_a, comp_b, frames) -> list[int]:
    bad = []
    for f in frames:
        if comp_a.render_frame(f) != comp_b.render_frame(f):
            bad.append(f)
    return bad


def test_roundtrip_demo_features():
    mod = _load_module("demo_features.py")
    orig = mod.comp
    data = composition_to_dict(orig)
    rebuilt = build_composition(data)
    n = int(orig.total_duration * orig.fps)
    frames = sorted({0, n // 4, n // 2, max(0, n - 2)})
    bad = frames_equal(orig, rebuilt, frames)
    assert not bad, f"frame berbeda setelah round-trip: {bad}"
    # round-trip kedua (dict -> comp -> dict) harus stabil
    assert composition_to_dict(rebuilt) == data, "dict tidak stabil pada round-trip kedua"
    print(f"  ok demo_features: {len(orig.sequences)} scene, {n} frame, dicoba {frames}")


def test_component_kinds(tmp_img="._studio_test_img.png"):
    from PIL import Image
    from studio.schema import SCHEMA, default_component
    Image.new("RGB", (64, 48), (120, 80, 40)).save(tmp_img)
    for ctype in SCHEMA:
        d = default_component(ctype)
        if ctype == "ImageBox":
            d["image_path"] = str(Path(tmp_img).resolve())
        obj = component_from_dict(d)
        back = component_to_dict(obj)
        assert back == d, f"{ctype} tidak round-trip:\n{d}\n{back}"
    Path(tmp_img).unlink(missing_ok=True)
    print(f"  ok semua {len(SCHEMA)} tipe komponen round-trip")


def test_cues_codec():
    assert cues_from_text("whoosh@0.1\nclick@3.2") == [["whoosh", 0.1], ["click", 3.2]]
    assert cues_from_text("iris@0.05, shutter@0") == [["iris", 0.05], ["shutter", 0.0]]
    assert cues_to_text([["whoosh", 0.1]]) == "whoosh@0.1"
    print("  ok codec cue SFX")


def test_project_io(tmp="._studio_test_proj.json"):
    proj = example_project()
    save_project(tmp, proj)
    back = load_project(tmp)
    comp = build_composition(back)
    assert comp.total_duration > 0
    # field asing / hilang tetap aman
    partial = {"sequences": [{"root": {"type": "Badge", "label": "X"}}]}
    from studio.project import DEFAULT_PROJECT, _merge_defaults
    merged = _merge_defaults(partial, DEFAULT_PROJECT)
    build_composition(merged)
    Path(tmp).unlink(missing_ok=True)
    print("  ok simpan/muat proyek + toleransi field hilang")


def test_flat_converters():
    from studio.build import (
        audio_from_flat,
        audio_to_flat,
        composition_from_flat,
        composition_to_flat,
    )
    from studio.project import DEFAULT_PROJECT
    comp = dict(DEFAULT_PROJECT["composition"])
    comp.update({"bg_gradient": [[1, 2, 3], [4, 5, 6]], "bg_grain": 5,
                 "camera": {"zoom": [1.0, 1.2], "pan": [[0, 0], [10, -20]],
                            "anchor": [0.5, 0.5]}})
    back = composition_from_flat(composition_to_flat(comp))
    assert back["bg_gradient"] == [[1, 2, 3], [4, 5, 6]], back
    assert back["camera"]["zoom"] == [1.0, 1.2]
    assert back["camera"]["pan"] == [[0, 0], [10, -20]]

    audio = {"voiceover": "vo.mp3", "bgm": "calm", "bgm_file": None,
             "bgm_volume": 0.4, "sfx": [["whoosh", 0.5], ["click", 2.0]]}
    back = audio_from_flat(audio_to_flat(audio))
    assert back == audio, back
    print("  ok konversi bentuk datar (komposisi & audio)")


def test_minimal_components(tmp_img="._studio_test_img2.png"):
    """JSON minimal (tanpa field wajib) harus tetap bisa dibangun — sesuai janji
    dokumen 'field boleh dihilangkan'. Ini regresi untuk error
    "Badge.__init__() missing 1 required positional argument: 'label'".
    """
    from PIL import Image
    from studio.schema import SCHEMA

    Image.new("RGB", (40, 30), (30, 90, 160)).save(tmp_img)
    minimal = {
        "Text": {"type": "Text"},
        "Badge": {"type": "Badge"},
        "VStack": {"type": "VStack"},
        "Stack": {"type": "Stack"},
        "CaptionHighlight": {"type": "CaptionHighlight"},
        "ImageBox": {"type": "ImageBox", "image_path": str(Path(tmp_img).resolve())},
    }
    for ctype, d in minimal.items():
        obj = component_from_dict(d)
        back = component_to_dict(obj)
        assert set(back) == {f.name for f in SCHEMA[ctype]} | {"type"}, ctype
    # ImageBox tanpa gambar -> pesan jelas, bukan TypeError
    try:
        component_from_dict({"type": "ImageBox"})
        raised = None
    except Exception as e:
        raised = e
    assert raised is not None and "image_path" in str(raised), raised
    Path(tmp_img).unlink(missing_ok=True)
    print(f"  ok {len(minimal)} komponen dari JSON minimal + pesan ImageBox jelas")


def test_foreign_dialect(tmp_img="._studio_test_img3.png"):
    """JSON dari dialek lain (mis. tulisan AI lain) tetap terbaca:
    alias dipetakan, field asing dilaporkan, gambar hilang -> placeholder.
    Regresi untuk proyek 'Konten 5-TRP/project_foto_instan.json'.
    """
    from PIL import Image
    from studio.build import placeholder_image

    Image.new("RGB", (50, 40), (10, 60, 110)).save(tmp_img)
    warns = []

    assert component_from_dict({"type": "Badge", "text": "HALO"},
                               warn=warns.append).label == "HALO"
    assert component_from_dict({"type": "Text", "font_size": 72},
                               warn=warns.append).size == 72
    box = component_from_dict({"type": "ImageBox", "src": tmp_img,
                               "border_radius": 40}, warn=warns.append)
    assert box.radius == 40

    # gambar tidak ada -> placeholder, path asli tetap tercatat
    ph = component_from_dict({"type": "ImageBox", "src": "tidak/ada.png"},
                             warn=warns.append, placeholder=placeholder_image)
    assert ph._source_path == "tidak/ada.png"
    assert Path(placeholder_image(200, 100, "x.png")).exists()

    # tanpa placeholder -> error jelas yang menyebut image_path
    try:
        component_from_dict({"type": "ImageBox"})
        raised = None
    except Exception as e:
        raised = e
    assert raised is not None and "image_path" in str(raised)

    assert any("dibaca sebagai" in w for w in warns), warns
    Path(tmp_img).unlink(missing_ok=True)
    print("  ok dialek lain: alias dipetakan + placeholder + peringatan")


def test_gallery_templates():
    """Semua template galeri harus menghasilkan Shape yang bisa dirender."""
    from engine import Shape
    from studio.diagrams import DIAGRAMS, build_shape

    assert len(DIAGRAMS) >= 10, len(DIAGRAMS)
    for dg in DIAGRAMS:
        spec = build_shape(dg.name)
        assert spec["type"] == "Shape"
        assert spec["items"], f"{dg.name} tidak menghasilkan bentuk"
        sh = Shape(items=spec["items"], width=spec["width"],
                   height=spec["height"], background=tuple(spec["background"]),
                   radius=spec["radius"])
        tile = sh.draw_tile(0, 30)
        assert tile.size == (spec["width"], spec["height"]), dg.name
        # round-trip lewat codec
        back = component_to_dict(component_from_dict(spec))
        assert back["items"] == spec["items"], dg.name
    print(f"  ok {len(DIAGRAMS)} template galeri: render + round-trip")


def test_items_coercion():
    """Field 'items' menerima list maupun string JSON (regresi: dulu ValueError)."""
    from studio.schema import ITEMS
    from studio.spec import _coerce

    assert _coerce(ITEMS, []) == []
    assert _coerce(ITEMS, "") == []
    assert _coerce(ITEMS, '[{"kind":"rect"}]') == [{"kind": "rect"}]
    for bad in ('{"kind":"rect"}', '[1,2]', 'bukan json'):
        try:
            _coerce(ITEMS, bad)
        except ValueError:
            continue
        raise AssertionError(f"harusnya ValueError untuk {bad!r}")
    print("  ok field items: list/JSON valid, input salah ditolak rapi")


def test_shape_editor_writes_items():
    """ShapeEditor menulis perubahan ke list items (tanpa Tk window)."""
    from studio.shape_editor import _new_item, _parse_box, _parse_pair

    item = _new_item("rect")
    assert item["kind"] == "rect" and len(item["xy"]) == 4
    assert _parse_box("1, 2, 3, 4") == [1, 2, 3, 4]
    assert _parse_pair("10,20") == [10, 20]
    for bad in ("1,2,3", "", "a,b"):
        try:
            _parse_box(bad)
        except ValueError:
            continue
        raise AssertionError(f"harusnya ValueError untuk {bad!r}")
    print("  ok ShapeEditor: bentuk baru & parser koordinat aman")


def test_title_preserved():
    """Buka Pengaturan Proyek lalu Terapkan tidak boleh menghapus metadata."""
    from studio.build import composition_from_flat, composition_to_flat

    spec = {"width": 1080, "height": 1920, "fps": 30,
            "title": "Judul Penting", "duration_sec": 88.0,
            "bg_color": [18, 20, 26]}
    back = composition_from_flat(composition_to_flat(spec), spec)
    assert back["title"] == "Judul Penting"
    assert back["duration_sec"] == 88.0
    print("  ok metadata (title/duration_sec) selamat setelah Terapkan")


def test_caption_aliases():
    """Warna caption dari dialek lain dipetakan, bukan dibuang."""
    obj = component_from_dict({
        "type": "CaptionHighlight", "text": "Halo dunia",
        "color": [226, 232, 240], "highlight_color": [255, 184, 77],
    })
    assert obj.base_color == (226, 232, 240)
    assert obj.highlight_bg == (255, 184, 77)
    print("  ok warna caption dari dialek lain dipetakan")


def test_readcheck():
    """Readcheck: teks yang terlalu singkat harus ditandai, yang cukup lulus."""
    from engine.readcheck import _read_seconds, readcheck
    from studio.build import build_composition
    from studio.project import new_project

    # aturan waktu baca
    assert _read_seconds("x" * 60) > _read_seconds("x" * 10)
    assert _read_seconds("Hi") >= 1.5           # minimum
    assert _read_seconds("日本語") > _read_seconds("abc")  # CJK lebih lambat

    # teks pendek dalam scene sangat singkat -> gagal
    p = new_project()
    seq = p["sequences"][0]
    seq["duration_sec"] = 0.6
    seq["root"]["children"] = [{
        "type": "Text", "text": "Teks yang jauh terlalu panjang untuk setengah detik",
        "size": 40, "anim": "none",
    }]
    r = readcheck(build_composition(p), verbose=False)
    assert not r["ok"] and r["failed"], r

    # teks pendek dengan durasi cukup -> lulus
    seq["duration_sec"] = 6.0
    seq["root"]["children"][0]["text"] = "Singkat"
    r2 = readcheck(build_composition(p), verbose=False)
    assert r2["ok"], r2["failed"]
    print("  ok readcheck: gagal untuk teks kepanjangan, lulus saat cukup")


def test_silence_spans():
    """Jeda dramatis per scene -> rentang global, dan gate audio menutup tepat."""
    from engine.mix import _silence_gate
    from studio.build import build_composition, silence_from_text, silence_to_text
    from studio.project import example_project

    assert silence_from_text("2.0-2.6") == [[2.0, 2.6]]
    assert silence_to_text([[2.0, 2.6]]) == "2-2.6"
    for bad in ("abc", "3-1", "2.0"):
        try:
            silence_from_text(bad)
        except ValueError:
            continue
        raise AssertionError(f"harusnya ValueError: {bad!r}")

    p = example_project()
    p["sequences"][1]["silence"] = [[2.0, 2.6]]     # scene 2 mulai 3.0s
    comp = build_composition(p)
    spans = comp.sequences[1].all_silence()
    assert spans == [(5.0, 5.6)], spans

    import numpy as np
    sr = 44100
    g = _silence_gate(int(8 * sr), 8.0, [(5.0, 5.6)])
    assert float(g[int(5.3 * sr)]) < 0.01      # di dalam jeda: hening
    assert float(g[int(3.0 * sr)]) > 0.99      # di luar: penuh
    assert float(g[int(5.62 * sr)]) < 0.5      # tepat setelah t1: masih rampa
    assert float(g[int(5.75 * sr)]) > 0.99     # setelah rampa 0.12s: pulih
    print("  ok jeda dramatis: parser, rentang global, gate audio")


def test_autosfx():
    """SFX otomatis diturunkan dari timeline dan tidak pernah di luar durasi."""
    from engine.autosfx import auto_cues, to_spec
    from studio.build import build_composition
    from studio.project import example_project

    comp = build_composition(example_project())
    cues = auto_cues(comp, enter=True, badge=True, outro=True)
    assert cues, "harus ada cue"
    total = comp.total_duration
    for name, t in cues:
        assert 0 <= t <= total, f"cue {name}@{t} di luar durasi {total}"
    spec = to_spec(cues)
    assert "@" in spec and "," in spec
    # scene dengan transisi "cut" tidak menghasilkan cue masuk
    cuts = [c for c in cues if abs(c[1] - comp.sequences[0].start_sec) < 0.1]
    assert all(c[0] != "whoosh" for c in cuts), cuts
    print(f"  ok autosfx: {len(cues)} cue, semua di dalam durasi")


def test_poster_frame():
    """Poster memilih frame yang punya teks penuh, bukan frame kosong."""
    from engine.poster import best_frame, save_poster
    from studio.build import build_composition
    from studio.project import example_project

    comp = build_composition(example_project())
    f = best_frame(comp)
    assert 0 <= f < int(comp.total_duration * comp.fps), f
    path = "._studio_test_poster.jpg"
    save_poster(comp, path, at_sec=f / comp.fps, max_side=200)
    from pathlib import Path
    assert Path(path).exists() and Path(path).stat().st_size > 500
    Path(path).unlink(missing_ok=True)
    print(f"  ok poster: frame {f} dipilih dan tersimpan")


def test_style_file(tmp="._studio_test_style.md"):
    """STYLE.md -> palet/tipografi terpakai; round-trip teks stabil."""
    from pathlib import Path
    from engine.style import apply_style, parse_style, style_markdown
    from studio.project import example_project

    text = """---
name: Uji
palette:
  bg: [243, 240, 234]
  ink: [37, 40, 45]
  accent: "#e8472a"
typography:
  size_title: 66
  bold: false
---
# Aturan
Satu aksen per adegan.
"""
    Path(tmp).write_text(text, encoding="utf-8")
    st = parse_style(text)
    assert st["name"] == "Uji"
    assert st["palette"]["bg"] == [243, 240, 234]
    assert st["palette"]["accent"] == [232, 71, 42]      # dari hex
    assert st["typography"]["size_title"] == 66
    assert "Satu aksen" in st["rules"]

    p = example_project()
    apply_style(p, st, force=True)
    assert p["composition"]["bg_color"] == [243, 240, 234]
    node = p["sequences"][0]["root"]["children"][1]
    assert node["color"] == [37, 40, 45]
    assert node["size"] == 66

    assert parse_style(style_markdown(st))["palette"]["accent"] == [232, 71, 42]
    Path(tmp).unlink(missing_ok=True)
    print("  ok STYLE.md: palet+tipografi diterapkan & round-trip")


def test_new_project():
    comp = build_composition(new_project())
    assert comp.render_frame(0)
    print("  ok proyek baru bisa dirender")


if __name__ == "__main__":
    tests = [
        test_component_kinds,
        test_minimal_components,
        test_foreign_dialect,
        test_gallery_templates,
        test_items_coercion,
        test_shape_editor_writes_items,
        test_title_preserved,
        test_caption_aliases,
        test_readcheck,
        test_silence_spans,
        test_autosfx,
        test_poster_frame,
        test_style_file,
        test_cues_codec,
        test_roundtrip_demo_features,
        test_flat_converters,
        test_project_io,
        test_new_project,
    ]
    failed = 0
    for t in tests:
        print(f"[{t.__name__}]")
        try:
            t()
        except Exception as e:
            failed += 1
            print(f"  GAGAL: {type(e).__name__}: {e}")
    print("\nSELESAI" if not failed else f"\n{failed} UJI GAGAL")
    sys.exit(1 if failed else 0)
