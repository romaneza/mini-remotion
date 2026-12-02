---
name: mini-remotion
description: Render video motion graphics MP4 (H.264 + AAC) menggunakan engine Python lokal (Pillow + NumPy + FFmpeg). Gunakan saat membuat video explainer, kinetic typography, atau auto-caption dari audio.
---

# Mini-Remotion Python Engine

> Engine + CLI ada di repo `mini-remotion` (https://github.com/romaneza/mini-remotion). Jalankan perintah dari folder itu dengan `.venv/bin/python`.

JANGAN menulis loop Pillow/FFmpeg manual. Selalu gunakan modul `engine` di direktori kerja ini dan eksekusi lewat `cli.py`.

## Perintah CLI
- **Render video dari script:**
  `python cli.py render scene.py --audio voiceover.mp3 --out output.mp4`
- **Render bertahap / bisa dilanjutkan** (kalau berhenti, jalankan perintah sama lagi):
  `python cli.py render scene.py --out out.mp4 --chunk-sec 8.6`
- **Cek visual 1 frame (cepat):**
  `python cli.py preview scene.py --sec 1.2 --out preview.png`
- **Cek tata letak otomatis** (keluar safe area / elemen bertumpuk):
  `python cli.py check scene.py --safe "0,0,1080,1560" --samples 9`
- **Auto-caption instan dari audio:**
  `python cli.py caption --audio voiceover.mp3 --badge "FAKTA" --out output.mp4`
- **Caption presisi dari naskah** (align fuzzy + snap ke jeda bicara):
  `python cli.py timeline --audio vo.mp3 --script naskah.txt --out timeline.json --srt out.srt`
- **QC video** (durasi, loudness, contact sheet):
  `python cli.py qc video.mp4 --times 1.5,20,40`

## Aturan Penulisan `scene.py`
1. Wajib mendefinisikan variabel global `comp = Composition(...)`.
2. Jangan memanggil `comp.export()` di dalam `scene.py` jika dijalankan lewat `cli.py render`.
3. Gunakan `get_audio_duration(path)` untuk menyinkronkan durasi adegan dengan file audio.
4. Referensi lengkap semua fitur: `demo_features.py`.

## Referensi Komponen (`engine`)

### 1. Core & Sequence
- `Composition(width=1080, height=1920, fps=30, bg_color=(16,16,20),
  bg_gradient=((atas),(bawah)), bg_grain=0, bg_vignette=0, bg_seed=7, camera=None)`
  - `bg_gradient` menggantikan `bg_color`; `bg_grain` = simpangan noise (statis, tidak berkedip)
  - `camera={"zoom": (1.0, 1.15), "pan": ((0,0),(0,-40)), "anchor": (0.5,0.5)}` — zoom/geser seluruh frame
- `Sequence(start_sec, duration_sec, root, fade_out_sec=0.35,
  transition="cut", transition_sec=0.0, cues=None)`
  - `transition` berlaku di **awal** scene: `crossfade`, `slide_left/right/up/down`,
    `wipe_left/right/up/down`, `iris`, `door`, `blur`
  - `cues=[("whoosh", 0.2), ("click", [0.5, 1.2])]` — detik lokal, otomatis ikut ke `--sfx`
- `.add_sequence(seq)`, `.total_duration`, `.all_cues()`
- `.export(out, audio_path=None, chunk_sec=0, resume=True, crf=18, preset="medium")`
- `get_audio_duration(audio_path) -> float`

### 2. Layout & Visual (`engine.layout`)
Semua komponen menerima parameter animasi yang sama:
`anim`, `delay_sec`, `distance`, `anim_duration`, `opacity`, `z`, `offset=(x,y)`.

Animasi tersedia (`engine.ANIMS`): `none`, `fade`, `slide_up/down/left/right`,
`zoom_in`, `zoom_out`, `pop`, `rotate_in`, `mask_reveal_left/right/up/down`.

- `VStack(children=[...], gap=28)` — susun vertikal, rata tengah layar.
- `Stack(children=[...])` — semua anak di titik sama, urut `z` (untuk tumpang tindih).
- `Text(text, size=56, color=(245,245,247), max_width=900, max_height=None,
  bold=True, align="center", min_size=24, anim="slide_up")` — auto-shrink kalau tidak muat.
- `Badge(label, bg_color=(255,107,0), text_color=(255,255,255), size=32, anim="slide_up")`
- `ImageBox(image_path, width=860, height=520, radius=28, anim="scale_in")`
- `CaptionHighlight(words, size=58, max_width=900, highlight_bg=(255,107,0))`

### 3. Transkripsi Otomatis (`engine.transcribe`)
- `extract_word_timestamps(audio_path, model_size="base", language="id") -> list[dict]`
- `group_words_into_chunks(words, max_words_per_chunk=6, max_duration_sec=3.2) -> list[dict]`

### 3b. Timeline Presisi dari Naskah (`engine.timeline`)
Naskah tidak diubah; ejaan Whisper cuma dipakai cari timing.
- `align_script(words, script) -> [(start, end)]` — timing per token naskah (fuzzy match ejaan)
- `snap_script(word_t, script, audio_path) -> (word_t, bounds)` — geser boundary kalimat ke jeda bicara (`silencedetect`)
- `caption_chunks(word_t, script, max_words_per_chunk=6) -> list[dict]` — format sama dengan `group_words_into_chunks`
- `scene_bounds(word_t, script, total_sec=None) -> {"dur","total","scene":[{"sc","t0","t1"}]}`
- `key_times(word_t, script, {"invert":1,"gelap2":2}) -> {nama: detik}` — cue animasi/SFX
- `to_srt(chunks) -> str`
- CLI: `caption --audio vo.mp3 --script naskah.txt --srt out.srt` (naskah = satu kalimat per baris)

### 3c. QC (`engine.qc`)
- `qc_mp4(path, key_times=None, out_dir=None) -> {"duration","loudness","frames","sheet"}`
  Cek decode + loudness (LUFS/TP) + contact sheet frame kunci.
- `qc_layout(comp, safe_box=(x1,y1,x2,y2), times=None, samples=9, min_overlap=8)`
  Render sampel, cek elemen keluar safe area dan anak VStack saling menimpa.
  Hasil: `{"issues": [...], "sheet": path}`. CLI `check` keluar kode 1 kalau ada masalah.

### 3d. Transform, Transisi, Background
- `engine.transform.composite(canvas, tile, x, y, state, opacity)` — geser/scale/rotate/alpha/reveal
- `engine.transform.camera_crop(img, zoom, pan, anchor)` — zoom+geser seluruh frame
- `engine.transition.blend(canvas, layer, kind, p)` — semua transisi di `engine.TRANSITIONS`
- `engine.background.gradient/vignette/grain` — dipakai otomatis lewat parameter `Composition`

### 4. Audio Sintetis (`engine.audiosynth` + `engine.mix`)
Musik & SFX di-generate dari nol (NumPy/SciPy), TANPA file audio eksternal.
- CLI render/caption: `--bgm calm|energetic`, `--bgm-file musik.mp3` (di-loop kalau pendek), `--bgm-volume 0.35`, `--sfx "whoosh@0.5,click@3.2"`
- SFX tersedia: `whoosh`, `shutter`, `click`, `iris`, `riser` (format `nama@detik:volume=x:pan=y`)
- Cue dari `Sequence(cues=...)` digabung otomatis dengan `--sfx`
- BGM otomatis di-duck saat voiceover bicara
- Level stem default (pola seri): BGM -33 dB, SFX -31 dB, VO +1.5 dB — parameter `bgm_db`, `sfx_db`, `vo_gain_db`
- Output mix sudah loudnorm 2-pass ke **-14 LUFS / TP -1.9**
- `qc_path=...json` → tulis stem WAV + level QC (`mean_db`, `tail_mean_db`, final)
- API: `sfx(name)`, `bgm(duration, mood, volume)`, `mix(vo_path, bgm_mood, bgm_volume, sfx_spec, duration, out_path, bgm_db=-33, sfx_db=-31, vo_gain_db=1.5, bgm_path=None, qc_path=None)`

## Catatan implementasi
- Komponen menggambar ke tile RGBA lalu ditransform; tile statis di-cache. Jangan mutasi
  tile yang di-cache (alpha/putalpha) — `composite()` sudah menyalin kalau perlu.
- `slide_*` sebagai transisi scene = scene baru masuk menimpa, bukan push.
