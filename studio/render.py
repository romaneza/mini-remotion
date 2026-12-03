"""Orkestrasi render untuk proyek: mix audio (VO+BGM+SFX) lalu export MP4.

Memakai ulang engine.mix.mix() dan Composition.export() — tidak ada logika
render yang diduplikasi di sini.

Catatan dependency: engine.mix mengimpor scipy (lewat audiosynth), jadi impor
itu sengaja ditunda — QC tata letak dan render video tanpa BGM/SFX tetap jalan
walaupun scipy tidak ada.
"""
import os
import tempfile
from pathlib import Path

from engine.core import get_audio_duration

from .build import build_composition

_SCIPY_HINT = (
    "Paket 'scipy' tidak ditemukan — dibutuhkan untuk BGM/SFX sintetis.\n"
    "Jalankan lewat .venv proyek: .venv/bin/python app.py\n"
    "(atau pasang: .venv/bin/pip install --only-binary :all: scipy)"
)


def _resolve(base_dir: str | None, path: str | None) -> str | None:
    if not path:
        return None
    p = Path(path)
    if p.is_absolute() or not base_dir:
        return str(p)
    return str((Path(base_dir) / p).resolve())


def collect_silence(project: dict) -> list[tuple[float, float]]:
    """Rentang jeda dramatis (global) dari semua scene."""
    out = []
    for s in project.get("sequences", []) or []:
        start = float(s.get("start_sec") or 0.0)
        raw = s.get("silence") or []
        if isinstance(raw, str):
            from .build import silence_from_text
            raw = silence_from_text(raw)
        for span in raw:
            t0, t1 = float(span[0]), float(span[1])
            if t1 > t0:
                out.append((start + t0, start + t1))
    return sorted(out)


def collect_sfx(project: dict) -> str | None:
    """Gabung cue SFX dari semua scene + audio.sfx manual menjadi satu spec."""
    items: list[str] = []
    for s in project.get("sequences", []) or []:
        for name, t in (s.get("cues") or []):
            if isinstance(t, (list, tuple)):
                items.extend(f"{name}@{float(x):.3f}" for x in t)
            else:
                items.append(f"{name}@{float(t):.3f}")
    for name, t in (project.get("audio", {}).get("sfx") or []):
        items.append(f"{name}@{float(t):.3f}")
    return ",".join(items) if items else None


def render_project(project: dict, *, base_dir: str | None = None,
                   out_path: str | None = None, log=print, warn=None) -> str:
    """Render project dict menjadi MP4. Return path output."""
    warn = warn or log
    comp = build_composition(project, warn=warn)
    audio = project.get("audio", {}) or {}
    render = project.get("render", {}) or {}

    vo = _resolve(base_dir, audio.get("voiceover"))
    bgm_file = _resolve(base_dir, audio.get("bgm_file"))
    bgm_mood = audio.get("bgm")
    sfx_spec = collect_sfx(project)
    if str(audio.get("sfx_mode") or "").lower() == "auto":
        from engine.autosfx import auto_cues, to_spec
        cues = auto_cues(comp, enter=True, badge=True, outro=True)
        auto = to_spec(cues)
        sfx_spec = f"{auto},{sfx_spec}" if sfx_spec else auto
        log(f"SFX otomatis: {len(cues)} cue dari timeline.")
    silences = collect_silence(project)
    if silences:
        log(f"Jeda dramatis: {len(silences)} rentang "
            f"({', '.join(f'{a:.1f}-{b:.1f}s' for a, b in silences[:4])})")

    # VO berupa daftar klip (dialek lain) -> gabung jadi satu track.
    clips = audio.get("voiceover_clips") or []
    concat_vo = None
    if not vo and clips:
        from .adapt import concat_voiceover
        concat_vo = concat_voiceover(clips, base_dir=base_dir, warn=warn)
        vo = concat_vo

    if vo and not os.path.exists(vo):
        raise FileNotFoundError(
            f"File voiceover tidak ditemukan: {vo}\n"
            f"Perbaiki di Alat -> Pengaturan Proyek -> tab Audio.")
    if bgm_file and not os.path.exists(bgm_file):
        warn(f"File BGM tidak ditemukan, diabaikan: {bgm_file}")
        bgm_file = None

    out = out_path or render.get("out") or "output.mp4"
    if base_dir and not os.path.isabs(out):
        out = str((Path(base_dir) / out).resolve())

    duration = get_audio_duration(vo) if vo else comp.total_duration

    audio_for_mux = vo
    tmp_audio = None
    if bgm_mood or bgm_file or sfx_spec:
        try:
            from engine.mix import mix as mix_audio
        except ModuleNotFoundError as e:
            if e.name == "scipy":
                raise ModuleNotFoundError(_SCIPY_HINT) from None
            raise
        log("Merakit audio (VO + BGM + SFX)...")
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        tmp_audio = tmp.name
        mix_audio(
            vo_path=vo,
            bgm_mood=bgm_mood,
            bgm_path=bgm_file,
            bgm_volume=float(audio.get("bgm_volume", 0.35)),
            sfx_spec=sfx_spec,
            duration=duration,
            out_path=tmp_audio,
            # tanpa qc_path: hindari file stem .wav nyasar di folder output
            qc_path=None,
            silence=silences or None,
        )
        audio_for_mux = tmp_audio

    log(f"Render ke {out} (durasi {duration:.2f}s, {comp.total_duration:.2f}s konten)...")
    try:
        comp.export(
            output_path=out,
            audio_path=audio_for_mux,
            fit_to_audio=bool(vo),
            chunk_sec=float(render.get("chunk_sec", 0.0)),
            crf=int(render.get("crf", 18)),
            preset=str(render.get("preset", "medium")),
        )
    finally:
        for tmp in (tmp_audio, concat_vo):
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    log(f"Selesai: {out}")
    return out


def check_layout(project: dict, *, base_dir: str | None = None,
                 safe: tuple | None = None, samples: int = 9, log=print,
                 warn=None) -> dict:
    """QC tata letak (keluar safe area / elemen bertumpuk)."""
    from engine.qc import qc_layout

    comp = build_composition(project, warn=warn or log)
    res = qc_layout(comp, safe_box=safe, samples=samples)
    issues = res.get("issues") or []
    if issues:
        for msg in issues:
            log(f"[layout] {msg}")
    else:
        log("[layout] Tidak ada masalah tata letak.")
    return res
