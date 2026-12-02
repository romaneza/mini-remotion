"""Self-check fitur baru: transform, transisi, background, auto-shrink, cue, QC layout."""
import os
import tempfile

from PIL import Image

from engine import (
    Composition, Sequence, VStack, Stack, Text, Badge, CaptionHighlight,
    anim_state, ANIMS, TRANSITIONS, gradient, vignette, grain, qc_layout,
)
from engine.transform import composite
from engine.transition import blend


def test_anims():
    for name in ANIMS:
        st = anim_state(name, local_frame=0, fps=30)
        assert set(st) == {"dx", "dy", "scale", "rotate", "alpha", "reveal"}, name
        assert st["alpha"] <= 1.0 and st["alpha"] >= 0.0, name
    st = anim_state("slide_left", local_frame=0, fps=30, distance=100)
    assert abs(st["dx"] - 100) < 1e-6
    st = anim_state("slide_left", local_frame=30, fps=30, distance=100)
    assert abs(st["dx"]) < 1e-6
    try:
        anim_state("ngawur", 0, 30)
    except ValueError:
        pass
    else:
        raise AssertionError("anim tak dikenal harus error")


def test_composite():
    canvas = Image.new("RGB", (200, 200), (0, 0, 0))
    tile = Image.new("RGBA", (50, 50), (255, 0, 0, 255))
    box = composite(canvas, tile, 75, 75, {"scale": 2.0, "rotate": 15, "alpha": 1.0})
    assert box[2] > 50 and box[3] > 50
    assert canvas.getpixel((100, 100))[0] > 100
    canvas2 = Image.new("RGB", (200, 200), (0, 0, 0))
    composite(canvas2, tile, 75, 75, {"alpha": 0.0})
    assert canvas2.getpixel((100, 100)) == (0, 0, 0)
    canvas3 = Image.new("RGB", (200, 200), (0, 0, 0))
    composite(canvas3, tile, 75, 75, {"reveal": ("left", 0.5)})
    assert canvas3.getpixel((80, 100))[0] > 100
    assert canvas3.getpixel((120, 100))[0] == 0


def test_transitions():
    for kind in TRANSITIONS:
        base = Image.new("RGB", (120, 200), (0, 0, 0))
        layer = Image.new("RGBA", (120, 200), (255, 255, 255, 255))
        out = blend(base, layer, kind, 0.5)
        assert out.size == (120, 200), kind
    base = Image.new("RGB", (120, 200), (0, 0, 0))
    layer = Image.new("RGBA", (120, 200), (255, 255, 255, 255))
    out = blend(base, layer, "wipe_left", 0.5)
    assert out.getpixel((10, 100))[0] == 255
    assert out.getpixel((110, 100))[0] == 0


def test_background():
    img = gradient((100, 200), (0, 0, 0), (255, 255, 255))
    assert img.size == (100, 200)
    assert img.getpixel((50, 0))[0] < 20 and img.getpixel((50, 199))[0] > 235
    assert vignette(img, 0.6).size == img.size
    g1 = grain(img, 20, seed=3)
    g2 = grain(img, 20, seed=3)
    assert list(g1.getdata()) == list(g2.getdata()), "grain harus deterministik"


def test_text_shrink():
    t = Text("Kata yang sangat panjang sekali sampai tidak muat di layar sempit",
             size=90, max_width=300, max_height=120, min_size=20)
    tile = t.draw_tile(0, 30)
    assert tile.size[1] <= 120, tile.size
    assert tile.size[0] == 300


def test_sequence_cues_and_render():
    comp = Composition(width=270, height=480, fps=30, bg_gradient=((10, 10, 30), (40, 20, 10)))
    comp.add_sequence(Sequence(0, 1.0, VStack([Text("Satu", anim="zoom_in"), Badge("A")])))
    comp.add_sequence(Sequence(1.0, 1.0, VStack([Text("Dua", anim="slide_left")]),
                               transition="iris", transition_sec=0.4,
                               cues=[("whoosh", 0.1), ("click", [0.2, 0.5])]))
    cues = comp.all_cues()
    assert ("whoosh", 1.1) in [(n, round(t, 3)) for n, t in cues]
    assert ("click", 1.5) in [(n, round(t, 3)) for n, t in cues]
    img = comp.render_image(int(1.2 * 30))
    assert img.size == (270, 480)


def test_stack_zorder():
    comp = Composition(width=200, height=200, fps=30, bg_color=(0, 0, 0))
    red = Text("X", size=60, color=(255, 0, 0), anim="none", z=0)
    blue = Text("X", size=60, color=(0, 0, 255), anim="none", z=1)
    comp.add_sequence(Sequence(0, 1, Stack([blue, red])))
    img = comp.render_image(0)
    colors = img.getcolors(maxcolors=100000)
    assert any(c[1][2] > 50 and c[1][0] < 20 for c in colors), "biru (z=1) harus menang"
    assert not any(c[1][0] > 50 and c[1][2] < 20 for c in colors), "merah harus tertutup"


def test_camera():
    comp = Composition(width=200, height=300, fps=30, bg_color=(0, 0, 0),
                       camera={"zoom": (1.0, 2.0), "pan": ((0, 0), (0, 0))})
    comp.add_sequence(Sequence(0, 1, Text("A", anim="none")))
    img = comp.render_image(0)
    assert img.size == (200, 300)


def test_qc_layout_flags():
    comp = Composition(width=200, height=300, fps=30, bg_color=(0, 0, 0))
    comp.add_sequence(Sequence(0, 1, VStack([Text("A", max_width=190, anim="none")])))
    r = qc_layout(comp, safe_box=(0, 0, 200, 100), times=[0.5],
                  out_dir=tempfile.mkdtemp())
    assert r["issues"], "teks di tengah harus dianggap keluar safe area atas"


def test_chunked_export():
    comp = Composition(width=160, height=284, fps=10, bg_color=(20, 20, 20))
    comp.add_sequence(Sequence(0, 0.5, Text("A", size=40, max_width=150, anim="none")))
    comp.add_sequence(Sequence(0.5, 0.5, Text("B", size=40, max_width=150, anim="none")))
    out = os.path.join(tempfile.mkdtemp(), "chunk.mp4")
    comp.export(output_path=out, chunk_sec=0.3)
    assert os.path.exists(out) and os.path.getsize(out) > 1000
    assert not [f for f in os.listdir(os.path.dirname(out)) if ".part" in f]


def test_cached_tile_not_mutated():
    """Regresi: alpha anim tidak boleh melunturkan tile yang di-cache antar frame."""
    comp = Composition(width=200, height=200, fps=30, bg_color=(0, 0, 0))
    comp.add_sequence(Sequence(0, 3, VStack([Badge("X", anim="fade")])))
    counts = []
    for f in (0, 9, 21, 27):
        img = comp.render_image(f)
        counts.append(sum(
            n for n, c in img.getcolors(100000) if c[0] > 200 and c[1] < 200 and c[2] < 100
        ))
    assert counts[0] == 0 and counts[2] > 0, counts
    assert counts[2] == counts[3], f"alpha meluntur: {counts}"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("SEMUA LOLOS")
