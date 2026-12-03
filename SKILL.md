---
name: mini-remotion
description: Bikin video motion graphics MP4 (H.264+AAC) dengan engine Python lokal (Pillow+NumPy+FFmpeg) — explainer, kinetic typography, auto-caption dari audio. Bisa ditulis sebagai scene.py (Python) ATAU project.json (dibuka/diedit di aplikasi Mini-Remotion Studio).
---

# Mini-Remotion

Engine video lokal + aplikasi desktop **Mini-Remotion Studio**. Semua render jalan di Mac ini
(tanpa API berbayar / cloud).

> Engine ada di `~/Documents/Bikin video dari coding/mini_remotion`.
> **Selalu jalankan lewat `.venv/bin/python`** — hanya di situ Pillow/NumPy/SciPy/faster-whisper terpasang.
> Paling aman pakai wrapper **`mini-remotion`** (alias untuk `.venv/bin/python cli.py`):
> `mini-remotion render scene.py --audio vo.mp3 --out out.mp4`.
> **Jangan `python3 cli.py ...`** — interpreter sistem di mesin ini punya Pillow/NumPy tapi
> **tanpa SciPy**, sehingga render biasa jalan tapi BGM/SFX dan caption gagal
> (`No module named 'scipy'`). Untuk aplikasi: `mini-remotion-studio` (dari folder mana pun).

**JANGAN menulis loop Pillow/FFmpeg manual.** Selalu pakai modul `engine` dan `cli.py`.

## 0. Dua cara menulis video — pilih satu

| | Cara A: `scene.py` | Cara B: `project.json` |
|---|---|---|
| Bentuk | kode Python yang mendefinisikan `comp` | data JSON (tanpa kode) |
| Render | `cli.py render scene.py --audio vo.mp3` | `cli.py render-spec p.json` atau app Studio |
| Edit lanjut | edit kode | buka di **Mini-Remotion Studio** (form GUI) |
| Kapan dipakai | butuh logika/loop/klasifikasi dinamis | storyboard sudah jelas, mau dirapikan user di GUI |

**Jembatan:** di Studio ada **Berkas -> Impor scene.py -> proyek** (mengubah kode jadi JSON).
Jadi kalau user minta video dari storyboard, **Cara B lebih sering yang diinginkan** — hasilnya
bisa dia buka dan rapikan sendiri di aplikasi.

**Kalau user bingung mau pilih yang mana:** tanyakan apakah dia mau merapikan hasilnya di
aplikasi (pakai Cara B) atau cukup dapat MP4 (Cara A juga cukup). Kalau dia sudah punya
`scene.py`, tidak perlu ditulis ulang — cukup diimpor.

---

# Cara A — `scene.py`

Aturan:
1. Wajib ada variabel global `comp = Composition(...)`.
2. Jangan panggil `comp.export()` di dalam `scene.py` kalau dijalankan lewat `cli.py render`.
3. Pakai `get_audio_duration(path)` untuk menyinkronkan durasi adegan dengan audio.
4. Referensi lengkap semua fitur: `demo_features.py`.

CLI:
- Render: `python cli.py render scene.py --audio voiceover.mp3 --out output.mp4`
- Render bertahap (bisa dilanjutkan kalau berhenti): tambahkan `--chunk-sec 8.6`
- Preview 1 frame: `python cli.py preview scene.py --sec 1.2 --out preview.png`
- Cek tata letak: `python cli.py check scene.py --safe "0,0,1080,1560" --samples 9`
- Auto-caption instan: `python cli.py caption --audio vo.mp3 --badge "FAKTA" --out out.mp4`
- Caption presisi dari naskah: `python cli.py timeline --audio vo.mp3 --script naskah.txt --out timeline.json --srt out.srt`
- QC video: `python cli.py qc video.mp4 --times 1.5,20,40`

---

# Cara B — `project.json` (format Mini-Remotion Studio)

## Aturan emas
1. **Field boleh dihilangkan.** Yang tidak ditulis otomatis memakai default engine.
   Minimal cukup `{"sequences": [{"root": {"type": "Text", "text": "Halo"}}]}`.
2. **Warna = `[r, g, b]`** (0-255), bukan string. Contoh `[255, 107, 0]`.
3. `padding` / `offset` = `[x, y]`.
4. `ImageBox.image_path` sebaiknya file gambar yang benar-benar ada. Kalau tidak ada
   (atau dihilangkan), Studio memakai **gambar placeholder** bertuliskan
   "GAMBAR BELUM ADA" plus nama filenya, dan memberi peringatan — proyek tetap bisa
   dibuka & dirender, jadi gambar bisa disusulkan belakangan.
5. Tulis ke file `*.json`, lalu render: `.venv/bin/python cli.py render-spec p.json --out hasil.mp4`
   (opsi: `--bgm calm|energetic`, `--sfx "whoosh@0.5"`).

### Nama field dari dialek lain (dibaca otomatis)
JSON yang ditulis alat/AI lain sering memakai nama berbeda. Ini dipetakan otomatis,
dan setiap pemetaan dilaporkan sebagai peringatan (bukan hilang diam-diam):

| Dialek lain | Dibaca sebagai |
|---|---|
| `Badge.text` | `Badge.label` |
| `Text.font_size` | `Text.size` |
| `ImageBox.src` | `ImageBox.image_path` |
| `ImageBox.border_radius` | `ImageBox.radius` |

Field yang tidak dikenal **tidak** menghapus apa pun secara diam-diam: dilaporkan di
panel Log (Studio) atau stderr (`render-spec`). Catatan: `CaptionHighlight.text` berupa
kalimat tidak bisa dipetakan ke `words` (butuh timing per kata) — untuk caption pakai
**Auto-caption dari naskah**.

## Struktur lengkap

```json
{
  "version": 1,
  "composition": {
    "width": 1080, "height": 1920, "fps": 30,
    "bg_color": [18, 18, 22],
    "bg_gradient": [[12, 14, 32], [48, 20, 12]],
    "bg_grain": 4, "bg_vignette": 0.45, "bg_seed": 7,
    "camera": {"zoom": [1.0, 1.08], "pan": [[0, 0], [0, -30]], "anchor": [0.5, 0.5]}
  },
  "audio": {
    "voiceover": "vo.mp3",
    "bgm": "calm",
    "bgm_file": null,
    "bgm_volume": 0.35,
    "sfx": [["whoosh", 0.5], ["click", 3.2]]
  },
  "render": {"out": "output.mp4", "chunk_sec": 0, "crf": 18, "preset": "medium"},
  "sequences": [
    {
      "start_sec": 0.0, "duration_sec": 3.0,
      "fade_out_sec": 0.35,
      "transition": "cut", "transition_sec": 0.0,
      "cues": [["whoosh", 0.1]],
      "root": {
        "type": "VStack", "gap": 36,
        "children": [
          {"type": "Badge", "label": "FAKTA", "bg_color": [255, 107, 0]},
          {"type": "Text", "text": "Tulis di sini", "size": 84, "anim": "zoom_in"},
          {"type": "ImageBox", "image_path": "gambar.png", "width": 900, "height": 500,
           "delay_sec": 0.3, "anim": "scale_in"}
        ]
      }
    }
  ]
}
```

- `bg_gradient` boleh `null` (pakai `bg_color`). `camera` boleh `null`.
- `bgm`: `"calm"` | `"energetic"` | `null`. Musik dibuat otomatis, tanpa file.
- `cues` = SFX di detik **lokal scene**; `audio.sfx` = SFX di detik **global**. Boleh dikosongkan.

## Tipe komponen dan fieldnya

Semua komponen menerima field animasi yang sama:
`anim`, `delay_sec`, `distance`, `anim_duration`, `opacity`, `z`, `offset`.

| `type` | Field utama |
|---|---|
| `Text` | `text` (boleh `\n`), `size`, `color`, `max_width`, `max_height`, `line_spacing`, `bold`, `align` (`left`/`center`/`right`), `min_size` |
| `Badge` | `label`, `bg_color`, `text_color`, `size`, `padding` |
| `ImageBox` | `image_path` (wajib), `width`, `height`, `radius`, `border_color` (`null` = tanpa border), `border_width` |
| `CaptionHighlight` | `words` = `[{"word": "...", "start": 0.0, "end": 0.5}]` (biasanya hasil auto-caption, jangan ditulis manual), `size`, `max_width`, `highlight_bg`, `base_color`, `active_text_color` |
| `VStack` | `children` = `[...]` (susun vertikal ke bawah, otomatis di tengah), `gap` |
| `Stack` | `children` = `[...]` (semua anak di titik sama, urut `z`), `gap` |

**Nilai yang sah:**
- `anim`: `none`, `fade`, `slide_up`, `slide_down`, `slide_left`, `slide_right`, `zoom_in`,
  `zoom_out`, `scale_in`, `pop`, `rotate_in`, `mask_reveal_left/right/up/down`
- `transition`: `cut`, `crossfade`, `slide_left/right/up/down`, `wipe_left/right/up/down`,
  `iris`, `door`, `blur`
- SFX: `whoosh`, `shutter`, `click`, `iris`, `riser`

## Aplikasi Mini-Remotion Studio
- Buka: `mini-remotion-studio` (dari folder mana pun) atau `python3 app.py [proyek.json]`
- Cek lingkungan: `python3 app.py --print-env`
- Di dalamnya: editor scene & komponen, preview, pengaturan proyek,
  **Galeri Diagram**, **Auto-caption dari naskah**, **QC Layout**, Preset tema,
  **Undo/Redo** (Cmd+Z / Cmd+Shift+Z), **Render MP4**.
- Panduan bergambar untuk user: `panduan_studio_mini_remotion.pdf`

### Menggambar ilustrasi tanpa file gambar
Komponen `Shape` menggambar diagram prosedural (Pillow) — tidak butuh aset:
`rect`, `ellipse`, `line`, `arrow`, `polygon`, `text` di dalam satu `items`.

**Cara tercepat: galeri template** (tombol "Galeri Diagram" di Studio):
`tumpukan_lapisan`, `alur_proses`, `perbandingan`, `foto_instan`, `mekanisme_rol`,
`perisai_blokir`, `muncul_bertahap`, `kamera`, `lingkaran_porsi`, `timeline_garis`,
`grafik_batang`. Programatik:

```python
from studio.diagrams import build_shape
spec = build_shape("tumpukan_lapisan")     # -> dict Shape siap masuk JSON
```

Di GUI, setiap bentuk di dalam Shape bisa diedit satu per satu (posisi, warna,
teks, tambah/hapus/geser) — bukan lagi mengetik JSON.

## Verifikasi sebelum render penuh (hemat waktu)
Render 1 frame dari JSON:
```bash
.venv/bin/python -c "
from PIL import Image
from studio.project import load_project
from studio.build import build_composition
c = build_composition(load_project('p.json'))
Image.frombytes('RGB', (c.width, c.height), c.render_frame(int(1.5*c.fps))).save('prev.png')"
```
Lihat `prev.png`; kalau tata letak sudah benar, baru render MP4.

---

# Referensi Komponen (`engine`)

### 1. Core & Sequence
- `Composition(width=1080, height=1920, fps=30, bg_color=(16,16,20),
  bg_gradient=((atas),(bawah)), bg_grain=0, bg_vignette=0, bg_seed=7, camera=None)`
  - `bg_gradient` menggantikan `bg_color`; `bg_grain` = simpangan noise (statis, tidak berkedip)
  - `camera={"zoom": (1.0, 1.15), "pan": ((0,0),(0,-40)), "anchor": (0.5,0.5)}` — zoom/geser seluruh frame
- `Sequence(start_sec, duration_sec, root, fade_out_sec=0.35,
  transition="cut", transition_sec=0.0, cues=None)`
  - `transition` berlaku di **awal** scene
  - `cues=[("whoosh", 0.2), ("click", [0.5, 1.2])]` — detik lokal, otomatis ikut ke `--sfx`
- `.add_sequence(seq)`, `.total_duration`, `.all_cues()`
- `.export(out, audio_path=None, chunk_sec=0, resume=True, crf=18, preset="medium")`
- `get_audio_duration(audio_path) -> float`

### 2. Layout & Visual (`engine.layout`)
- `VStack(children=[...], gap=28)` — susun vertikal, rata tengah layar.
- `Stack(children=[...])` — semua anak di titik sama, urut `z`.
- `Text(text, size=56, color=(245,245,247), max_width=900, max_height=None,
  bold=True, align="center", min_size=24, anim="slide_up")` — auto-shrink kalau tidak muat.
- `Badge(label, bg_color=(255,107,0), text_color=(255,255,255), size=32, anim="slide_up")`
- `ImageBox(image_path, width=860, height=540, radius=28, anim="scale_in")`
- `CaptionHighlight(words, size=58, max_width=900, highlight_bg=(255,107,0))`

### 3. Transkripsi Otomatis (`engine.transcribe`)
- `extract_word_timestamps(audio_path, model_size="base", language="id") -> list[dict]`
- `group_words_into_chunks(words, max_words_per_chunk=6, max_duration_sec=3.2) -> list[dict]`

### 3b. Timeline Presisi dari Naskah (`engine.timeline`)
Naskah tidak diubah; ejaan Whisper cuma dipakai cari timing.
- `align_script(words, script) -> [(start, end)]` — timing per token naskah (fuzzy match ejaan)
- `snap_script(word_t, script, audio_path) -> (word_t, bounds)` — geser boundary kalimat ke jeda bicara
- `caption_chunks(word_t, script, max_words_per_chunk=6) -> list[dict]`
- `scene_bounds(word_t, script, total_sec=None) -> {"dur","total","scene":[{"sc","t0","t1"}]}`
- `key_times(word_t, script, {"invert":1,"gelap2":2}) -> {nama: detik}`
- `to_srt(chunks) -> str`
- CLI: `caption --audio vo.mp3 --script naskah.txt --srt out.srt` (naskah = satu kalimat per baris)

### 3c. QC (`engine.qc`)
- `qc_mp4(path, key_times=None, out_dir=None) -> {"duration","loudness","frames","sheet"}`
- `qc_layout(comp, safe_box=(x1,y1,x2,y2), times=None, samples=9, min_overlap=8)`
  Hasil: `{"issues": [...], "sheet": path}`. CLI `check` keluar kode 1 kalau ada masalah.

### 3d. Transform, Transisi, Background
- `engine.transform.composite(canvas, tile, x, y, state, opacity)`
- `engine.transform.camera_crop(img, zoom, pan, anchor)`
- `engine.transition.blend(canvas, layer, kind, p)` — semua transisi di `engine.TRANSITIONS`
- `engine.background.gradient/vignette/grain` — dipakai otomatis lewat parameter `Composition`

### 4. Audio Sintetis (`engine.audiosynth` + `engine.mix`)
Musik & SFX di-generate dari nol (NumPy/SciPy), TANPA file audio eksternal.
- CLI render/caption: `--bgm calm|energetic`, `--bgm-file musik.mp3`, `--bgm-volume 0.35`,
  `--sfx "whoosh@0.5,click@3.2"`
- SFX: `whoosh`, `shutter`, `click`, `iris`, `riser` (format `nama@detik:volume=x:pan=y`)
- Cue dari `Sequence(cues=...)` digabung otomatis dengan `--sfx`
- BGM otomatis di-duck saat voiceover bicara
- Level stem default: BGM -33 dB, SFX -31 dB, VO +1.5 dB (`bgm_db`, `sfx_db`, `vo_gain_db`)
- Output mix sudah loudnorm 2-pass ke **-14 LUFS / TP -1.9**
- API: `sfx(name)`, `bgm(duration, mood, volume)`,
  `mix(vo_path, bgm_mood, bgm_volume, sfx_spec, duration, out_path, bgm_db=-33, sfx_db=-31, vo_gain_db=1.5, bgm_path=None, qc_path=None)`

---

# Alur kerja dari storyboard + VO

1. Tentukan dulu mau **Cara A** (`scene.py`) atau **Cara B** (`project.json`).
2. Kalau pakai VO:
   - **Butuh timing akurat?** Jangan tebak. Beri user instruksi pakai **Auto-caption dari naskah**
     di Studio (audio + naskah satu kalimat per baris): timing & caption dihitung dari audio.
   - Atau tanya panjang VO dulu ("VO berapa detik?") baru susun `start_sec`/`duration_sec`.
   - Ingat: kalau `audio.voiceover` diisi, **durasi total video mengikuti panjang audio**.
3. Setelah file JSON ditulis: preview 1 frame (lihat bagian Verifikasi), baru render.
4. Hasil render di folder yang sama dengan file JSON (atau `cwd` kalau proyek belum disimpan).

# Kualitas: cek sebelum render (hemat waktu)

### Keterbacaan teks — `readcheck`
Menangkap teks yang lenyap sebelum selesai dibaca. Aturan: tampil penuh >=
(karakter / 15 per detik) + 1,5 s, minimum 1,5 s. CJK dihitung 4,5 char/detik.

```bash
mini-remotion readcheck scene.py
mini-remotion readcheck --spec p.json --cps 15 --pad 1.5 --min 1.5
```
Exit code 1 kalau ada yang gagal. Di Studio: **Alat -> Cek Keterbacaan Teks**.

### Jeda dramatis (silence)
Menghentikan musik & SFX di rentang tertentu; VO tetap. Trik penekanan kuat:
heningkan musik ~0,6 s sebelum momen penting, lalu bunyikan satu SFX keras.

- `scene.py`: `Sequence(..., silence=[(3.2, 3.8)])` — detik **lokal** scene
- JSON: `"silence": [[3.2, 3.8]]` (atau teks `"3.2-3.8"` di form Studio)
- Di Studio: field **"Jeda dramatis"** pada scene

### SFX otomatis dari timeline — `--sfx auto`
Cue diturunkan dari struktur scene (transisi masuk, badge muncul, outro),
jadi tidak pernah tertinggal saat durasi berubah:

```bash
mini-remotion render-spec p.json --sfx auto
```
Aturannya ada di `engine/autosfx.py`; cue manual tetap bisa ditambahkan.

### Poster otomatis
Pilih frame paling informatif (tengah scene, teks penuh, teks terbanyak):

```bash
mini-remotion poster scene.py --out poster.jpg
mini-remotion render-spec p.json --poster poster.jpg
```

### STYLE.md — kontrak visual
Palet & tipografi dalam satu berkas, dibaca agent dan diterapkan otomatis.
Contoh siap pakai: `styles/kertas-teknis.md`.

```markdown
---
name: Kertas Teknis
palette:
  bg: [243, 240, 234]
  ink: [37, 40, 45]
  accent: "#e8472a"
typography:
  size_title: 66
  size_caption: 42
---
## Aturan
- Satu aksen per adegan.
```
```bash
mini-remotion render-spec p.json --style styles/kertas-teknis.md
```
Di Studio: **Alat -> Terapkan Style (STYLE.md)**. API: `engine.style.parse_style`,
`apply_style(project, style, force=True)`, `style_markdown(style)`.

# Catatan implementasi
- Komponen menggambar ke tile RGBA lalu ditransform; tile statis di-cache. Jangan mutasi
  tile yang di-cache (alpha/putalpha) — `composite()` sudah menyalin kalau perlu.
- `slide_*` sebagai transisi scene = scene baru masuk menimpa, bukan push.
- Aplikasi Studio butuh Tkinter + `sys.prefix` yang benar; kalau ada error `No module named scipy`,
  jalankan `python3 app.py --print-env` dan pastikan interpreter = `.venv`.
