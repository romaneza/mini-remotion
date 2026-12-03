import argparse
import importlib.util
import sys
from pathlib import Path
from PIL import Image

from engine.core import Composition, get_audio_duration
from engine.sequence import Sequence
from engine.layout import VStack, Badge, CaptionHighlight
from engine.transcribe import extract_word_timestamps, group_words_into_chunks
from engine.timeline import align_script, caption_chunks, snap_script, to_srt, key_times
from engine.qc import qc_mp4, qc_layout
from engine.mix import mix as mix_audio
import tempfile, os, subprocess, json

def merge_sfx(comp, spec: str | None) -> str | None:
    """Gabung cue SFX yang dideklarasikan di scene dengan --sfx manual."""
    items = [f"{name}@{t:.3f}" for name, t in comp.all_cues()]
    if spec:
        items.append(spec)
    return ",".join(items) if items else None

def load_composition_from_script(script_path: str) -> Composition:
    path = Path(script_path).resolve()
    if not path.exists():
        sys.exit(f"[Error] File tidak ditemukan: {path}")

    spec = importlib.util.spec_from_file_location("user_scene", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(module)

    if not hasattr(module, "comp") or not isinstance(module.comp, Composition):
        sys.exit("[Error] Script harus mendefinisikan variabel global `comp = Composition(...)`")

    return module.comp

def build_final_audio(args, duration: float) -> str | None:
    """Rakit audio final (VO + BGM + SFX) jika ada layer audio sintetis. Return path WAV."""
    if not (args.bgm or args.sfx or args.bgm_file):
        return None
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    mix_audio(
        vo_path=args.audio,
        bgm_mood=args.bgm,
        bgm_path=args.bgm_file,
        bgm_volume=args.bgm_volume,
        sfx_spec=args.sfx,
        duration=duration,
        out_path=tmp.name,
        qc_path=os.path.splitext(args.out)[0] + "_mix_qc.json",
    )
    return tmp.name

def cmd_render(args):
    comp = load_composition_from_script(args.script)
    args.sfx = merge_sfx(comp, args.sfx)
    duration = get_audio_duration(args.audio) if args.audio else comp.total_duration
    audio_for_mux = args.audio
    if args.bgm or args.sfx or args.bgm_file:
        print("Merakit audio (VO + BGM + SFX)...")
        audio_for_mux = build_final_audio(args, duration)
    comp.export(
        output_path=args.out,
        audio_path=audio_for_mux,
        fit_to_audio=bool(args.audio),
        chunk_sec=args.chunk_sec,
    )
    if audio_for_mux and audio_for_mux != args.audio:
        os.unlink(audio_for_mux)

def cmd_preview(args):
    comp = load_composition_from_script(args.script)
    frame_idx = int(args.sec * comp.fps)
    raw_bytes = comp.render_frame(frame_idx)
    img = Image.frombytes("RGB", (comp.width, comp.height), raw_bytes)
    img.save(args.out)
    print(f"Preview detik ke-{args.sec} (frame {frame_idx}) tersimpan -> {args.out}")

def cmd_caption(args):
    words = extract_word_timestamps(
        args.audio,
        model_size=args.model,
        language=args.lang
    )
    total_dur = get_audio_duration(args.audio)

    if args.script:
        script = open(args.script, encoding="utf-8").read()
        word_t, bounds = snap_script(align_script(words, script), script, args.audio)
        chunks = caption_chunks(word_t, script, max_words_per_chunk=args.max_words)
        print("scene bounds:", [s["t0"] for s in bounds["scene"]])
        if args.srt:
            open(args.srt, "w", encoding="utf-8").write(to_srt(chunks))
    else:
        chunks = group_words_into_chunks(words, max_words_per_chunk=args.max_words)

    if chunks:
        chunks[-1]["duration_sec"] = max(
            chunks[-1]["duration_sec"],
            total_dur - chunks[-1]["start_sec"]
        )

    comp = Composition(width=1080, height=1920, fps=30, bg_color=(16, 16, 20))
    for chunk in chunks:
        children = []
        if args.badge:
            children.append(Badge(args.badge, bg_color=(255, 107, 0)))
        children.append(CaptionHighlight(
            words=chunk["words"],
            size=64,
            max_width=880,
            highlight_bg=(255, 107, 0)
        ))
        comp.add_sequence(Sequence(
            start_sec=chunk["start_sec"],
            duration_sec=chunk["duration_sec"],
            fade_out_sec=0.15,
            root=VStack(gap=36, children=children)
        ))

    audio_for_mux = args.audio
    args.sfx = merge_sfx(comp, args.sfx)
    if args.bgm or args.sfx or args.bgm_file:
        print("Merakit audio (VO + BGM + SFX)...")
        audio_for_mux = build_final_audio(args, total_dur)
    comp.export(output_path=args.out, audio_path=audio_for_mux, fit_to_audio=True,
                chunk_sec=args.chunk_sec)
    if audio_for_mux and audio_for_mux != args.audio:
        os.unlink(audio_for_mux)

def cmd_timeline(args):
    words = extract_word_timestamps(args.audio, model_size=args.model, language=args.lang)
    script = open(args.script, encoding="utf-8").read()
    word_t, bounds = snap_script(align_script(words, script), script, args.audio)
    chunks = caption_chunks(word_t, script, max_words_per_chunk=args.max_words)

    out = {"bounds": bounds, "chunks": chunks}
    if args.keys:
        keys = json.load(open(args.keys, encoding="utf-8"))
        out["keytimes"] = key_times(word_t, script, keys)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    if args.srt:
        with open(args.srt, "w", encoding="utf-8") as f:
            f.write(to_srt(chunks))
    print("boundary:", [s["t0"] for s in bounds["scene"]])
    print("caption:", len(chunks), "pill |", args.out, "|", args.srt or "-")


def cmd_qc(args):
    times = [float(x) for x in args.times.split(",")] if args.times else None
    r = qc_mp4(args.mp4, times, args.out_dir)
    print("sheet:", r["sheet"])


def cmd_check(args):
    comp = load_composition_from_script(args.script)
    times = [float(x) for x in args.times.split(",")] if args.times else None
    safe = tuple(int(x) for x in args.safe.split(",")) if args.safe else None
    if safe and len(safe) != 4:
        sys.exit("[Error] --safe harus 4 angka: x1,y1,x2,y2")
    r = qc_layout(comp, safe_box=safe, times=times, samples=args.samples,
                  out_dir=args.out_dir, min_overlap=args.min_overlap)
    sys.exit(1 if r["issues"] else 0)


def cmd_render_spec(args):
    """Render dari file proyek JSON (format Mini-Remotion Studio)."""
    from studio.build import cues_from_text
    from studio.project import load_project
    from studio.render import render_project

    proj = load_project(args.project, warn=lambda m: print(f"[info] {m}"))
    base = str(Path(args.project).resolve().parent)

    # --style: terapkan STYLE.md sebelum render (palet & tipografi)
    if getattr(args, "style", None):
        from engine.style import apply_style, load_style
        style = load_style(args.style)
        apply_style(proj, style, force=True)
        print(f"Style diterapkan: {style.get('name')} ({args.style})")

    # --readcheck: cek keterbacaan dulu; berhenti kalau ada yang gagal
    if getattr(args, "readcheck", False):
        from engine.readcheck import readcheck
        from studio.build import build_composition
        res = readcheck(build_composition(proj), verbose=True)
        if not res["ok"]:
            sys.exit("[Error] Ada teks yang tidak cukup waktu baca. "
                     "Perpanjang durasi scene atau pendekkan teksnya.")

    if args.bgm:
        proj.setdefault("audio", {})["bgm"] = args.bgm
    if args.sfx:
        if args.sfx.strip().lower() == "auto":
            proj.setdefault("audio", {})["sfx_mode"] = "auto"
        else:
            sfx = list(proj.setdefault("audio", {}).get("sfx") or [])
            sfx.extend(cues_from_text(args.sfx))
            proj["audio"]["sfx"] = sfx
    out = render_project(proj, base_dir=base, out_path=args.out, log=print)

    if getattr(args, "poster", None):
        from engine.poster import save_poster
        from studio.build import build_composition as _build
        save_poster(_build(proj), args.poster)
        print(f"Poster -> {args.poster}")


def cmd_readcheck(args):
    if getattr(args, "spec", None):
        from studio.build import build_composition
        from studio.project import load_project
        comp = build_composition(load_project(args.spec))
    else:
        comp = load_composition_from_script(args.script)
    from engine.readcheck import readcheck
    r = readcheck(comp, cps=args.cps, cjk_cps=args.cjk_cps, pad=args.pad,
                  min_sec=args.min, step=args.step)
    sys.exit(0 if r["ok"] else 1)


def cmd_poster(args):
    if getattr(args, "spec", None):
        from studio.build import build_composition
        from studio.project import load_project
        comp = build_composition(load_project(args.spec))
    else:
        comp = load_composition_from_script(args.script)
    from engine.poster import save_poster
    at = args.at
    path = save_poster(comp, args.out, at_sec=at, every=args.every,
                       max_side=args.max_side)
    frame = int((at if at is not None else 0) * comp.fps)
    print(f"Poster tersimpan -> {path}" + (f" (detik {at})" if at is not None else ""))


def main():
    parser = argparse.ArgumentParser(prog="mini-remotion", description="CLI Engine Motion Graphics Python")
    sub = parser.add_subparsers(dest="command", required=True)

    p_render = sub.add_parser("render", help="Render script scene menjadi video MP4")
    p_render.add_argument("script", help="Path ke file Python yang mendefinisikan variabel `comp`")
    p_render.add_argument("--audio", default=None, help="Path file audio voiceover (opsional)")
    p_render.add_argument("--out", default="output.mp4", help="Nama file output MP4")
    p_render.add_argument("--bgm", default=None, help="Musik latar sintetis: calm | energetic")
    p_render.add_argument("--bgm-file", default=None, help="File musik latar (mp3/wav), di-loop kalau pendek")
    p_render.add_argument("--bgm-volume", type=float, default=0.35, help="Volume BGM 0.0-1.0 (default 0.35)")
    p_render.add_argument("--sfx", default=None, help='Daftar SFX sintetis: "whoosh@0.5,click@3.2"')
    p_render.add_argument("--chunk-sec", type=float, default=0.0,
                          help="Render per potongan detik (mis. 8.6) supaya bisa dilanjutkan")
    p_render.set_defaults(func=cmd_render)

    p_prev = sub.add_parser("preview", help="Render 1 frame PNG untuk cek layout cepat")
    p_prev.add_argument("script", help="Path ke file Python yang mendefinisikan variabel `comp`")
    p_prev.add_argument("--sec", type=float, default=1.0, help="Detik yang ingin dipratinjau")
    p_prev.add_argument("--out", default="preview.png", help="Nama file output PNG")
    p_prev.set_defaults(func=cmd_preview)

    p_cap = sub.add_parser("caption", help="Buat video auto-caption langsung dari file audio")
    p_cap.add_argument("--audio", required=True, help="Path file audio")
    p_cap.add_argument("--out", default="caption_output.mp4", help="Nama file output MP4")
    p_cap.add_argument("--badge", default=None, help="Teks badge opsional di atas caption")
    p_cap.add_argument("--model", default="base", help="Ukuran model faster-whisper (tiny/base/small)")
    p_cap.add_argument("--lang", default="id", help="Kode bahasa audio (default: id)")
    p_cap.add_argument("--max-words", type=int, default=6, help="Maksimal kata per layar")
    p_cap.add_argument("--bgm", default=None, help="Musik latar sintetis: calm | energetic")
    p_cap.add_argument("--bgm-file", default=None, help="File musik latar (mp3/wav), di-loop kalau pendek")
    p_cap.add_argument("--bgm-volume", type=float, default=0.35, help="Volume BGM 0.0-1.0 (default 0.35)")
    p_cap.add_argument("--sfx", default=None, help='Daftar SFX sintetis: "whoosh@0.5,click@3.2"')
    p_cap.add_argument("--script", default=None, help="Naskah (satu kalimat per baris) untuk timing presisi")
    p_cap.add_argument("--srt", default=None, help="Path SRT opsional (hanya dengan --script)")
    p_cap.add_argument("--chunk-sec", type=float, default=0.0,
                       help="Render per potongan detik supaya bisa dilanjutkan")
    p_cap.set_defaults(func=cmd_caption)

    p_tl = sub.add_parser("timeline", help="Align naskah ke timing Whisper -> bounds + caption + SRT")
    p_tl.add_argument("--audio", required=True, help="Path file voiceover")
    p_tl.add_argument("--script", required=True, help="File naskah, satu kalimat per baris")
    p_tl.add_argument("--out", default="timeline.json", help="Output JSON (bounds + chunks)")
    p_tl.add_argument("--srt", default=None, help="Path SRT opsional")
    p_tl.add_argument("--keys", default=None, help='JSON {"invert":1,"gelap2":2} untuk cue animasi/SFX')
    p_tl.add_argument("--model", default="base", help="Ukuran model faster-whisper (tiny/base/small)")
    p_tl.add_argument("--lang", default="id", help="Kode bahasa audio (default: id)")
    p_tl.add_argument("--max-words", type=int, default=6, help="Maksimal kata per layar")
    p_tl.set_defaults(func=cmd_timeline)

    p_qc = sub.add_parser("qc", help="QC MP4: durasi, loudness, contact sheet frame kunci")
    p_qc.add_argument("mp4", help="Path file video")
    p_qc.add_argument("--times", default=None, help='Daftar detik dipisah koma: "1.5,8,20"')
    p_qc.add_argument("--out-dir", default=None, help="Folder output (default: <video_dir>/_qc)")
    p_qc.set_defaults(func=cmd_qc)

    p_check = sub.add_parser("check", help="Cek tata letak: keluar safe area / elemen tumpang tindih")
    p_check.add_argument("script", help="Path ke file Python yang mendefinisikan variabel `comp`")
    p_check.add_argument("--times", default=None, help='Daftar detik dipisah koma: "1.5,8,20"')
    p_check.add_argument("--samples", type=int, default=9, help="Jumlah sampel otomatis (default 9)")
    p_check.add_argument("--safe", default=None, help='Safe area x1,y1,x2,y2 (mis. "0,0,1080,1560")')
    p_check.add_argument("--min-overlap", type=int, default=8, help="Toleransi tumpang tindih px (default 8)")
    p_check.add_argument("--out-dir", default="_qc", help="Folder output contact sheet")
    p_check.set_defaults(func=cmd_check)

    p_spec = sub.add_parser("render-spec", help="Render dari file proyek JSON (Mini-Remotion Studio)")
    p_spec.add_argument("project", help="Path file proyek .json")
    p_spec.add_argument("--out", default=None, help="Override path output MP4")
    p_spec.add_argument("--bgm", default=None, help="Override musik latar sintetis: calm | energetic")
    p_spec.add_argument("--sfx", default=None,
                        help='Tambahan SFX: "whoosh@0.5,click@3.2" atau "auto" '
                             '(turunkan dari timeline)')
    p_spec.add_argument("--poster", default=None, help="Simpan poster ke path ini")
    p_spec.add_argument("--style", default=None, help="Terapkan STYLE.md ke proyek")
    p_spec.add_argument("--readcheck", action="store_true",
                        help="Cek keterbacaan teks sebelum render (gagal = berhenti)")
    p_spec.set_defaults(func=cmd_render_spec)

    for name, fn, helptext in (
        ("readcheck", cmd_readcheck, "Cek keterbacaan teks (waktu baca cukup?)"),
        ("poster", cmd_poster, "Simpan satu frame terbaik sebagai poster"),
    ):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("script", nargs="?", default=None,
                       help="Path ke file Python yang mendefinisikan `comp`")
        p.add_argument("--spec", default=None, help="Alternatif: file proyek JSON")
        if name == "readcheck":
            p.add_argument("--cps", type=float, default=15.0, help="Karakter/detik Latin (15)")
            p.add_argument("--cjk-cps", type=float, default=4.5, help="Karakter/detik CJK (4.5)")
            p.add_argument("--pad", type=float, default=1.5, help="Waktu baca tambahan (1.5s)")
            p.add_argument("--min", type=float, default=1.5, help="Minimum tampil (1.5s)")
            p.add_argument("--step", type=float, default=0.05, help="Resolusi sampling (0.05s)")
        else:
            p.add_argument("--out", default="poster.jpg", help="Path poster")
            p.add_argument("--at", type=float, default=None, help="Paksa detik tertentu")
            p.add_argument("--every", type=float, default=0.25, help="Sampling tiap N detik")
            p.add_argument("--max-side", type=int, default=None, help="Perkecil sisi terpanjang")
        p.set_defaults(func=fn)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
