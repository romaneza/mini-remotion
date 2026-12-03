import os
import sys
from engine import Composition, Sequence, get_audio_duration
from engine.layout import VStack, Text, Badge, CaptionHighlight
from engine.transcribe import extract_word_timestamps, group_words_into_chunks


def _resolve_audio_path(default_path: str = "VO_project_foto_instan.mp3") -> str:
    if "--audio" in sys.argv:
        idx = sys.argv.index("--audio")
        if idx + 1 < len(sys.argv):
            return sys.argv[idx + 1]
    return default_path


AUDIO_PATH = _resolve_audio_path()
BASE_DURATION_SEC = 79.2
total_duration = (
    get_audio_duration(AUDIO_PATH) if os.path.exists(AUDIO_PATH) else BASE_DURATION_SEC
)
SCALE = total_duration / BASE_DURATION_SEC

# Wajib didefinisikan sebagai variabel global untuk cli.py render / preview
comp = Composition(width=1080, height=1920, fps=30, bg_color=(16, 16, 20))

# 8 Segmen Storyboard yang disinkronkan dengan VO_project_foto_instan.mp3 (79.20 detik)
SCENES = [
    {
        "start_sec": 0.0,
        "end_sec": 8.6,
        "badge": "FAKTA FOTOGRAFI",
        "badge_bg": (255, 107, 0),
        "badge_text": (255, 255, 255),
        "headline": "Foto Instan Punya Laboratorium Mini di Dalamnya!",
        "headline_size": 66,
        "headline_anim": "zoom_in",
        "subheadline": "Foto muncul utuh tanpa masuk ruang gelap",
        "highlight_bg": (255, 107, 0),
    },
    {
        "start_sec": 8.6,
        "end_sec": 19.8,
        "badge": "01 • STRUKTUR FILM",
        "badge_bg": (45, 55, 72),
        "badge_text": (255, 184, 77),
        "headline": "Bukan Sekadar Kertas Biasa",
        "headline_size": 64,
        "headline_anim": "scale_in",
        "subheadline": "Tebal < 1 mm • Susunan Kimia Mikroskopis",
        "highlight_bg": (56, 189, 248),
    },
    {
        "start_sec": 19.8,
        "end_sec": 31.8,
        "badge": "02 • LAPISAN PEKA CAHAYA",
        "badge_bg": (45, 55, 72),
        "badge_text": (56, 189, 248),
        "headline": "Kristal Perak Halida + Lapisan RGB",
        "headline_size": 62,
        "headline_anim": "slide_up",
        "subheadline": "Merah, Hijau & Biru Menangkap Bayangan",
        "highlight_bg": (255, 107, 0),
    },
    {
        "start_sec": 31.8,
        "end_sec": 41.8,
        "badge": "03 • KANTONG REAGEN",
        "badge_bg": (45, 55, 72),
        "badge_text": (255, 107, 0),
        "headline": "Rahasia Bingkai Bawah yang Tebal",
        "headline_size": 64,
        "headline_anim": "zoom_in",
        "subheadline": "Kantong Cairan Kimia Pengembang Foto",
        "highlight_bg": (74, 222, 128),
    },
    {
        "start_sec": 41.8,
        "end_sec": 53.4,
        "badge": "04 • MEKANISME ROL BAJA",
        "badge_bg": (45, 55, 72),
        "badge_text": (74, 222, 128),
        "headline": "Ditekan Rol, Reagen Menyebar!",
        "headline_size": 66,
        "headline_anim": "scale_in",
        "subheadline": "Kantong Pecah → Cairan Merata ke Seluruh Film",
        "highlight_bg": (255, 107, 0),
    },
    {
        "start_sec": 53.4,
        "end_sec": 65.0,
        "badge": "05 • KAMAR GELAP MANDIRI",
        "badge_bg": (45, 55, 72),
        "badge_text": (192, 132, 252),
        "headline": "Perisai Gelap Anti Cahaya Luar",
        "headline_size": 64,
        "headline_anim": "slide_up",
        "subheadline": "Ruang Gelap Portabel Agar Reaksi Sempurna",
        "highlight_bg": (168, 85, 247),
    },
    {
        "start_sec": 65.0,
        "end_sec": 73.0,
        "badge": "06 • GAMBAR MUNCUL",
        "badge_bg": (45, 55, 72),
        "badge_text": (56, 189, 248),
        "headline": "Perisai Bening, Gambar Muncul!",
        "headline_size": 64,
        "headline_anim": "zoom_in",
        "subheadline": "Molekul Pewarna Naik ke Permukaan",
        "highlight_bg": (255, 107, 0),
    },
    {
        "start_sec": 73.0,
        "end_sec": 79.2,
        "badge": "FRAME PERTAMA",
        "badge_bg": (255, 107, 0),
        "badge_text": (255, 255, 255),
        "headline": "Laboratorium Mini dalam Genggaman!",
        "headline_size": 66,
        "headline_anim": "scale_in",
        "subheadline": "Simpan & Bagikan Fakta Fotografi Ini",
        "highlight_bg": (255, 107, 0),
    },
]

# Fallback word timestamps jika transkripsi lokal tidak dijalankan
FALLBACK_WORDS = [
    {"word": "Bagaimana", "start": 0.25, "end": 0.85},
    {"word": "mungkin", "start": 0.85, "end": 1.35},
    {"word": "foto", "start": 1.35, "end": 1.70},
    {"word": "bisa", "start": 1.70, "end": 2.05},
    {"word": "muncul", "start": 2.05, "end": 2.55},
    {"word": "tanpa", "start": 2.55, "end": 2.95},
    {"word": "masuk", "start": 2.95, "end": 3.35},
    {"word": "laboratorium?", "start": 3.35, "end": 4.35},
    {"word": "Ternyata,", "start": 4.65, "end": 5.30},
    {"word": "selembar", "start": 5.30, "end": 5.85},
    {"word": "foto", "start": 5.85, "end": 6.20},
    {"word": "instan", "start": 6.20, "end": 6.70},
    {"word": "punya", "start": 6.70, "end": 7.05},
    {"word": "laboratorium", "start": 7.05, "end": 7.75},
    {"word": "mini", "start": 7.75, "end": 8.05},
    {"word": "di", "start": 8.05, "end": 8.20},
    {"word": "dalamnya.", "start": 8.20, "end": 8.60},
    {"word": "Sekilas", "start": 8.85, "end": 9.45},
    {"word": "terlihat", "start": 9.45, "end": 9.95},
    {"word": "seperti", "start": 9.95, "end": 10.40},
    {"word": "kertas", "start": 10.40, "end": 10.85},
    {"word": "foto", "start": 10.85, "end": 11.20},
    {"word": "biasa", "start": 11.20, "end": 11.75},
    {"word": "dengan", "start": 11.75, "end": 12.15},
    {"word": "bingkai", "start": 12.15, "end": 12.65},
    {"word": "putih.", "start": 12.65, "end": 13.25},
    {"word": "Padahal,", "start": 13.55, "end": 14.30},
    {"word": "ketebalan", "start": 14.30, "end": 14.95},
    {"word": "kurang", "start": 14.95, "end": 15.40},
    {"word": "dari", "start": 15.40, "end": 15.70},
    {"word": "1 mm", "start": 15.70, "end": 16.70},
    {"word": "tersimpan", "start": 16.70, "end": 17.30},
    {"word": "susunan", "start": 17.30, "end": 17.90},
    {"word": "kimia", "start": 17.90, "end": 18.40},
    {"word": "canggih.", "start": 18.40, "end": 19.45},
    {"word": "Di", "start": 20.00, "end": 20.20},
    {"word": "bagian", "start": 20.20, "end": 20.70},
    {"word": "atas", "start": 20.70, "end": 21.15},
    {"word": "terdapat", "start": 21.15, "end": 21.75},
    {"word": "lapisan", "start": 21.75, "end": 22.35},
    {"word": "peka", "start": 22.35, "end": 22.75},
    {"word": "cahaya", "start": 22.75, "end": 23.40},
    {"word": "kristal", "start": 23.40, "end": 23.95},
    {"word": "perak", "start": 23.95, "end": 24.45},
    {"word": "halida", "start": 24.45, "end": 25.15},
    {"word": "pembentuk", "start": 25.60, "end": 26.35},
    {"word": "warna", "start": 26.35, "end": 26.85},
    {"word": "merah,", "start": 26.85, "end": 27.45},
    {"word": "hijau,", "start": 27.45, "end": 28.05},
    {"word": "dan", "start": 28.05, "end": 28.35},
    {"word": "biru", "start": 28.35, "end": 29.05},
    {"word": "menangkap", "start": 29.85, "end": 30.60},
    {"word": "bayangan.", "start": 30.60, "end": 31.45},
    {"word": "Lalu", "start": 32.00, "end": 32.45},
    {"word": "perhatikan", "start": 32.45, "end": 33.25},
    {"word": "bingkai", "start": 33.25, "end": 33.80},
    {"word": "bawah", "start": 33.80, "end": 34.30},
    {"word": "yang", "start": 34.30, "end": 34.60},
    {"word": "lebih", "start": 34.60, "end": 35.00},
    {"word": "tebal.", "start": 35.00, "end": 35.75},
    {"word": "Di", "start": 36.05, "end": 36.25},
    {"word": "sanalah", "start": 36.25, "end": 36.85},
    {"word": "tersembunyi", "start": 36.85, "end": 37.55},
    {"word": "kantong", "start": 37.55, "end": 38.10},
    {"word": "rahasia", "start": 38.10, "end": 38.75},
    {"word": "cairan", "start": 39.20, "end": 39.75},
    {"word": "reagen", "start": 39.75, "end": 40.35},
    {"word": "pengembang", "start": 40.35, "end": 41.05},
    {"word": "foto.", "start": 41.05, "end": 41.55},
    {"word": "Begitu", "start": 42.00, "end": 42.50},
    {"word": "kamu", "start": 42.50, "end": 42.85},
    {"word": "memotret,", "start": 42.85, "end": 43.65},
    {"word": "dua", "start": 43.80, "end": 44.15},
    {"word": "rol", "start": 44.15, "end": 44.55},
    {"word": "baja", "start": 44.55, "end": 45.05},
    {"word": "menekan", "start": 46.30, "end": 46.95},
    {"word": "foto", "start": 46.95, "end": 47.35},
    {"word": "keluar,", "start": 47.35, "end": 48.05},
    {"word": "memecahkan", "start": 48.35, "end": 49.20},
    {"word": "kantong", "start": 49.20, "end": 49.80},
    {"word": "reagen,", "start": 49.80, "end": 50.55},
    {"word": "dan", "start": 50.55, "end": 50.85},
    {"word": "meratakan", "start": 50.85, "end": 51.65},
    {"word": "cairannya", "start": 51.65, "end": 52.35},
    {"word": "ke", "start": 52.35, "end": 52.55},
    {"word": "permukaan.", "start": 52.55, "end": 53.20},
    {"word": "Cairan", "start": 53.60, "end": 54.15},
    {"word": "ini", "start": 54.15, "end": 54.45},
    {"word": "membentuk", "start": 54.60, "end": 55.30},
    {"word": "perisai", "start": 55.30, "end": 55.90},
    {"word": "gelap", "start": 55.90, "end": 56.40},
    {"word": "untuk", "start": 57.15, "end": 57.55},
    {"word": "memblokir", "start": 57.60, "end": 58.35},
    {"word": "cahaya", "start": 58.35, "end": 58.95},
    {"word": "matahari,", "start": 58.95, "end": 59.85},
    {"word": "ruang", "start": 60.85, "end": 61.30},
    {"word": "gelap", "start": 61.30, "end": 61.80},
    {"word": "portabel", "start": 61.80, "end": 62.60},
    {"word": "agar", "start": 62.60, "end": 63.00},
    {"word": "reaksi", "start": 63.00, "end": 63.60},
    {"word": "kimia", "start": 63.60, "end": 64.10},
    {"word": "sempurna.", "start": 64.10, "end": 64.80},
    {"word": "Saat", "start": 65.20, "end": 65.65},
    {"word": "reaksi", "start": 65.65, "end": 66.25},
    {"word": "selesai,", "start": 66.25, "end": 66.85},
    {"word": "molekul", "start": 66.85, "end": 67.45},
    {"word": "pewarna", "start": 67.45, "end": 68.10},
    {"word": "naik", "start": 68.10, "end": 68.60},
    {"word": "ke", "start": 68.60, "end": 68.80},
    {"word": "permukaan,", "start": 68.80, "end": 69.65},
    {"word": "perisai", "start": 69.90, "end": 70.50},
    {"word": "berubah", "start": 70.50, "end": 71.05},
    {"word": "bening,", "start": 71.05, "end": 71.55},
    {"word": "gambarmu", "start": 71.55, "end": 72.25},
    {"word": "muncul", "start": 72.25, "end": 72.70},
    {"word": "perlahan.", "start": 72.70, "end": 73.00},
    {"word": "Jadi,", "start": 73.20, "end": 73.65},
    {"word": "foto", "start": 74.35, "end": 74.75},
    {"word": "instan", "start": 74.75, "end": 75.25},
    {"word": "laboratorium", "start": 75.55, "end": 76.25},
    {"word": "mini", "start": 76.25, "end": 76.55},
    {"word": "dalam", "start": 76.55, "end": 76.90},
    {"word": "genggaman.", "start": 76.90, "end": 77.45},
    {"word": "Simpan", "start": 77.45, "end": 77.95},
    {"word": "dan", "start": 77.95, "end": 78.20},
    {"word": "bagikan", "start": 78.20, "end": 78.70},
    {"word": "fakta", "start": 78.70, "end": 79.00},
    {"word": "ini.", "start": 79.00, "end": 79.20},
]


def _get_word_timestamps() -> list[dict]:
    if os.path.exists(AUDIO_PATH):
        try:
            words = extract_word_timestamps(AUDIO_PATH, model_size="base", language="id")
            if words:
                return words
        except Exception:
            pass
    return FALLBACK_WORDS


words = _get_word_timestamps()

# Bangun Sequence untuk setiap adegan dan sinkronkan potongan CaptionHighlight per 6 kata
for scene_idx, sc in enumerate(SCENES):
    s_start = sc["start_sec"] * SCALE
    s_end = sc["end_sec"] * SCALE

    scene_words = [
        w for w in words
        if s_start <= float(w.get("start", 0.0)) < s_end
    ]

    chunks = (
        group_words_into_chunks(scene_words, max_words_per_chunk=6, max_duration_sec=3.2)
        if scene_words
        else []
    )

    if not chunks:
        comp.add_sequence(
            Sequence(
                start_sec=s_start,
                duration_sec=max(0.2, s_end - s_start),
                fade_out_sec=0.35,
                root=VStack(
                    gap=32,
                    children=[
                        Badge(
                            label=sc["badge"],
                            bg_color=sc["badge_bg"],
                            text_color=sc["badge_text"],
                        ),
                        Text(
                            text=sc["headline"],
                            size=sc["headline_size"],
                            anim=sc["headline_anim"],
                        ),
                        Text(
                            text=sc["subheadline"],
                            size=40,
                            color=(148, 163, 184),
                            bold=False,
                            delay_sec=0.25,
                            anim="slide_up",
                        ),
                    ],
                ),
            )
        )
        continue

    for chunk_idx, chunk in enumerate(chunks):
        c_start = s_start if chunk_idx == 0 else float(chunk["start"])
        c_end = (
            s_end
            if chunk_idx == len(chunks) - 1
            else float(chunks[chunk_idx + 1]["start"])
        )
        c_dur = max(0.15, c_end - c_start)
        is_first = chunk_idx == 0
        is_last = chunk_idx == len(chunks) - 1

        comp.add_sequence(
            Sequence(
                start_sec=c_start,
                duration_sec=c_dur,
                fade_out_sec=0.35 if is_last else 0.0,
                root=VStack(
                    gap=32,
                    children=[
                        Badge(
                            label=sc["badge"],
                            bg_color=sc["badge_bg"],
                            text_color=sc["badge_text"],
                            delay_sec=0.0,
                        ),
                        Text(
                            text=sc["headline"],
                            size=sc["headline_size"],
                            delay_sec=0.0,
                            anim=sc["headline_anim"] if is_first else "fade",
                        ),
                        Text(
                            text=sc["subheadline"],
                            size=40,
                            color=(148, 163, 184),
                            bold=False,
                            delay_sec=0.25 if is_first else 0.0,
                            anim="slide_up" if is_first else "fade",
                        ),
                        CaptionHighlight(
                            words=chunk["words"],
                            size=58,
                            max_width=880,
                            highlight_bg=sc["highlight_bg"],
                        ),
                    ],
                ),
            )
        )