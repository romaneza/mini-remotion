"""Contoh semua fitur baru: gradient, transisi, kamera, anim, cue SFX, chunked render.

python cli.py render demo_features.py --out demo_features.mp4 --chunk-sec 3 \
    --bgm calm --sfx "click@0.2"
"""
from engine import Composition, Sequence, VStack, Stack, Text, Badge

comp = Composition(
    width=1080, height=1920, fps=30,
    bg_gradient=((12, 14, 32), (48, 20, 12)),
    bg_grain=4, bg_vignette=0.45,
    camera={"zoom": (1.0, 1.08), "pan": ((0, 0), (0, -30))},
)

comp.add_sequence(Sequence(
    0.0, 3.0,
    VStack(children=[
        Badge("CONTOH", bg_color=(255, 107, 0)),
        Text("Tiga scene,\ntiga transisi", size=84, max_width=900, anim="zoom_in"),
        Text("gradient + grain + kamera", size=40, anim="slide_up", delay_sec=0.3),
    ], gap=36),
    cues=[("whoosh", 0.1)],
))

comp.add_sequence(Sequence(
    3.0, 3.0,
    VStack(children=[
        Badge("IRIS", bg_color=(0, 140, 255)),
        Text("Transisi iris", size=84, anim="pop"),
    ], gap=36),
    transition="iris", transition_sec=0.7,
    cues=[("iris", 0.05)],
))

comp.add_sequence(Sequence(
    6.0, 2.0,
    Stack(children=[
        Text("Tumpang tindih", size=96, color=(255, 255, 255), anim="none", z=0),
        Badge("z = 1", bg_color=(255, 107, 0), anim="pop", delay_sec=0.4,
              z=1, offset=(0, -110)),
    ]),
    transition="wipe_left", transition_sec=0.5,
    cues=[("shutter", 0.0)],
))
