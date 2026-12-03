#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generator PDF: Panduan pakai Mini-Remotion Studio (Bahasa Indonesia).

Jalankan dengan interpreter yang punya reportlab:
    zcode-python gen_pdf_studio.py
"""
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT = "panduan_studio_mini_remotion.pdf"

# ── Font (macOS lokal) ──
FDIR = "/System/Library/Fonts/Supplemental"
pdfmetrics.registerFont(TTFont("Arial", f"{FDIR}/Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", f"{FDIR}/Arial Bold.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", f"{FDIR}/Arial Italic.ttf"))
registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic")

# ── Palette ──
CARD_BG = colors.HexColor('#f1f0ec')
TABLE_STRIPE = colors.HexColor('#eeeeec')
BORDER = colors.HexColor('#dad4c2')
ACCENT = colors.HexColor('#5b33d4')
ACCENT_SOFT = colors.HexColor('#efeafc')
TEXT_PRIMARY = colors.HexColor('#201f1d')
TEXT_MUTED = colors.HexColor('#8f8d86')

# ── Styles ──
title = ParagraphStyle("Title", fontName="Arial-Bold", fontSize=25, leading=30,
                       textColor=ACCENT, spaceAfter=4)
subtitle = ParagraphStyle("Subtitle", fontName="Arial", fontSize=12, leading=17,
                          textColor=TEXT_MUTED, spaceAfter=18)
h1 = ParagraphStyle("H1", fontName="Arial-Bold", fontSize=16, leading=21,
                    textColor=ACCENT, spaceBefore=20, spaceAfter=8)
h2 = ParagraphStyle("H2", fontName="Arial-Bold", fontSize=12, leading=16,
                    textColor=TEXT_PRIMARY, spaceBefore=11, spaceAfter=5)
body = ParagraphStyle("Body", fontName="Arial", fontSize=10.5, leading=16.5,
                      textColor=TEXT_PRIMARY, alignment=TA_JUSTIFY, spaceAfter=8)
step = ParagraphStyle("Step", fontName="Arial", fontSize=10.5, leading=16.5,
                      textColor=TEXT_PRIMARY, leftIndent=16, bulletIndent=4,
                      spaceAfter=6)
mono = ParagraphStyle("Mono", fontName="Courier", fontSize=9, leading=13.5,
                      textColor=TEXT_PRIMARY, backColor=CARD_BG,
                      borderPadding=7, spaceBefore=2, spaceAfter=9)
callout = ParagraphStyle("Callout", fontName="Arial", fontSize=10.5, leading=16,
                         textColor=TEXT_PRIMARY, backColor=CARD_BG,
                         borderColor=BORDER, borderWidth=0.7, borderPadding=10,
                         spaceBefore=4, spaceAfter=10)
warn = ParagraphStyle("Warn", fontName="Arial", fontSize=10.5, leading=16,
                      textColor=TEXT_PRIMARY, backColor=ACCENT_SOFT,
                      borderColor=ACCENT, borderWidth=0.7, borderPadding=10,
                      spaceBefore=4, spaceAfter=10)
caption = ParagraphStyle("Cap", fontName="Arial", fontSize=9, leading=13,
                         textColor=TEXT_MUTED, alignment=TA_CENTER, spaceAfter=6)

MAX_KEEP_HEIGHT = A4[1] * 0.42


def safe_keep(elements):
    total_h = 0
    for el in elements:
        _w, h = el.wrap(A4[0] - 2 * inch, A4[1])
        total_h += h
    if total_h <= MAX_KEEP_HEIGHT:
        return [KeepTogether(elements)]
    if len(elements) >= 2:
        return [KeepTogether(elements[:2])] + list(elements[2:])
    return list(elements)


def make_table(rows, widths, header_bg=None):
    hdr = ParagraphStyle("TH", fontName="Arial-Bold", fontSize=9.5, leading=13,
                         textColor=colors.white)
    cell = ParagraphStyle("TD", fontName="Arial", fontSize=9.5, leading=13,
                          textColor=TEXT_PRIMARY)
    data = [[Paragraph(str(c), hdr) for c in rows[0]]]
    for r in rows[1:]:
        data.append([Paragraph(str(c), cell) for c in r])
    t = Table(data, colWidths=widths, hAlign="CENTER", repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_bg or ACCENT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TABLE_STRIPE]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def tbl(rows, widths, note=None):
    out = [Spacer(1, 6), make_table(rows, widths), Spacer(1, 4)]
    if note:
        out.append(Paragraph(note, caption))
    return out


story = []

# ═══ Judul ═══
story.append(Paragraph("Mini-Remotion Studio", title))
story.append(Paragraph(
    "Panduan pakai aplikasi &mdash; dari buka jendela sampai jadi MP4. "
    "Tanpa perlu menulis kode.", subtitle))
story.append(Paragraph(
    "Anggap Studio ini <b>versi sederhana Canva/CapCut</b>: kamu tidak menulis kode, "
    "tapi mengisi form. Video hasilnya sama dengan yang dihasilkan versi baris perintah, "
    "karena keduanya memakai mesin yang sama.", body))

# ═══ 1. Konsep ═══
story.extend(safe_keep([
    Paragraph("1. Konsepnya Dulu (biar tidak bingung)", h1),
    Paragraph("Video adalah tumpukan <b>scene</b> yang berurutan menurut waktu.", body),
    Paragraph("<b>Scene</b> = satu adegan. Punya waktu mulai dan durasi "
              "(contoh: mulai 0 detik, lama 3 detik).", step, bulletText="\u2022"),
    Paragraph("<b>Komponen</b> = isi di dalam scene: teks, badge (label bulat), gambar, "
              "dan wadah penyusun.", step, bulletText="\u2022"),
    Paragraph("<b>Wadah</b>: <b>VStack</b> menumpuk isi ke bawah, <b>Stack</b> "
              "menumpuk isi bertindihan di titik yang sama.", step, bulletText="\u2022"),
    Paragraph("<b>Audio</b>: voiceover (suara kamu), BGM (musik latar), "
              "SFX (efek suara pendek).", step, bulletText="\u2022"),
    Paragraph("Cara mengingatnya: <b>scene itu halaman</b>, <b>komponen itu isi halaman</b>, "
              "<b>urutan scene itu urutan halaman dibuka</b>.", callout),
]))

# ═══ 2. Membuka aplikasi ═══
story.extend(safe_keep([
    Paragraph("2. Membuka Aplikasi", h1),
    Paragraph("Ada dua cara. Cara pertama bisa dipakai dari folder mana saja:", body),
    Paragraph("mini-remotion-studio", mono),
    Paragraph("Cara kedua, dari dalam folder proyek:", body),
    Paragraph("cd \"/Users/klerengvideo/Documents/Bikin video dari coding/mini_remotion\"<br/>"
              "python3 app.py", mono),
]))
story.append(Paragraph(
    "Setelah terbuka, aplikasi langsung memuat <b>contoh 3 scene</b> dan statusnya "
    "&ldquo;belum disimpan&rdquo;. Untuk memastikan mesinnya sehat (semua paket tersedia):", body))
story.append(Paragraph("python3 app.py --print-env", mono))
story.append(Paragraph(
    "<b>Penting soal lokasi hasil render:</b> kalau proyek belum disimpan, file MP4 "
    "ditaruh di folder tempat kamu menjalankan aplikasi. Jadi kalau kamu menjalankan "
    "dari folder Home, hasilnya muncul di Home. <b>Simpan proyek dulu</b> (atau isi path "
    "output di Pengaturan Proyek) supaya hasilnya rapi.", warn))

# ═══ 3. Peta jendela ═══
story.extend(safe_keep([
    Paragraph("3. Peta Jendela", h1),
    Paragraph("Jendela dibagi enam area. Dari kiri ke kanan:", body),
]))
story.extend(tbl([
    ["Area", "Isinya", "Gunanya"],
    ["Kiri", "Daftar <b>Scene</b> + tombol tambah/duplikat/hapus/geser",
     "mengatur urutan adegan"],
    ["Tengah", "Kanvas hitam + slider waktu",
     "<b>preview</b>; geser untuk melihat detik berapa pun"],
    ["Kanan atas", "<b>Pohon Komponen</b> + tombol tambah anak",
     "memilih bagian mana yang mau diedit"],
    ["Kanan bawah", "Panel form", "tempat mengisi nilai: teks, warna, ukuran"],
    ["Bawah", "Panel <b>Log</b>", "laporan proses: render, QC, caption, error"],
    ["Toolbar", "Buka, Simpan, Pengaturan, Auto-caption, QC, <b>Render MP4</b>",
     "aksi utama"],
], [0.95 * inch, 2.35 * inch, 2.8 * inch],
    "Tabel 1 &mdash; Bagian-bagian jendela Studio."))
story.append(Paragraph(
    "Status di kanan toolbar menampilkan nama file proyek. Tanda titik (<b>&bull;</b>) "
    "berarti ada perubahan yang belum disimpan.", body))

# ═══ 4. Bikin video pertama ═══
story.extend(safe_keep([
    Paragraph("4. Bikin Video Pertama (langkah demi langkah)", h1),
    Paragraph("<b>1.</b> Klik <b>scene nomor 1</b> di daftar kiri. Panel form terisi "
              "keterangan scene.", step),
    Paragraph("<b>2.</b> Di pohon Komponen, klik <b>VStack</b>. Muncul form berisi "
              "&ldquo;Jarak antar anak&rdquo;. Ini wadahnya.", step),
    Paragraph("<b>3.</b> Klik anak <b>Badge</b>. Ganti <b>Label</b> jadi "
              "&ldquo;TEKNOLOGI&rdquo;, klik tombol warna (ikon kuas) untuk memilih "
              "warna, ubah <b>Ukuran font</b>.", step),
    Paragraph("<b>4.</b> Klik anak <b>Text</b>. Tulis kalimatmu di <b>Teks</b> "
              "(tekan Enter untuk baris baru). Atur <b>Ukuran font</b> dan "
              "<b>Perataan</b>.", step),
    Paragraph("<b>5.</b> Geser slider waktu di tengah. Preview berubah mengikuti animasi.", step),
    Paragraph("<b>6.</b> Klik tombol <b>+</b> di panel kiri untuk menambah scene baru. "
              "Scene baru otomatis berisi wadah + Badge + Text kosong.", step),
    Paragraph("<b>7.</b> Klik <b>Render MP4</b>. Pantau panel Log sampai muncul "
              "&ldquo;MP4 siap&rdquo;.", step),
    Paragraph("Perubahan langsung terlihat di preview, sekitar 0,3 detik setelah kamu "
              "berhenti mengetik &mdash; tidak ada tombol &ldquo;terapkan&rdquo;. "
              "Form otomatis menyimpan ke memori. Untuk menyimpan ke file, klik "
              "<b>Simpan</b> atau <b>Simpan Sebagai</b>. Formatnya satu file .json.", callout),
    Paragraph("<b>Perhatian:</b> menutup jendela belum memperingatkan perubahan yang "
              "belum disimpan. Biasakan klik <b>Simpan</b> lebih dulu.", warn),
]))

# ═══ 5. Menu ═══
story.extend(safe_keep([
    Paragraph("5. Isi Menu", h1),
]))
story.extend(tbl([
    ["Menu", "Pilihan", "Fungsinya"],
    ["Berkas", "Baru (contoh)", "memuat ulang proyek contoh 3 scene"],
    ["", "Buka Proyek / Simpan / Simpan Sebagai", "bekerja dengan file .json"],
    ["", "Impor scene.py &rarr; proyek", "mengubah file Python lama jadi proyek JSON"],
    ["Alat", "Pengaturan Proyek", "resolusi, latar, kamera, audio, kualitas render"],
    ["", "Auto-caption dari naskah", "membuat subtitle otomatis dari audio + naskah"],
    ["", "Cek Tata Letak (QC)", "memeriksa elemen keluar layar / bertumpuk"],
    ["Preset Tema", "Gelap + Amber, Gelap + Cyan, Terang",
     "mengganti warna semua badge dan teks sekaligus"],
], [0.85 * inch, 2.15 * inch, 3.1 * inch],
    "Tabel 2 &mdash; Menu dan tombol penting."))
story.append(Paragraph(
    "Tombol di panel Komponen: <b>+ Anak</b> menambah isi ke wadah yang dipilih, "
    "<b>duplikat</b> menggandakan, tombol <b>-</b> menghapus, panah atas/bawah menggeser "
    "urutan (yang atas digambar lebih dulu, jadi ada di belakang), dan tombol "
    "<b>melingkar</b> di bawah preview memaksa gambar ulang.", body))

# ═══ 6. Pohon komponen ═══
story.extend(safe_keep([
    Paragraph("6. Kunci Memahami Pohon Komponen", h1),
    Paragraph("Hanya <b>VStack</b> dan <b>Stack</b> yang bisa punya anak.", body),
    Paragraph("<b>VStack</b> &mdash; anaknya ditumpuk vertikal ke bawah. Jaraknya diatur "
              "field &ldquo;Jarak antar anak&rdquo;. Cocok untuk susunan badge, judul, "
              "gambar, lalu penjelasan.", step, bulletText="\u2022"),
    Paragraph("<b>Stack</b> &mdash; semua anak digambar di titik yang sama. Mana yang di "
              "depan diatur field &ldquo;Urutan Z&rdquo; (angka lebih besar = lebih depan). "
              "Cocok untuk menumpuk tulisan di atas gambar.", step, bulletText="\u2022"),
    Paragraph("Cara menambah isi: <b>klik wadahnya</b> di pohon, lalu tombol <b>+ Anak</b>, "
              "lalu pilih tipe. Kalau kamu memilih Teks lalu menekan + Anak, akan ditolak "
              "dengan pesan &mdash; Teks bukan wadah.", callout),
]))

# ═══ 7. Arti field ═══
story.append(Paragraph("7. Arti Field yang Penting", h1))
story.append(Paragraph(
    "Semua komponen punya bagian <b>animasi</b> di bawah form:", body))
story.extend(tbl([
    ["Field", "Artinya"],
    ["Animasi masuk", "cara elemen muncul saat scene mulai"],
    ["Delay (detik)", "jeda sebelum muncul &mdash; inilah cara membuat elemen datang bergantian"],
    ["Jarak animasi (px)", "seberapa jauh elemen meluncur saat beranimasi"],
    ["Durasi animasi (detik)", "lama animasinya; 0,5 berarti setengah detik"],
    ["Opasitas (0-1)", "1 = penuh, 0,5 = tembus pandang"],
    ["Urutan Z", "hanya berguna di dalam Stack"],
    ["Geser (x, y) px", "menggeser posisi elemen dari tempat normalnya"],
], [1.7 * inch, 4.4 * inch],
    "Tabel 3 &mdash; Field animasi yang ada di semua komponen."))

story.append(Paragraph("Field khusus tiap tipe komponen:", h2))
story.extend(tbl([
    ["Komponen", "Field"],
    ["Text", "Teks, Ukuran font, Warna teks, Lebar maks (batas bungkus baris), "
             "Tinggi maks, Jarak antar baris, Tebal, Perataan, Ukuran min "
             "(font otomatis mengecil sampai batas ini kalau tulisannya kepanjangan)"],
    ["Badge", "Label (teksnya), Warna latar, Warna teks, Ukuran font, "
              "Padding (ketebalan bantalan dalam)"],
    ["ImageBox", "File gambar (tombol pilih file), Lebar, Tinggi, Sudut membulat, "
                 "Warna border (bisa diisi &ldquo;none&rdquo; untuk tanpa border), Tebal border"],
    ["VStack / Stack", "Jarak antar anak (px), Anak"],
], [1.15 * inch, 4.95 * inch],
    "Tabel 4 &mdash; Field per tipe komponen."))

story.append(Paragraph("Field untuk scene (muncul saat scene dipilih):", h2))
story.extend(tbl([
    ["Field", "Artinya"],
    ["Mulai (detik)", "kapan adegan ini muncul"],
    ["Durasi (detik)", "berapa lama adegan tampil"],
    ["Fade out (detik)", "memudar di akhir; isi 0 untuk menahan sampai habis, "
                         "bagus untuk scene terakhir"],
    ["Transisi masuk", "efek perpindahan dari scene sebelumnya"],
    ["Durasi transisi (detik)", "wajib lebih dari 0 kalau transisinya bukan &ldquo;cut&rdquo;"],
    ["SFX cue", "efek suara pada detik tertentu, format nama@detik, satu per baris"],
], [1.7 * inch, 4.4 * inch],
    "Tabel 5 &mdash; Keterangan scene."))
story.append(Paragraph("Contoh mengisi SFX cue:", body))
story.append(Paragraph("whoosh@0.1<br/>click@3.2", mono))
story.append(Paragraph(
    "Nama efek suara yang tersedia: <b>whoosh</b>, <b>shutter</b>, <b>click</b>, "
    "<b>iris</b>, <b>riser</b>.", body))

# ═══ 8. Animasi & transisi ═══
story.extend(safe_keep([
    Paragraph("8. Daftar Animasi dan Transisi", h1),
    Paragraph("<b>Animasi masuk</b> (dipakai per komponen): none, cut, fade, slide_up, "
              "slide_down, slide_left, slide_right, zoom_in, zoom_out, scale_in, pop, "
              "rotate_in, mask_reveal_left, mask_reveal_right, mask_reveal_up, "
              "mask_reveal_down.", body),
]))
story.append(Paragraph(
    "Yang paling berguna sehari-hari: <b>slide_up</b> (halus, terasa profesional), "
    "<b>pop</b> (bagus untuk badge, terasa &ldquo;nendang&rdquo;), "
    "<b>zoom_in</b> (untuk judul besar), <b>fade</b> (paling lembut).", body))
story.append(Paragraph(
    "<b>Transisi antar scene</b> (dipakai per scene): cut (potong langsung), crossfade "
    "(memudar silang), slide_left / slide_right / slide_up / slide_down, "
    "wipe_left / wipe_right / wipe_up / wipe_down, iris, door, blur.", body))
story.append(Paragraph(
    "Aman untuk sebagian besar video: pakai <b>cut</b> atau <b>crossfade</b>. "
    "Sesekali pakai <b>iris</b> atau <b>wipe</b> untuk memberi penekanan.", callout))

# ═══ 9. Audio ═══
story.extend(safe_keep([
    Paragraph("9. Audio: Voiceover, BGM, dan SFX", h1),
    Paragraph("Buka <b>Alat</b> lalu <b>Pengaturan Proyek</b>, pilih tab <b>Audio</b>.", body),
]))
story.extend(tbl([
    ["Field", "Artinya"],
    ["Voiceover", "file suara kamu (mp3, wav, m4a, dan lainnya); tombol pilih file di sebelahnya"],
    ["Musik latar", "(none) tanpa musik, <b>calm</b> musik tenang, <b>energetic</b> musik "
                    "bersemangat. Musik ini dibuat otomatis, tidak perlu file"],
    ["File BGM (opsional)", "kalau mau memakai musik sendiri; otomatis diulang kalau lebih pendek"],
    ["Volume BGM (0-1)", "0,35 adalah standar. Musik otomatis mengecil saat voiceover bicara"],
    ["SFX tambahan", "efek suara global, format nama@detik, satu per baris"],
], [1.5 * inch, 4.6 * inch],
    "Tabel 6 &mdash; Pengaturan audio."))
story.append(Paragraph(
    "<b>Penting:</b> kalau field Voiceover diisi, durasi total video mengikuti panjang "
    "audionya. Jadi kalau videomu 8 detik sementara voiceover 30 detik, hasilnya jadi "
    "30 detik. Isi Voiceover <b>setelah</b> pengaturan waktu (timing) tiap scene selesai.", warn))

# ═══ 10. Auto-caption ═══
story.extend(safe_keep([
    Paragraph("10. Auto-caption dari Naskah (fitur andalan)", h1),
    Paragraph("Fitur ini membuat subtitle yang <b>muncul tepat saat katanya diucapkan</b>, "
              "dengan kata aktif disorot warna. Siapkan dua hal:", body),
    Paragraph("File audio voiceover.", step, bulletText="\u2022"),
    Paragraph("File naskah berformat <b>.txt</b> &mdash; <b>satu kalimat per baris</b>, "
              "ditulis persis seperti yang diucapkan.", step, bulletText="\u2022"),
    Paragraph("Langkahnya: klik tombol <b>Auto-caption</b>, isi Audio Voiceover, pilih "
              "Naskah, pilih Model, lalu klik <b>Buat Caption</b>.", body),
]))
story.extend(tbl([
    ["Field di dialog", "Artinya"],
    ["Model", "tingkat ketelitian transkripsi: tiny (paling cepat, paling kasar), "
              "base, small, sampai medium (paling akurat, paling lambat). Mulai dari base"],
    ["Maks kata/screen", "jumlah kata maksimal per tampilan; 5 cocok untuk video pendek"],
    ["Badge", "opsional, misalnya FAKTA &mdash; muncul di atas caption"],
    ["Simpan SRT", "opsional, untuk file subtitle di YouTube"],
], [1.5 * inch, 4.6 * inch],
    "Tabel 7 &mdash; Pilihan di dialog auto-caption."))
story.append(Paragraph(
    "Yang terjadi di belakang: audio ditranskripsi, dicocokkan dengan naskahmu, dipecah "
    "per kalimat, lalu <b>scene caption baru ditambahkan</b> ke daftar. Caption ini "
    "otomatis tampil di atas kontenmu. Kalau caption tidak muncul, periksa dua hal: "
    "naskah harus satu kalimat per baris, dan isinya harus cocok dengan ucapan di audio.", callout))
story.append(Paragraph(
    "Catatan: pertama kali memakai fitur ini, model AI Whisper perlu diunduh sekali "
    "(butuh koneksi internet). Prosesnya berjalan di belakang; pantau panel Log.", body))

# ═══ 11. QC ═══
story.extend(safe_keep([
    Paragraph("11. QC Layout (memeriksa sebelum render panjang)", h1),
    Paragraph("Tombol <b>QC Layout</b> memeriksa tiap scene: apakah ada elemen yang "
              "<b>keluar dari layar</b> atau <b>bertumpuk tidak sengaja</b>. Hasilnya "
              "muncul di panel Log, plus folder <b>_qc</b> berisi gambar contekan.", body),
    Paragraph("Kebiasaan yang menghemat waktu: <b>QC Layout</b>, lalu lihat preview di "
              "2&ndash;3 titik waktu berbeda, baru <b>Render</b>.", callout),
]))

# ═══ 12. Pengaturan render ═══
story.append(Paragraph("12. Pengaturan Render", h1))
story.append(Paragraph("Buka <b>Alat</b> lalu <b>Pengaturan Proyek</b>, pilih tab "
                       "<b>Render</b>.", body))
story.extend(tbl([
    ["Field", "Artinya"],
    ["File output", "nama dan tujuan file MP4"],
    ["Chunk render", "0 berarti normal. Isi misalnya 8.6 untuk memotong render per 8,6 "
                     "detik; kalau render berhenti, bisa dilanjutkan dan bagian yang sudah "
                     "jadi akan dilewati. Berguna untuk video panjang"],
    ["Kualitas (CRF)", "angka lebih kecil berarti kualitas lebih bagus dan file lebih besar. "
                       "18 standar, 23 untuk file lebih kecil"],
    ["Preset encoder", "medium seimbang, slow lebih kecil tapi lebih lama"],
], [1.4 * inch, 4.7 * inch],
    "Tabel 8 &mdash; Pilihan render."))
story.append(Paragraph(
    "Tab <b>Komposisi</b> mengatur ukuran dan tampilan: Lebar, Tinggi, FPS, Warna latar, "
    "Pakai gradient (beserta dua warnanya), Grain (butiran tekstur), Vignette (gelap di "
    "pinggir), Seed noise, dan Pakai gerak kamera (Zoom awal ke akhir, Geser X/Y awal ke "
    "akhir, Anchor yaitu titik pusat zoom).", body))
story.append(Paragraph("Resep cepat ukuran video:", h2))
story.extend(tbl([
    ["Mau bikin apa", "Lebar x Tinggi", "FPS"],
    ["YouTube Shorts, Reels, TikTok", "1080 x 1920", "30"],
    ["YouTube biasa (mendatar)", "1920 x 1080", "30"],
    ["Feed Instagram (persegi)", "1080 x 1080", "30"],
], [2.6 * inch, 1.9 * inch, 1.6 * inch],
    "Tabel 9 &mdash; Ukuran yang umum dipakai."))
story.append(Paragraph(
    "Untuk efek kamera yang halus: aktifkan <b>Pakai gerak kamera</b>, isi Zoom awal "
    "<b>1.0</b> dan Zoom akhir <b>1.08</b>.", body))

# ═══ 13. Tanpa GUI ═══
story.extend(safe_keep([
    Paragraph("13. Tanpa Buka Jendela (opsional)", h1),
    Paragraph("Karena proyek disimpan dalam format JSON, file yang sama bisa dirender "
              "langsung dari terminal:", body),
    Paragraph("mini-remotion render-spec contoh_proyek.json --out hasil.mp4 --bgm calm", mono),
    Paragraph("Cocok untuk render ulang cepat atau untuk otomatisasi.", body),
]))

# ═══ 14. Troubleshooting ═══
story.append(Paragraph("14. Kalau Ada Masalah", h1))
story.extend(tbl([
    ["Gejala", "Penyebab dan solusinya"],
    ["&ldquo;No module named scipy&rdquo;",
     "Aplikasi berjalan di Python yang salah. Cek dengan "
     "<b>python3 app.py --print-env</b>, lalu pakai <b>mini-remotion-studio</b> "
     "atau jalankan dengan .venv/bin/python"],
    ["&ldquo;unterminated string literal&rdquo;",
     "Kamu menjalankan file app.py milik lain (misalnya di folder Home). Pakai "
     "mini-remotion-studio, atau masuk dulu ke folder proyek"],
    ["Hasil render muncul di folder aneh",
     "Proyek belum disimpan, jadi output mengikuti folder tempat menjalankan. "
     "Simpan proyek dulu"],
    ["Terminal kebanjiran teks [libx264]",
     "Itu laporan teknis dari encoder ffmpeg. Hasilnya tidak apa-apa dan tetap normal"],
    ["Video tidak berubah setelah diedit",
     "Lihat panel Log; kalau ada error, tekan tombol melingkar untuk gambar ulang preview"],
    ["&ldquo;Gagal build komponen&rdquo;",
     "Ada satu komponen yang tidak bisa dibangun. Pesan lengkapnya muncul di kanvas dan "
     "panel Log. Paling sering: path gambar tidak ditemukan, atau field ditulis kosong"],
    ["&ldquo;File gambar untuk ImageBox tidak ditemukan&rdquo;",
     "Path gambarnya salah atau filenya dipindah/dihapus. Buka komponen ImageBox lalu pilih "
     "ulang lewat tombol titik-titik di field File gambar"],
    ["Caption tidak muncul",
     "Naskah harus satu kalimat per baris dan cocok dengan ucapan di audio"],
], [1.75 * inch, 4.35 * inch],
    "Tabel 10 &mdash; Masalah umum dan solusinya."))

# ═══ 15. Tips ═══
story.extend(safe_keep([
    Paragraph("15. Urutan Kerja yang Cepat", h1),
    Paragraph("<b>1.</b> Kerjakan <b>isi</b> dulu: tulis semua teks, badge, dan gambar "
              "sambil melihat preview.", step),
    Paragraph("<b>2.</b> Baru atur <b>waktu</b>: Mulai, Durasi, dan Transisi tiap scene.", step),
    Paragraph("<b>3.</b> Baru isi <b>Voiceover</b>, lalu jalankan <b>Auto-caption</b>.", step),
    Paragraph("<b>4.</b> Jalankan <b>QC Layout</b>, lihat preview di beberapa titik, "
              "baru <b>Render</b>.", step),
    Paragraph("<b>5.</b> Simpan dengan nama file berbeda untuk setiap ide, supaya mudah "
              "kembali ke versi sebelumnya.", step),
    Paragraph("Ringkasnya: Mini-Remotion Studio membuat video jadi pekerjaan mengisi form, "
              "bukan menulis kode. Isi dulu, waktu kemudian, audio terakhir, dan selalu "
              "simpan proyek sebelum menutup jendela.", callout),
]))

# ═══ 16. FAQ ═══
story.append(Paragraph("16. FAQ: Alur Kerja, Perintah, dan Skill AI", h1))

story.append(Paragraph("A. Dari storyboard + voiceover jadi video", h2))
story.append(Paragraph(
    "Step 1 &mdash; pilih formatnya. Ada dua bentuk penulisan, pilih salah satu:", body))
story.extend(tbl([
    ["Cara", "Bentuk", "Dipakai kalau"],
    ["A", "file <b>scene.py</b> (kode Python)", "butuh logika/loop, atau cukup dapat MP4"],
    ["B", "file <b>project.json</b> (data, format Studio)",
     "storyboard sudah jelas dan mau dirapikan sendiri di aplikasi"],
], [0.6 * inch, 1.95 * inch, 3.65 * inch],
    "Tabel 11 &mdash; Dua cara menulis video."))
story.append(Paragraph(
    "Step 2 &mdash; soal waktu dan voiceover. Jangan menebak timing. Ada dua pilihan: "
    "beri tahu panjang VO-nya (misalnya &ldquo;VO 42 detik&rdquo;), atau biarkan alat yang "
    "menghitung lewat <b>Auto-caption dari naskah</b> di Studio (audio + naskah satu kalimat "
    "per baris). Ingat: kalau field Voiceover diisi, durasi total video mengikuti panjang "
    "audionya.", body))
story.append(Paragraph(
    "Step 3 &mdash; sudah punya scene.py lama? Tidak perlu ditulis ulang. Di Studio: "
    "<b>Berkas</b> lalu <b>Impor scene.py ke proyek</b> akan mengubahnya jadi proyek JSON "
    "yang bisa kamu buka dan rapikan.", body))
story.append(Paragraph(
    "Intinya: file JSON hasil kerja AI <b>bisa langsung dibuka di Studio</b>. Jadi alurnya "
    "AI menulis, kamu merapikan, aplikasi merender.", callout))

story.append(Paragraph("B. Perintah penting", h2))
story.extend(tbl([
    ["Mau apa", "Perintah"],
    ["Buka aplikasi Studio", "mini-remotion-studio"],
    ["Cek lingkungan aplikasi", "python3 app.py --print-env"],
    ["Render dari file JSON", "mini-remotion render-spec p.json --out hasil.mp4"],
    ["Render dari scene.py", "mini-remotion render scene.py --audio vo.mp3 --out hasil.mp4"],
    ["Preview 1 frame (cepat)", "mini-remotion preview scene.py --sec 1.2 --out prev.png"],
    ["Cek tata letak", "mini-remotion check scene.py --samples 9"],
    ["Auto-caption dari audio", "mini-remotion caption --audio vo.mp3 --badge FAKTA --out out.mp4"],
    ["Caption presisi dari naskah",
     "mini-remotion timeline --audio vo.mp3 --script naskah.txt --out tl.json --srt out.srt"],
    ["QC video", "mini-remotion qc video.mp4 --times 1.5,20"],
    ["Segarkan skill ke semua tool", "./install_skill.sh (dari folder proyek)"],
], [1.85 * inch, 4.35 * inch],
    "Tabel 12 &mdash; Perintah yang sering dipakai."))
story.append(Paragraph(
    "<b>Penting:</b> pakai <b>mini-remotion</b> (nama pendek untuk menjalankan program via "
    "terminal) &mdash; bukan <b>python3 cli.py</b>. Wrapper itu sudah menunjuk ke Python milik "
    "proyek yang lengkap. Kalau memakai python3 sistem, render biasa jalan tetapi BGM/SFX dan "
    "caption akan gagal dengan pesan &ldquo;No module named scipy&rdquo;. "
    "Bedakan dengan <b>mini-remotion-studio</b>, yaitu pembuka aplikasi jendela.", warn))

story.append(Paragraph("C. Memanggil skill di tool AI", h2))
story.append(Paragraph(
    "Skill ini dipasang ke tool AI (Claude Code, Codex CLI, Gemini CLI, opencode, dan ZCode) "
    "supaya agent langsung paham cara membuat video dengan alat ini. <b>Tidak ada "
    "slash-command</b> &mdash; tiap tool memilih skill otomatis saat tugasmu cocok. Cukup "
    "jelaskan pekerjaannya dan sebut nama alatnya, misalnya:", body))
story.append(Paragraph(
    "&ldquo;Pakai skill <b>mini-remotion</b>, buatkan video dari storyboard.md + vo.mp3, "
    "tulis sebagai project.json.&rdquo;", callout))
story.append(Paragraph(
    "Dokumen yang dibaca agent adalah file <b>SKILL.md</b> di folder proyek. Isinya sudah "
    "memuat format JSON lengkap, daftar komponen, dan alur storyboard+VO &mdash; jadi agent "
    "tidak perlu diberi instruksi tambahan. Kalau kamu mengubah SKILL.md, segarkan "
    "pasangannya ke semua tool dengan menjalankan <b>./install_skill.sh</b> sekali.", body))


# ═══ 17. Pemeriksaan kualitas ═══
story.append(Paragraph("17. Cek Kualitas Sebelum Render", h1))
story.append(Paragraph(
    "Empat pemeriksaan ini menangkap masalah yang tidak terlihat di pratinjau. "
    "Jalankan sebelum render panjang supaya tidak membuang waktu.", body))

story.append(Paragraph("A. Keterbacaan teks", h2))
story.append(Paragraph(
    "Aturannya: teks harus tampil penuh paling sedikit "
    "<b>(jumlah karakter dibagi 15) + 1,5 detik</b>, dan tidak kurang dari 1,5 detik. "
    "Huruf CJK dihitung 4,5 karakter per detik. Jadi teks 60 karakter butuh sekitar "
    "5,5 detik. Kalau kurang, penonton tidak sempat membaca.", body))
story.append(Paragraph("mini-remotion readcheck --spec contoh_proyek.json", mono))
story.append(Paragraph(
    "Di aplikasi: menu <b>Alat</b> lalu <b>Cek Keterbacaan Teks</b>. Hasilnya "
    "menyebut scene mana, butuh berapa detik, dan tersedia berapa detik.", body))

story.append(Paragraph("B. Jeda dramatis", h2))
story.append(Paragraph(
    "Musik dan efek suara dihentikan di rentang waktu tertentu, sementara "
    "voiceover tetap berbunyi. Ini memberi tekanan sebelum momen penting: "
    "heningkan musik sekitar 0,6 detik, lalu bunyikan satu efek suara keras.", body))
story.append(Paragraph('"silence": [[3.2, 3.8]]   (detik lokal scene)', mono))
story.append(Paragraph(
    "Di aplikasi: pilih scene, isi field <b>Jeda dramatis</b> dengan format "
    "<b>3.2-3.8</b> (satu rentang per baris).", body))

story.append(Paragraph("C. Efek suara otomatis", h2))
story.append(Paragraph(
    "Biasanya efek suara ditulis tangan, misalnya whoosh pada detik 10,4. Kalau "
    "durasi scene berubah, angka itu jadi salah. Mode otomatis menghitung ulang "
    "cue dari struktur scene setiap kali render, jadi selalu pas.", body))
story.append(Paragraph("mini-remotion render-spec p.json --sfx auto", mono))

story.append(Paragraph("D. Poster otomatis", h2))
story.append(Paragraph(
    "Aplikasi memilih satu frame terbaik untuk thumbnail: di tengah scene, teks "
    "sudah tampil penuh, dan jumlah teksnya paling banyak.", body))
story.append(Paragraph("mini-remotion poster --spec p.json --out poster.jpg", mono))

story.append(Paragraph("E. Style sebagai kontrak visual", h2))
story.append(Paragraph(
    "Satu berkas <b>STYLE.md</b> memuat palet warna dan ukuran huruf, plus aturan "
    "tertulis. Agent membacanya supaya warna punya arti dan konsisten sepanjang "
    "film. Contoh siap pakai ada di folder <b>styles</b>.", body))
story.extend(tbl([
    ["Isi STYLE.md", "Fungsinya"],
    ["name", "nama gaya, mis. Kertas Teknis"],
    ["palette", "warna: bg (latar), ink (teks), accent (aksen), power/trans/reg (makna khusus)"],
    ["typography", "ukuran judul, badan, caption; tebal; perataan"],
    ["Aturan (teks bebas)", "panduan untuk agent: satu aksen per adegan, judul maksimal 6 kata"],
], [1.6 * inch, 4.5 * inch],
    "Tabel 13 &mdash; Isi berkas STYLE.md."))
story.append(Paragraph(
    "Terapkan dengan perintah <b>--style</b>, atau lewat menu <b>Alat</b> lalu "
    "<b>Terapkan Style (STYLE.md)</b>.", body))


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 8)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(inch, 0.55 * inch, "Mini-Remotion Studio \u2014 Panduan Pakai")
    canvas.drawRightString(A4[0] - inch, 0.55 * inch, f"Hal. {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(
    OUT, pagesize=A4,
    leftMargin=inch, rightMargin=inch,
    topMargin=0.9 * inch, bottomMargin=0.9 * inch,
    title="Mini-Remotion Studio - Panduan Pakai",
    author="klerengvideo",
    subject="Panduan memakai aplikasi Mini-Remotion Studio",
)

doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
print(f"OK -> {os.path.abspath(OUT)}")
