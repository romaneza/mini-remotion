"""QC MP4: decode check + loudness + contact sheet frame kunci.

Diadaptasi dari tools/qc_mp4.py Video 19B.
"""
import json
import os
import subprocess

from PIL import Image, ImageDraw


def probe(mp4: str) -> dict:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_name,width,height,r_frame_rate",
         "-of", "json", mp4],
        capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def loudness(mp4: str) -> dict:
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-af",
         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True)
    j = r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1]
    m = json.loads(j)
    return {k: round(float(m[k]), 2) for k in ("input_i", "input_tp", "input_lra")}


def qc_mp4(mp4: str, key_times: list[float] | None = None,
           out_dir: str | None = None, cols: int = 4) -> dict:
    info = probe(mp4)
    dur = float(info["format"]["duration"])
    loud = loudness(mp4)
    print(f"{mp4}: {dur:.2f}s | {loud['input_i']} LUFS | TP {loud['input_tp']} dBTP")

    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(mp4)), "_qc")
    os.makedirs(out_dir, exist_ok=True)
    times = key_times or [round(dur * k / 10, 2) for k in range(1, 10)]

    frames = []
    for t in times:
        p = os.path.join(out_dir, f"q_{str(t).replace('.', '_')}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", mp4,
                        "-frames:v", "1", "-q:v", "3", p], check=True)
        im = Image.open(p)
        im.thumbnail((330, 588))
        frames.append((t, im))

    cw, ch = 336, 596
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cw + 8) + 8, rows * (ch + 12) + 8), (10, 8, 6))
    d = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(frames):
        x = 8 + (i % cols) * (cw + 8)
        y = 8 + (i // cols) * (ch + 12)
        sheet.paste(im, (x, y))
        d.text((x + 6, y + 2), f"{t}s", fill=(255, 190, 90))
    sheet_path = os.path.join(out_dir, "_sheet.jpg")
    sheet.save(sheet_path, quality=88)

    return {"info": info, "duration": dur, "loudness": loud,
            "frames": list(times), "sheet": sheet_path}
