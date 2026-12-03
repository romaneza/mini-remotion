"""Mix audio: gabung VO + BGM (auto-duck) + SFX pada timestamp tertentu."""
import json
import os
import subprocess
import numpy as np
import wave
from .audiosynth import sfx as synth_sfx, bgm as synth_bgm, SR

def _load_wav(path: str) -> np.ndarray:
    """Baca audio apa pun via ffmpeg jadi float stereo 44.1kHz [-1,1]."""
    import subprocess
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    return audio

def _rms_envelope(audio: np.ndarray, win_sec: float = 0.1) -> np.ndarray:
    win = int(win_sec * SR)
    if len(audio) < win:
        return np.array([np.sqrt(np.mean(audio ** 2)) if len(audio) else 0.0])
    n_frames = len(audio) // win
    frames = audio[:n_frames * win].reshape(n_frames, win, 2)
    return np.sqrt(np.mean(frames ** 2, axis=(1, 2)))

def auto_duck(bgm_audio: np.ndarray, vo_audio: np.ndarray,
              duck_level: float = 0.25, floor: float = 0.45) -> np.ndarray:
    """Turunkan volume BGM saat VO aktif (sidechain sederhana berbasis envelope RMS)."""
    n = len(bgm_audio)
    env = _rms_envelope(vo_audio)
    if len(env) == 0:
        return bgm_audio
    # threshold adaptif: pakai persentil tinggi dari frame AKTIF saja.
    # Frame hening (RMS ~ 0) tidak boleh menaikkan threshold.
    active = env[env > 1e-4]
    if len(active) < 3:
        return bgm_audio  # VO praktis kosong, tidak perlu duck
    threshold = np.percentile(active, 40) * 0.5  # level "bicara" = 50% dari tipikal
    speaking = (env > threshold).astype(float)
    # smoothing 200ms
    win = max(1, int(0.2 * SR / (0.1 * SR)))
    kernel = np.ones(win) / win
    speaking = np.convolve(speaking, kernel, mode="same")
    # gain per frame: speaking -> duck_level, silence -> 1.0
    gain = (1.0 - speaking) * 1.0 + speaking * duck_level
    # upsample gain ke sample-level
    idx = np.linspace(0, len(gain) - 1, n)
    gain_full = np.interp(idx, np.arange(len(gain)), gain)
    return bgm_audio * gain_full[:, None]

def parse_sfx_spec(spec: str) -> list[dict]:
    """Parse "whoosh@0.5,click@3.2,volume=0.8" -> list {name, time, volume, pan}."""
    items = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        entry = {"volume": 0.8, "pan": 0.0, "kwargs": {}}
        tokens = part.split(":")
        head = tokens[0]
        extra = tokens[1:]
        if "@" in head:
            name, t = head.split("@", 1)
            entry["name"], entry["time"] = name.strip(), float(t)
        else:
            raise ValueError(f"Format SFX '{part}' salah. Pakai: nama@detik")
        for tok in extra:
            k, v = tok.split("=", 1)
            entry[k.strip()] = float(v) if k.strip() != "kwargs" else v
        items.append(entry)
    return items

def _db(x: float) -> float:
    return 20 * np.log10(max(float(x), 1e-9))


def _measure(path: str) -> tuple[float, float]:
    """(LUFS, true peak dBTP) via loudnorm."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
         "loudnorm=I=-14:TP=-1.9:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    return float(m["input_i"]), float(m["input_tp"])


def _set_mean_db(x: np.ndarray, target_db: float) -> np.ndarray:
    """Set level stem ke target mean |x| (pola seri: BGM -33, SFX -31)."""
    return x * 10 ** ((target_db - _db(np.abs(x).mean())) / 20)


def _silence_gate(n: int, duration: float, spans, fade_sec: float = 0.12) -> np.ndarray:
    """Envelope 0..1 sepanjang n sample: 0 di dalam rentang hening, 1 di luar.

    Tepi diberi rampa pendek supaya tidak berbunyi "kletek".
    """
    gate = np.ones(n)
    fade = max(1, int(fade_sec * SR))
    for span in spans or []:
        t0, t1 = float(span[0]), float(span[1])
        a, b = int(max(0.0, t0) * SR), int(min(duration, t1) * SR)
        if b <= a:
            continue
        gate[a:b] = 0.0
        # rampa turun sebelum t0 dan naik setelah t1
        lo = max(0, a - fade)
        if a > lo:
            gate[lo:a] = np.minimum(gate[lo:a], np.linspace(1.0, 0.0, a - lo))
        hi = min(n, b + fade)
        if hi > b:
            gate[b:hi] = np.minimum(gate[b:hi], np.linspace(0.0, 1.0, hi - b))
    return gate


def mix(vo_path: str | None, bgm_mood: str | None, bgm_volume: float,
        sfx_spec: str | None, duration: float, out_path: str,
        bgm_db: float = -33.0, sfx_db: float = -31.0, vo_gain_db: float = 1.5,
        bgm_path: str | None = None, qc_path: str | None = None,
        silence: list | tuple | None = None, silence_fade: float = 0.12) -> str:
    """Rakit audio final: VO + BGM ducked + SFX, loudnorm -14 LUFS, simpan WAV.

    `silence` = [(t0, t1), ...] detik GLOBAL: musik & SFX dihentikan (dengan
    rampa pendek di tepinya) untuk jeda dramatis. VO tetap berbunyi.
    """
    n = int(duration * SR)
    vo = _load_wav(vo_path) if vo_path else None
    vo_len = len(vo) if vo is not None else 0
    if vo is not None:
        if len(vo) < n:
            vo = np.pad(vo, ((0, n - len(vo)), (0, 0)))
        else:
            vo = vo[:n]
        vo_level = np.max(np.abs(vo))
        if vo_level > 1e-9:
            vo = vo / vo_level * 0.92  # normalisasi VO
        vo = vo * 10 ** (vo_gain_db / 20)

    bgm_stem = None
    if bgm_path or bgm_mood:
        if bgm_path:
            bgm = _load_wav(bgm_path)
            if len(bgm) < n:  # loop musik pendek
                reps = int(np.ceil(n / max(len(bgm), 1)))
                bgm = np.tile(bgm, (reps, 1))[:n]
            else:
                bgm = bgm[:n]
        else:
            bgm = synth_bgm(duration, mood=bgm_mood, volume=1.0)
        if vo is not None:
            bgm = auto_duck(bgm, vo)
        # bgm_volume 0.35 = level seri; knob tetap berfungsi sebagai offset dB
        bgm_stem = _set_mean_db(bgm, bgm_db + _db(bgm_volume / 0.35))

    sfx_stem = None
    if sfx_spec:
        sfx_stem = np.zeros((n, 2))
        for item in parse_sfx_spec(sfx_spec):
            clip = synth_sfx(item["name"], **item.get("kwargs", {}))
            clip = clip * item.get("volume", 0.8)
            start = int(item["time"] * SR)
            if start >= n:
                continue
            end = min(n, start + len(clip))
            sfx_stem[start:end] += clip[:end - start]
        sfx_stem = _set_mean_db(sfx_stem, sfx_db)

    tracks = [t for t in (vo, bgm_stem, sfx_stem) if t is not None]
    if not tracks:
        raise ValueError("Tidak ada track audio untuk di-mix.")
    if silence:
        gate = _silence_gate(n, duration, silence, silence_fade)
        if bgm_stem is not None:
            bgm_stem = bgm_stem * gate[:, None]
        if sfx_stem is not None:
            sfx_stem = sfx_stem * gate[:, None]
        tracks = [t for t in (vo, bgm_stem, sfx_stem) if t is not None]
    mixed = sum(tracks)
    peak = np.max(np.abs(mixed))
    if peak > 0.99:  # headroom sebelum loudnorm (gain linear, balance tetap)
        mixed = mixed * (0.99 / peak)

    tmp = out_path + ".pre.wav"
    _write_wav(tmp, mixed)
    # kompresi -> loudnorm (target -14 LUFS, TP -1.9) -> trim gain sisa
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af",
         "acompressor=threshold=-20dB:ratio=4:attack=8:release=250,"
         "loudnorm=I=-14:TP=-1.9:LRA=11,alimiter=limit=0.95:level=false",
         "-c:a", "pcm_s16le", out_path], check=True)
    os.unlink(tmp)

    final = _load_wav(out_path)
    i, tp = _measure(out_path)
    gain_db = -14.0 - i
    if tp + gain_db > -1.9:
        gain_db = -1.9 - tp  # sudah mentok ceiling true-peak
    if abs(gain_db) > 0.05:
        final = final * 10 ** (gain_db / 20)
        _write_wav(out_path, final)

    if qc_path:
        qc = {}
        for name, stem in (("bgm_stem", bgm_stem), ("sfx_stem", sfx_stem)):
            if stem is None:
                continue
            tail = stem[vo_len:] if vo is not None else stem
            if len(tail) == 0:
                tail = stem
            qc[name] = {"mean_db": round(_db(np.abs(stem).mean()), 1),
                        "tail_mean_db": round(_db(np.abs(tail).mean()), 1)}
            stem_path = f"{os.path.splitext(qc_path)[0]}_{name}.wav"
            _write_wav(stem_path, stem)
        final = _load_wav(out_path)
        qc["final"] = {"mean_db": round(_db(np.abs(final).mean()), 1),
                       "peak_db": round(_db(np.abs(final).max()), 1)}
        with open(qc_path, "w") as f:
            json.dump(qc, f, indent=1)
        print(json.dumps(qc, indent=1))
    return out_path


def _write_wav(path: str, data: np.ndarray):
    pcm = (np.clip(data, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
