"""Align naskah ke timing Whisper — caption presisi & boundary panggung di jeda bicara.

Diadaptasi dari tools/gen_timeline.py Video 19B. Naskah TIDAK diubah;
ejaan Whisper hanya dipakai untuk menemukan timing.
"""
import difflib
import re
import subprocess


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _parts(w: dict) -> tuple[str, float, float]:
    """Terima format mini ({word,start,end}) maupun Video 19B ({w,s,e})."""
    if "word" in w:
        return w["word"], float(w["start"]), float(w["end"])
    return w["w"], float(w["s"]), float(w["e"])


def _sentences(script) -> list[str]:
    if isinstance(script, str):
        return [ln.strip() for ln in script.splitlines() if ln.strip()]
    return list(script)


def _tokens(script) -> list[list[str]]:
    """Token asli (kapital/tanda baca dipertahankan) untuk teks caption."""
    return [[x for x in kal.split() if _norm(x)] for kal in _sentences(script)]


def _check(word_t, script):
    n = len(_flat(script))
    if len(word_t) != n:
        raise ValueError(f"word_t {len(word_t)} token, naskah {n} token — hasil align_script dipakai?")


def _flat(script) -> list[str]:
    """Token ternormalisasi untuk matching."""
    return [_norm(x) for s in _tokens(script) for x in s]


def align_script(words: list[dict], script) -> list[tuple[float, float]]:
    """Timing (start, end) per token naskah, hasil align fuzzy ke kata Whisper."""
    flat = _flat(script)
    vocab = sorted(set(flat))

    fix = {}
    for w in words:
        wn = _norm(_parts(w)[0])
        if len(wn) >= 4 and wn not in vocab:
            cand = difflib.get_close_matches(wn, vocab, n=1, cutoff=0.78)
            if cand:
                fix[wn] = cand[0]

    wtok = [fix.get(_norm(_parts(w)[0]), _norm(_parts(w)[0])) for w in words]
    sm = difflib.SequenceMatcher(None, flat, wtok, autojunk=False)
    word_t = [None] * len(flat)
    for a, b, n in sm.get_matching_blocks():
        for i in range(a, a + n):
            _, s, e = _parts(words[b + i - a])
            word_t[i] = (s, e)

    known = [(i, t) for i, t in enumerate(word_t) if t]
    for i in range(len(flat)):
        if word_t[i]:
            continue
        prev = max((k for k, _ in known if k < i), default=None)
        nxt = min((k for k, _ in known if k > i), default=None)
        if prev is None:
            e0 = word_t[nxt][0]
            word_t[i] = (e0, e0)
        elif nxt is None:
            s0 = word_t[prev][1]
            word_t[i] = (s0, s0)
        else:
            p1 = word_t[prev][1]
            s0 = word_t[nxt][0]
            span = s0 - p1
            k0 = p1 + span * (i - prev) / (nxt - prev)
            k1 = p1 + span * (i + 1 - prev) / (nxt - prev)
            word_t[i] = (k0, max(k1, k0))

    return [(s, max(e, s)) for s, e in word_t]


def snap_to_silence(audio_path: str, times: list[float],
                    noise_db: float = -28, min_silence: float = 0.22,
                    max_shift: float = 0.55) -> list[float]:
    """Geser boundary ke akhir jeda bicara terdekat (panggung ganti pas VO ngerem)."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", audio_path, "-af",
         f"silencedetect=noise={noise_db}dB:d={min_silence}", "-f", "null", "-"],
        capture_output=True, text=True)
    starts = [float(m) for m in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(m) for m in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    gaps = list(zip(starts, ends))

    out = list(times)
    for k in range(1, len(out)):
        best = min(gaps, key=lambda g: abs(g[0] - out[k]), default=None)
        if best and abs(best[0] - out[k]) < max_shift:
            out[k] = round(best[1], 2)
    return out


def caption_chunks(word_t: list[tuple[float, float]], script,
                   max_words_per_chunk: int = 6) -> list[dict]:
    """Paging caption per kalimat, format sama dengan transcribe.group_words_into_chunks."""
    _check(word_t, script)
    tok = _tokens(script)
    n_flat = len(word_t)
    chunks = []
    pos = 0
    for toks in tok:
        i = 0
        while i < len(toks):
            rem = len(toks) - i
            take = max_words_per_chunk if rem >= max_words_per_chunk + 2 else rem
            if (max_words_per_chunk > 2 and take == max_words_per_chunk
                    and i > 0 and rem == max_words_per_chunk + 1):
                take = max_words_per_chunk - 1
            g0, g1 = pos + i, pos + i + take - 1
            t0, t1 = word_t[g0][0], word_t[g1][1]
            if g1 + 1 < n_flat and word_t[g1 + 1][0] - t1 < 0.5:
                t1 = word_t[g1 + 1][0]
            chunks.append({
                "start_sec": round(t0, 3),
                "duration_sec": round(max(0.5, t1 - t0), 3),
                "words": [{
                    "word": toks[j],
                    "start": round(word_t[pos + j][0] - t0, 3),
                    "end": round(max(word_t[pos + j][1], word_t[pos + j][0]) - t0, 3),
                } for j in range(i, i + take)],
            })
            i += take
        pos += len(toks)
    return chunks


def scene_bounds(word_t: list[tuple[float, float]], script,
                 total_sec: float | None = None) -> dict:
    """Boundary panggung per kalimat, siap dipakai sebagai start/duration Sequence."""
    _check(word_t, script)
    tok = _tokens(script)
    starts, ends, pos = [], [], 0
    for toks in tok:
        starts.append(round(word_t[pos][0], 2))
        ends.append(round(word_t[pos + len(toks) - 1][1], 2))
        pos += len(toks)
    total = total_sec if total_sec is not None else ends[-1]
    scene = [{"sc": 0, "t0": 0.0, "t1": starts[1] if len(starts) > 1 else round(total, 2)}]
    for k in range(1, len(starts)):
        scene.append({"sc": k, "t0": scene[-1]["t1"],
                      "t1": starts[k + 1] if k + 1 < len(starts) else round(total, 2)})
    return {"dur": ends[-1], "total": round(total, 2), "scene": scene}


def snap_script(word_t: list[tuple[float, float]], script, audio_path: str, **kw):
    """Snap boundary kalimat ke jeda bicara, lalu geser timing kata di kalimat itu."""
    _check(word_t, script)
    tok = _tokens(script)
    starts, pos = [], 0
    for toks in tok:
        starts.append(round(word_t[pos][0], 2))
        pos += len(toks)
    snapped = snap_to_silence(audio_path, starts, **kw)

    out = list(word_t)
    pos = 0
    for toks, s0, s1 in zip(tok, starts, snapped):
        d = s1 - s0
        if abs(d) > 1e-6:
            for j in range(pos, pos + len(toks)):
                out[j] = (max(0.0, word_t[j][0] + d), max(0.0, word_t[j][1] + d))
        pos += len(toks)
    return out, scene_bounds(out, script)


def to_srt(chunks: list[dict]) -> str:
    def tc(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"

    lines = []
    for n, c in enumerate(chunks):
        txt = " ".join(w["word"] for w in c["words"])
        lines.append(f"{n + 1}\n{tc(c['start_sec'])} --> {tc(c['start_sec'] + c['duration_sec'])}\n{txt}")
    return "\n".join(lines) + "\n"


def key_times(word_t: list[tuple[float, float]], script, keys: dict) -> dict:
    """Waktu kata kunci untuk cue animasi/SFX. keys={"invert": 1, "gelap2": 2}."""
    _check(word_t, script)
    flat = _flat(script)
    out = {}
    for name, k in keys.items():
        base = name.rstrip("0123456789").lower()
        hits = [i for i, t in enumerate(flat) if t == base]
        out[name] = round(word_t[hits[k - 1]][0], 2) if len(hits) >= k else None
    return out
