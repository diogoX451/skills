"""Contact sheet + layout check for a rendered layer.

  python3 contact_sheet.py renders/shot/check                       # sheet from check frames
  python3 contact_sheet.py renders/shot/preview.mp4 --times 0.2,1,2.5 # sheet from a video
  python3 contact_sheet.py renders/shot --forbid 264-440 --forbid 1080-1920 --right 150
      -> also reads renders/shot/anchors.json and reports when a label point falls in a forbidden band,
         in the right margin (platform buttons) or off screen, with the seconds.
Exit code 1 when the layout check finds problems.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def layout_problems(data, forbid=(), right=0, pad=48):
    """forbid: [(y0, y1)] bands in px where labels must not sit (title, captions, UI). pad = half label height."""
    w, h, fps = data["width"], data["height"], data["fps"]
    out = []
    for a in data["anchors"]:
        last = min(round(a["end"] * fps) if a.get("end") is not None else len(a["points"]), len(a["points"]))
        cur, since = None, None
        for q in range(round(a["start"] * fps), last + 1):
            p = None
            if q < last:
                x, y = a["points"][q][:2]
                behind = len(a["points"][q]) > 2 and a["points"][q][2] < 0
                if behind or not (0 <= x <= w and 0 <= y <= h):
                    p = "off screen"
                elif any(y0 < y + pad and y - pad < y1 for y0, y1 in forbid):
                    p = "in a forbidden band"
                elif right and x > w - right:
                    p = "in the right margin"
            if p != cur:
                if cur:
                    out.append(f'"{a["text"]}" {since / fps:.2f}–{q / fps:.2f}s: {cur}')
                cur, since = p, q
    return out


def sheet(images, out, width=300, per_row=6):
    from PIL import Image
    ims = [Image.open(i).convert("RGB") for i in images]
    h = round(width * ims[0].height / ims[0].width)
    n = min(len(ims), per_row)
    m = Image.new("RGB", (width * n, h * -(-len(ims) // n)), "white")
    for i, im in enumerate(ims):
        m.paste(im.resize((width, h)), ((i % n) * width, (i // n) * h))
    m.save(out, quality=85)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", help="folder with frames/anchors.json, or a video file")
    ap.add_argument("--times", default="0.2,1,2,3", help="seconds to grab when source is a video")
    ap.add_argument("--forbid", action="append", default=[], help="y0-y1 px band where labels must not sit (repeatable)")
    ap.add_argument("--right", type=int, default=0, help="right margin in px reserved for UI")
    ap.add_argument("--out", help="sheet path (default <source>/sheet.jpg or <video>.sheet.jpg)")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        d = {"width": 1080, "height": 1920, "fps": 10, "anchors": [
            {"text": "A", "start": 0, "end": 1, "points": [[500, 900, 3]] * 3 + [[500, 300, 3]] * 4 + [[500, 900, 3]] * 3}]}
        assert layout_problems(d, [(264, 440)]) == ['"A" 0.30–0.70s: in a forbidden band'], layout_problems(d, [(264, 440)])
        assert layout_problems(d) == []
        return print("sheet ok")
    if not a.source:
        ap.error("give a folder or a video")
    src = Path(a.source)
    problems = []
    anchors = src / "anchors.json" if src.is_dir() else None
    if anchors and anchors.exists():
        bands = [tuple(int(v) for v in b.split("-")) for b in a.forbid]
        problems = layout_problems(json.loads(anchors.read_text(encoding="utf-8")), bands, a.right)
        print("\n".join(problems) or "layout ok")
    if src.is_dir():
        images = sorted([*src.glob("*.jpg"), *src.glob("*.png")])
        images = images if len(images) <= 24 else images[::max(1, len(images) // 12)][:12]
        out = Path(a.out) if a.out else src / "sheet.jpg"
    else:
        tmp = Path(tempfile.mkdtemp(prefix="sheet-"))
        images = []
        for i, t in enumerate(a.times.split(",")):
            f = tmp / f"{i:02d}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", str(src), "-frames:v", "1", str(f)], check=True)
            images.append(f)
        out = Path(a.out) if a.out else src.with_suffix(".sheet.jpg")
    images = [i for i in images if i.name != out.name]
    if images:
        print(f"sheet: {sheet(images, out)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
