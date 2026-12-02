"""QC MP4: decode check + loudness + contact sheet frame kunci.

Diadaptasi dari tools/qc_mp4.py Video 19B.
"""
import json
import os
import subprocess

from PIL import Image, ImageDraw

from .layout import VStack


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


def _leaf_boxes(comp) -> list[tuple[str, tuple[int, int, int, int]]]:
    out = []
    for seq in comp.sequences:
        for c in seq.root.walk():
            if getattr(c, "children", None) is None and c.last_box and c.last_box[2] > 0:
                out.append((type(c).__name__, c.last_box))
    return out


def _container_overlaps(comp, min_overlap: int = 8) -> list[str]:
    issues = []
    for seq in comp.sequences:
        for c in seq.root.walk():
            if not isinstance(c, VStack):
                continue
            kids = getattr(c, "children", None)
            if not kids:
                continue
            for i in range(len(kids)):
                for j in range(i + 1, len(kids)):
                    a, b = kids[i].last_box, kids[j].last_box
                    if not a or not b or a[2] <= 0 or b[2] <= 0:
                        continue
                    ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
                    oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                    if ox > min_overlap and oy > min_overlap:
                        issues.append(
                            f"{type(kids[i]).__name__} vs {type(kids[j]).__name__} "
                            f"tumpang tindih {ox}x{oy}px"
                        )
    return issues


def qc_layout(comp, safe_box: tuple[int, int, int, int] | None = None,
              times: list[float] | None = None, samples: int = 9,
              out_dir: str | None = None, min_overlap: int = 8) -> dict:
    """Cek tata letak: elemen keluar safe area atau sibling saling menimpa."""
    dur = comp.total_duration
    times = times or [round(dur * k / (samples + 1), 2) for k in range(1, samples + 1)]
    safe = safe_box or (0, 0, comp.width, comp.height)
    issues: list[str] = []
    frames = []

    for t in times:
        for seq in comp.sequences:
            for c in seq.root.walk():
                c.last_box = None
        img = comp.render_image(int(t * comp.fps))
        boxes = _leaf_boxes(comp)

        for name, (x, y, w, h) in boxes:
            if x < safe[0] or y < safe[1] or x + w > safe[2] or y + h > safe[3]:
                issues.append(
                    f"{t}s: {name} keluar safe area "
                    f"({x},{y},{w},{h}) vs ({safe[0]},{safe[1]},{safe[2]},{safe[3]})"
                )

        for msg in _container_overlaps(comp, min_overlap):
            issues.append(f"{t}s: {msg}")

        annotated = img.convert("RGB").copy()
        d = ImageDraw.Draw(annotated)
        d.rectangle([safe[0], safe[1], safe[2], safe[3]], outline=(255, 60, 60), width=3)
        for name, (x, y, w, h) in boxes:
            d.rectangle([x, y, x + w, y + h], outline=(90, 220, 255), width=2)
        d.text((12, 12), f"{t}s", fill=(255, 210, 90))
        annotated.thumbnail((330, 588))
        frames.append((t, annotated))

    out_dir = out_dir or "_qc"
    os.makedirs(out_dir, exist_ok=True)
    cols = 3
    cw, ch = 336, 596
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cw + 8) + 8, rows * (ch + 12) + 8), (10, 8, 6))
    sd = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(frames):
        x = 8 + (i % cols) * (cw + 8)
        y = 8 + (i // cols) * (ch + 12)
        sheet.paste(im, (x, y))
        sd.text((x + 6, y + 2), f"{t}s", fill=(255, 190, 90))
    sheet_path = os.path.join(out_dir, "_layout_sheet.jpg")
    sheet.save(sheet_path, quality=88)

    for msg in issues:
        print("  [issue]", msg)
    print(f"Layout check: {len(issues)} masalah | sheet: {sheet_path}")
    return {"issues": issues, "times": list(times), "sheet": sheet_path}
