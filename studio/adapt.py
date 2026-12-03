"""Adaptasi dialek JSON lain supaya bisa dipakai Studio.

Dua hal yang ditangani:
1. `audio.voiceover` berupa DAFTAR KLIP (mis. vo_01.wav ... vo_08.wav dengan
   start_sec masing-masing) -> digabung jadi satu file WAV dengan ffmpeg.
2. `CaptionHighlight.text` berupa kalimat utuh (+ `highlight_words`) ->
   dipecah jadi `words` bertiming supaya engine bisa menampilkannya.

Keduanya melaporkan apa yang dilakukan lewat callback `warn`.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


# ---------------------------------------------------------------- caption ---

_PUNCT = ".,;:!?\"'”’)]}"


def _strip(word: str) -> str:
    return word.strip(_PUNCT).strip()


def caption_words(text: str, duration: float, *, max_words: int = 6,
                  warn=None) -> list[dict]:
    """Pecah kalimat jadi daftar {word, start, end} yang tersebar merata.

    Timing ini PERKIRAAN: kata dibagi proporsional sepanjang durasi scene,
    dengan jeda kecil di tanda baca. Untuk sinkron tepat, pakai
    Alat -> Auto-caption dari naskah (Whisper menyelaraskan ke audio).

    Dipotong per `max_words` kata: setiap penggalan mendapat jatah waktunya
    sendiri, jadi caption tidak menumpuk jadi satu blok panjang.
    """
    words = [w for w in (_strip(t) for t in str(text or "").split()) if w]
    if not words or duration <= 0:
        return []

    # pecah jadi baris pendek (mengikuti tanda baca bila memungkinkan)
    groups: list[list[str]] = []
    current: list[str] = []
    for i, w in enumerate(words):
        current.append(w)
        raw = str(text).split()[i] if i < len(str(text).split()) else w
        ends_sentence = bool(raw) and raw[-1] in ".!?"
        if len(current) >= max_words or ends_sentence:
            groups.append(current)
            current = []
    if current:
        groups.append(current)

    # durasi tiap penggalan proporsional terhadap jumlah katanya
    total_words = sum(len(g) for g in groups)
    out: list[dict] = []
    t = 0.0
    for g in groups:
        share = duration * (len(g) / total_words)
        step = share / len(g)
        for j, w in enumerate(g):
            out.append({
                "word": w,
                "start": round(t + j * step, 3),
                "end": round(t + (j + 1) * step, 3),
            })
        t += share
    if warn:
        warn(f"CaptionHighlight.text dipecah jadi {len(out)} kata dengan timing "
             f"perkiraan (dibagi rata sepanjang scene). Untuk presisi: "
             f"Alat -> Auto-caption dari naskah.")
    return out


def enrich_captions(node: dict, duration: float, warn=None, _depth: int = 0) -> None:
    """Ubah CaptionHighlight ber-`text` menjadi ber-`words`, rekursif."""
    if not isinstance(node, dict):
        return
    if node.get("type") == "CaptionHighlight":
        has_words = bool(node.get("words"))
        text = node.get("text")
        if text and not has_words:
            node["words"] = caption_words(str(text), float(duration), warn=warn)
            if node.get("highlight_words") and warn:
                warn("CaptionHighlight.highlight_words diabaikan — engine menyorot kata "
                     "mengikuti waktu bicara, bukan daftar kata tetap.")
    for child in node.get("children") or []:
        enrich_captions(child, duration, warn=warn, _depth=_depth + 1)


# -------------------------------------------------------------- voiceover ---

def _resolve(base_dir: str | None, path: str) -> str:
    p = Path(path)
    if p.is_absolute() or not base_dir:
        return str(p)
    return str((Path(base_dir) / p).resolve())


def concat_voiceover(clips: list[dict], base_dir: str | None = None,
                     out_path: str | None = None, warn=None) -> str | None:
    """Gabung daftar klip VO ({src, start_sec, ...}) jadi satu WAV.

    Mengembalikan path WAV hasil gabungan, atau None kalau tidak ada klip yang
    filenya tersedia.
    """
    usable = []
    missing = []
    for clip in clips or []:
        if not isinstance(clip, dict):
            continue
        src = clip.get("src") or clip.get("file")
        if not src:
            continue
        path = _resolve(base_dir, str(src))
        if Path(path).exists():
            usable.append((float(clip.get("start_sec") or 0.0), path))
        else:
            missing.append(str(src))

    if missing and warn:
        warn(f"{len(missing)} dari {len(missing) + len(usable)} file VO tidak ditemukan "
             f"(mis. {missing[0]})" + (" — diabaikan" if usable else " — tidak ada VO"))
    if not usable:
        return None

    usable.sort(key=lambda x: x[0])
    total = max(start + _duration(path) for start, path in usable)

    if shutil.which("ffmpeg") is None:
        if warn:
            warn("ffmpeg tidak ditemukan; klip VO tidak bisa digabung.")
        return None

    out = out_path or tempfile.mktemp(suffix="_vo_concat.wav")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for _start, path in usable:
        cmd += ["-i", path]
    chains = []
    for i, (start, _path) in enumerate(usable):
        delay_ms = int(round(start * 1000))
        chains.append(f"[{i}:a]adelay={delay_ms}:all=1,"
                      f"aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a{i}]")
    mix_in = "".join(f"[a{i}]" for i in range(len(usable)))
    chains.append(f"{mix_in}amix=inputs={len(usable)}:duration=longest:normalize=0[mix]")
    cmd += ["-filter_complex", ";".join(chains), "-map", "[mix]",
            "-t", f"{total:.3f}", "-ar", "44100", "-ac", "2", out]
    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        if warn:
            warn(f"Gagal menggabung klip VO: {e.stderr.decode(errors='replace')[:200]}")
        return None

    if warn:
        warn(f"{len(usable)} klip VO digabung jadi satu track "
             f"({total:.1f} detik). Untuk ganti VO, isi satu file di Pengaturan Proyek.")
    return out


def _duration(path: str) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
           "-of", "csv=p=0", path]
    out = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def clip_script(clips: list[dict]) -> str:
    """Ambil naskah dari daftar klip VO (satu baris per klip)."""
    lines = []
    for clip in clips or []:
        if isinstance(clip, dict) and clip.get("text"):
            lines.append(str(clip["text"]).strip())
    return "\n".join(lines)


def script_file(clips: list[dict], path: str | None = None) -> str | None:
    """Tulis naskah dari klip VO ke file .txt (untuk Auto-caption)."""
    text = clip_script(clips)
    if not text:
        return None
    out = path or tempfile.mktemp(suffix="_naskah.txt")
    Path(out).write_text(text + "\n", encoding="utf-8")
    return out
