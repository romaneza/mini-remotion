# Mini-Remotion Engine 🎬

Engine *motion graphics* video berbasis **Python** — semacam Remotion, tapi ringan & hemat token. Cukup Pillow + NumPy + FFmpeg (+ Faster-Whisper buat auto-caption), tanpa Node/React.

Output: MP4 **H.264 + AAC**, default **1080×1920 (vertical) @ 30fps**.

## Bedanya sama Remotion?

Konsepnya sama — timeline deklaratif, komponen, animasi per-frame — tapi jalur rendernya beda total:

| | Remotion (asli) | Mini-Remotion (ini) |
|---|---|---|
| Bahasa | React / TypeScript | Python |
| Renderer | Headless Chrome (browser full) | Pillow + NumPy langsung ke frame |
| Dependensi | Node.js + Chromium | 4 paket pip + FFmpeg |
| Instalasi | Berat (npm + Chromium download) | `pip install pillow numpy faster-whisper scipy "av<19"` |
| Biaya AI | Struktur proyek React verbose → boros token kalau ditulis AI | API ringkas 1 file SKILL.md → AI tinggal nulis `scene.py` pendek |

Jadi: **Remotion = React → Chrome → frame; Mini-Remotion = Python → Pillow → frame**. Nama "Mini-" karena ini versi miniatur-nya: subset fitur yang cukup untuk video vertikal faceless, kinetic typography, dan subtitle karaoke. Proyek ini dibuat justru karena alur kerja AI (tulis kode → render) butuh API yang hemat token, bukan ekosistem React yang besar.

## Fitur

- 🎞️ **Timeline deklaratif** — komposisi dari `Sequence`, fade-out otomatis
- 🧩 **Komponen siap pakai** — `Text`, `Badge`, `ImageBox`, `VStack`, `Stack` (tumpang tindih + `z`), `CaptionHighlight` (subtitle karaoke)
- ✨ **Animasi per komponen** — `slide_up/down/left/right`, `zoom_in/out`, `pop`, `rotate_in`, `mask_reveal_*`, `fade`, semuanya lewat satu transform layer (`opacity`, `delay_sec`, `offset`)
- 🎬 **12 transisi antar scene** — `crossfade`, `slide_*`, `wipe_*`, `iris`, `door`, `blur`
- 🎥 **Kamera** — zoom + pan seluruh frame (ken burns / push-in) tanpa mengubah komponen
- 🌄 **Background** — gradient, vignette, grain statis (seed tetap, tidak berkedip)
- 📐 **Auto-fit teks** — `Text` otomatis mengecil kalau kepanjangan (`max_height`)
- ✅ **Cek tata letak otomatis** — `cli check`: elemen keluar safe area / sibling bertumpuk, lengkap contact sheet
- 🎙️ **Auto-caption** — ekstraksi timestamp kata per kata via [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper), di-highlight real-time ala TikTok/Reels
- 🔊 **Audio sintetis** — musik latar (2 mood) + SFX (whoosh, shutter, click, iris, riser) dibuat dari nol via NumPy/SciPy, **tanpa aset eksternal**, dengan auto-duck saat voiceover bicara
- 🧱 **Render bertahap** — `--chunk-sec` memotong render per N detik, kalau berhenti tinggal jalankan perintah yang sama (potongan yang sudah jadi di-skip)

## Instalasi

```bash
git clone https://github.com/romaneza/mini-remotion.git
cd mini-remotion

python3 -m venv .venv
source .venv/bin/activate
pip install pillow numpy faster-whisper scipy "av<19"
```

Butuh `ffmpeg` & `ffprobe` di PATH (`brew install ffmpeg` di macOS).

### (Opsional) Wrapper global

Biar perintah `mini-remotion` bisa dipanggil dari folder mana pun:

```bash
mkdir -p ~/.local/bin
cat << 'EOF' > ~/.local/bin/mini-remotion
#!/usr/bin/env bash
ENGINE_DIR="/path/ke/mini-remotion"
PYTHONPATH="$ENGINE_DIR" "$ENGINE_DIR/.venv/bin/python" "$ENGINE_DIR/cli.py" "$@"
EOF
chmod +x ~/.local/bin/mini-remotion
```

## Pemakaian

### 1. Tulis `scene.py`

```python
from engine.core import Composition
from engine.sequence import Sequence
from engine.layout import VStack, Badge, Text

comp = Composition(width=1080, height=1920, fps=30, bg_color=(16, 16, 20))
comp.add_sequence(Sequence(
    start_sec=0.0,
    duration_sec=3.0,
    root=VStack(gap=28, children=[
        Badge("MINI-REMOTION READY", bg_color=(255, 107, 0)),
        Text("Build Engine Berhasil Dijalankan!", size=68, delay_sec=0.15),
        Text("Render motion graphics hemat token.", size=38, color=(170, 170, 180), bold=False, delay_sec=0.4),
    ]),
))
```

### 2. Render / preview

```bash
# Render video (sinkron durasi ke audio, opsional)
python cli.py render scene.py --audio voiceover.mp3 --out output.mp4

# Render + musik latar sintetis + SFX pada detik tertentu (audio final dirakit otomatis)
python cli.py render scene.py --audio vo.mp3 --bgm calm --sfx "whoosh@0.5,click@3.2" --out output.mp4

# Render + musik dari file (di-loop kalau lebih pendek dari video)
python cli.py render scene.py --audio vo.mp3 --bgm-file musik.mp3 --out output.mp4

# Render bertahap 8.6 detik per potongan (bisa dilanjutkan kalau berhenti)
python cli.py render scene.py --out output.mp4 --chunk-sec 8.6

# Preview 1 frame aja (cepat, buat cek layout)
python cli.py preview scene.py --sec 1.5 --out preview.png

# Cek tata letak otomatis: keluar safe area Shorts / elemen bertumpuk
python cli.py check scene.py --safe "0,0,1080,1560" --samples 9
```

Contoh lengkap semua fitur ada di [`demo_features.py`](demo_features.py).

### 3. Auto-caption instan

```bash
python cli.py caption --audio voiceover.mp3 --badge "FAKTA" --out caption_output.mp4

# Caption + BGM + SFX sekaligus
python cli.py caption --audio vo.mp3 --badge "FAKTA" --bgm energetic --sfx "iris@0.2,riser@8.0" --out caption.mp4
```

Ini langsung transkrip audio (Whisper, default bahasa Indonesia), pecah per chunk kata, lalu render subtitle karaoke dengan highlight per kata.

### 4. Timeline presisi dari naskah

Kalau ada naskah tertulis, timing kata jadi jauh lebih akurat (ejaan Whisper yang salah dikoreksi ke naskah, boundary kalimat di-snap ke jeda bicara asli).

```bash
# naskah.txt = satu kalimat per baris
python cli.py timeline --audio vo.mp3 --script naskah.txt --out timeline.json --srt out.srt

# atau langsung render caption pakai naskah
python cli.py caption --audio vo.mp3 --script naskah.txt --srt out.srt --out caption.mp4
```

### 5. QC video

```bash
python cli.py qc output.mp4 --times 1.5,20,40
```

Cek durasi/codec, loudness (LUFS/TP), dan bikin contact sheet frame kunci di `_qc/`.

### 6. Transisi, kamera, background

```python
from engine import Composition, Sequence, VStack, Badge, Text

comp = Composition(
    width=1080, height=1920, fps=30,
    bg_gradient=((12, 14, 32), (48, 20, 12)),   # gradient vertikal (pengganti bg_color)
    bg_grain=4, bg_vignette=0.45,               # grain statis + vignette
    camera={"zoom": (1.0, 1.08), "pan": ((0, 0), (0, -30))},  # push-in + geser
)

comp.add_sequence(Sequence(0.0, 3.0, VStack(children=[
    Badge("CONTOH"),
    Text("Scene pertama", size=84, anim="zoom_in"),
], gap=36), cues=[("whoosh", 0.1)]))

comp.add_sequence(Sequence(3.0, 3.0, VStack(children=[
    Badge("IRIS", bg_color=(0, 140, 255)),
    Text("Transisi iris", size=84, anim="pop"),
], gap=36),
    transition="iris", transition_sec=0.7,   # transisi di AWAL scene ini
    cues=[("iris", 0.05)]))                  # detik lokal, otomatis ikut ke --sfx
```

**Transisi scene** (`transition=`): `crossfade`, `slide_left/right/up/down`,
`wipe_left/right/up/down`, `iris`, `door`, `blur`, `cut`.
Catatan: `slide_*` = scene baru masuk menimpa, bukan push.

**Animasi komponen** (`anim=`): `none`, `fade`, `slide_up/down/left/right`,
`zoom_in`, `zoom_out`, `pop`, `rotate_in`, `mask_reveal_left/right/up/down`.
Semua komponen juga menerima `delay_sec`, `distance`, `anim_duration`,
`opacity`, `z`, dan `offset=(x, y)`.

## Audio Sintetis (BGM & SFX)

Musik dan efek suara **di-generate dari nol** dengan NumPy/SciPy — tidak perlu file audio tambahan.

**Musik latar** (`--bgm`, atau `--bgm-file musik.mp3` untuk file asli yang di-loop):
| Mood | Karakter |
|---|---|
| `calm` | Pad chord lembut, kick tipis, BPM 76 — cocok explainer |
| `energetic` | Chord cerah + kick/hat lebih rapat, BPM 110 |

BGM otomatis **di-duck** (volume turun) saat voiceover bicara, naik lagi saat sepi.

Level stem mengikuti pola seri (bisa diubah lewat parameter `mix()`):

| Stem | Target mean |
|---|---|
| BGM | −33 dB (`bgm_db`) |
| SFX | −31 dB (`sfx_db`) |
| VO | +1.5 dB (`vo_gain_db`) |

Audio final di-**loudnorm 2-pass** ke −14 LUFS / TP −1.9, lalu ditulis `<out>_mix_qc.json` + stem WAV untuk QC.

**SFX** (`--sfx`, format `nama@detik:volume=x:pan=y`):
| Nama | Suara |
|---|---|
| `whoosh` | Sapuan noise bandpass naik |
| `shutter` | Klik kamera 3 impulse |
| `click` | Pop/tick pendek |
| `iris` | Sweep pitch turun + shimmer (transisi) |
| `riser` | Naik menuju momen penting |

Contoh: `--sfx "whoosh@0.5:volume=0.6,iris@2.0"`

## Referensi API

### Core (`engine.core`)
| | |
|---|---|
| `Composition(width=1080, height=1920, fps=30, bg_color=(16,16,20), bg_gradient=None, bg_grain=0, bg_vignette=0, bg_seed=7, camera=None)` | Wadah utama → `.add_sequence(seq)` |
| `Sequence(start_sec, duration_sec, root, fade_out_sec=0.35, transition="cut", transition_sec=0.0, cues=None)` | Potongan timeline + transisi masuk + cue SFX |
| `.export(out, audio_path=None, chunk_sec=0, resume=True, crf=18, preset="medium")` | Render MP4; `chunk_sec` bikin render bertahap + bisa dilanjutkan |
| `.all_cues() -> [(nama, detik_global)]` | Cue SFX dari semua scene |
| `get_audio_duration(path) -> float` | Durasi audio via `ffprobe` |

### Layout (`engine.layout`)
Semua komponen menerima `anim`, `delay_sec`, `distance`, `anim_duration`, `opacity`, `z`, `offset`.

| Komponen | Fungsi |
|---|---|
| `VStack(children, gap=28)` | Susun vertikal, auto center |
| `Stack(children)` | Semua anak di titik sama, urut `z` (tumpang tindih) |
| `Text(text, size=56, color, max_width=900, max_height=None, bold=True, align="center", min_size=24, delay_sec=0.0, anim="slide_up")` | Teks multi-baris, auto-shrink kalau tidak muat |
| `Badge(label, bg_color=(255,107,0), text_color, size=32, delay_sec=0.0, anim="slide_up")` | Pill/badge pop-in |
| `ImageBox(image_path, width=860, height=520, radius=28, border_color, border_width, delay_sec=0.0, anim="scale_in")` | Gambar rounded + border |
| `CaptionHighlight(words, size=58, max_width=900, highlight_bg=(255,107,0), align="center")` | Subtitle karaoke per kata |

### Transform & Transisi (`engine.transform`, `engine.transition`)
| | |
|---|---|
| `composite(canvas, tile, x, y, state, opacity=1.0)` | Tempel tile dengan geser/scale/rotate/alpha/reveal |
| `camera_crop(img, zoom, pan, anchor=(0.5,0.5))` | Zoom + geser seluruh frame |
| `blend(canvas, layer, kind, p)` | Transisi scene, `kind` ∈ `TRANSITIONS` |
| `TRANSITIONS` | `cut`, `crossfade`, `slide_*`, `wipe_*`, `iris`, `door`, `blur` |

### Background (`engine.background`)
| | |
|---|---|
| `gradient(size, top, bottom, horizontal=False)` | Gradient dua warna |
| `vignette(img, strength=0.5)` | Gelapkan pinggir |
| `grain(img, amount=6, seed=7)` | Noise statis (deterministik) |

### QC (`engine.qc`)
| | |
|---|---|
| `qc_mp4(path, key_times=None, out_dir=None)` | Durasi, loudness, contact sheet |
| `qc_layout(comp, safe_box=None, times=None, samples=9, min_overlap=8)` | Cek safe area + sibling bertumpuk → `{"issues", "sheet"}` |

### Transkripsi (`engine.transcribe`)
| | |
|---|---|
| `extract_word_timestamps(audio_path, model_size="base", language="id") -> list[dict]` | `[{"word", "start", "end"}, ...]` |
| `group_words_into_chunks(words, max_words_per_chunk=6, max_duration_sec=3.2) -> list[dict]` | `[{"start_sec", "duration_sec", "words"}, ...]` |

### Motion (`engine.motion`)
| | |
|---|---|
| `interpolate(frame, (f0,f1), (v0,v1), easing=ease_out_cubic) -> float` | Animasi frame → nilai |
| `spring(frame, fps=30, delay_sec=0.0, damping=12.0, stiffness=180.0) -> float` | Animasi spring 0→1 |
| `anim_state(anim, local_frame, fps, delay_sec=0, distance=60, duration_sec=0.5) -> dict` | Nama animasi → `{dx, dy, scale, rotate, alpha, reveal}` |
| `ANIMS` | Daftar animasi komponen yang valid |
| Easing: `linear`, `ease_out_quad`, `ease_out_cubic`, `ease_in_out_cubic`, `ease_in_out_sine` | |

### Audio Sintetis (`engine.audiosynth`)
| | |
|---|---|
| `sfx("whoosh"\|"shutter"\|"click"\|"iris"\|"riser", **kwargs) -> np.ndarray` | Clip SFX stereo `[-1,1]` |
| `bgm(duration, mood="calm"\|"energetic", volume=1.0) -> np.ndarray` | Musik latar loop sepanjang durasi |
| `write_wav(path, audio)` | Simpan array jadi WAV 16-bit stereo |

### Audio Mixing (`engine.mix`)
| | |
|---|---|
| `mix(vo_path, bgm_mood, bgm_volume, sfx_spec, duration, out_path)` | Rakit VO + BGM ducked + SFX → WAV final |
| `auto_duck(bgm, vo)` | Turunkan BGM saat VO aktif (sidechain RMS) |
| `parse_sfx_spec("whoosh@0.5,click@2.0")` | Parse spec SFX jadi list item |

## Pasang sebagai Skill AI (opsional)

`SKILL.md` di repo ini adalah versi master. Daftarkan sebagai symlink ke folder skills agent supaya selalu ikut update:

```bash
REPO="$HOME/Documents/Bikin video dari coding/mini_remotion"
for d in ~/.claude/skills ~/.config/opencode/skills ~/.codex/skills ~/.gemini/skills; do
  mkdir -p "$d/mini-remotion"
  ln -sf "$REPO/SKILL.md" "$d/mini-remotion/SKILL.md"
done
```

Dengan begitu agent bisa langsung bikin & render video tanpa ngarang API.

## Lisensi

MIT
