"""Dynamism audit for any video: is there a hook, does something move all the time, how fast are the cuts?

Measures frame-to-frame change (motion energy) on a small grayscale copy of the video, finds cuts, and flags:
  - weak hook: first second calmer than the rest of the video
  - static stretches: runs longer than --max-static seconds with almost no change
  - slow cutting: average shot longer than --max-shot seconds
Text overlays count as motion too; use --region to measure only the 3D area (fractions x0,y0,x1,y1).

  python3 audit_motion.py video.mp4
  python3 audit_motion.py video.mp4 --region 0,0.23,1,0.56 --plot energy.png --json
  python3 audit_motion.py --test
Exit code 1 when anything is flagged (use it as a gate before publishing).
"""
import argparse
import json
import subprocess
import sys

W, H = 72, 128  # analysis size; enough to see motion, fast to decode
BARS = "▁▂▃▄▅▆▇█"


def read_energy(path, region=None):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                            "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip()
    num, den = probe.split("/")
    fps = float(num) / float(den)
    vf = f"scale={W}:{H},format=gray"
    if region:
        x0, y0, x1, y1 = region
        vf = f"crop=iw*{x1 - x0}:ih*{y1 - y0}:iw*{x0}:ih*{y0}," + vf
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    import numpy as np
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, H, W).astype(np.float32)
    energy = [0.0] + [float(v) for v in (np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2)) / 2.55)]  # % of full scale
    return energy, fps


def analyze(energy, fps, static_thr=0.35, cut_thr=4.0, max_static=0.8, max_shot=3.5, hook_window=1.0):
    n = len(energy)
    dur = n / fps
    srt = sorted(energy[1:]) or [0.0]
    median = srt[len(srt) // 2]
    cuts = []
    for i in range(max(1, round(0.25 * fps)), n):  # a cut: a jump well above the local median; the opening burst is not a cut
        around = sorted(energy[max(1, i - 6):i] + energy[i + 1:i + 7]) or [0.0]
        if energy[i] > cut_thr and energy[i] > 2.0 * max(around[len(around) // 2], 0.5):
            if not cuts or i - cuts[-1] > 0.25 * fps:  # a camera whip right after a cut is the same cut
                cuts.append(i)
    bounds = [0] + cuts + [n]
    shots = [(b - a) / fps for a, b in zip(bounds, bounds[1:]) if b > a]
    statics, run = [], None
    for i in range(1, n + 1):
        still = i < n and energy[i] < static_thr
        if still and run is None:
            run = i
        elif not still and run is not None:
            if (i - run) / fps >= max_static:
                statics.append((round(run / fps, 2), round(i / fps, 2)))
            run = None
    k = max(2, round(hook_window * fps))
    hook = sum(energy[1:k]) / max(1, k - 1)
    rest = sorted(e for i, e in enumerate(energy) if i >= k and i not in cuts) or [0.0]
    rest_mean = rest[len(rest) // 2]  # typical (median) energy after the hook, cuts excluded
    moving = sum(e >= static_thr for e in energy[1:]) / max(1, n - 1)
    flags = []
    if hook < max(rest_mean, static_thr):
        flags.append(f"weak hook: first {hook_window:.0f}s energy {hook:.2f} < typical {rest_mean:.2f}. Start mid-action, burst, or slam in on frame 1")
    for a, b in statics:
        flags.append(f"static {a:.2f}–{b:.2f}s ({b - a:.1f}s): add camera drift, secondary motion or a cut")
    avg_shot = sum(shots) / len(shots)
    if avg_shot > max_shot:
        flags.append(f"slow cutting: average shot {avg_shot:.1f}s > {max_shot}s. Cut on every new idea or punch in")
    per_second = [sum(energy[int(s * fps):int((s + 1) * fps)]) / max(1, len(energy[int(s * fps):int((s + 1) * fps)]))
                  for s in range(int(dur + 0.999))]
    top = max(per_second) or 1
    return {
        "duration": round(dur, 2), "fps": round(fps, 3), "median_energy": round(median, 3), "hook_energy": round(hook, 3),
        "rest_energy": round(rest_mean, 3), "moving_share": round(moving, 3), "cuts": [round(c / fps, 2) for c in cuts],
        "avg_shot": round(avg_shot, 2), "longest_shot": round(max(shots), 2), "static": statics,
        "per_second": "".join(BARS[min(7, int(v / top * 7.999))] for v in per_second), "flags": flags,
    }


def plot(energy, fps, report, out):
    from PIL import Image, ImageDraw
    w, h, pad = 1200, 300, 20
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    top = max(max(energy), 1e-6)
    x = lambda sec: pad + sec * fps / len(energy) * (w - 2 * pad)  # noqa: E731
    for a, b in report["static"]:
        d.rectangle([x(a), pad, x(b), h - pad], fill="#FDE2E2")
    for c in report["cuts"]:
        d.line([x(c), pad, x(c), h - pad], fill="#E9A23B", width=2)
    d.line([(x(i / fps), h - pad - min(e, top) / top * (h - 2 * pad)) for i, e in enumerate(energy)], fill="#0E5F66", width=2)
    d.text((pad, 2), f"motion energy  |  cuts (amber)  |  static runs (red)  |  {report['duration']}s", fill="#11292B")
    img.save(out)


def test():
    fps = 10
    lively = [0.0] + [2.0] * 9 + [1.0] * 10 + [30.0] + [1.0] * 9
    r = analyze(lively, fps)
    assert r["flags"] == [] and r["cuts"] == [2.0], r
    dull = [0.0] + [0.1] * 9 + [1.0] * 5 + [0.1] * 15
    r = analyze(dull, fps)
    assert any(f.startswith("weak hook") for f in r["flags"]), r["flags"]
    assert any(f.startswith("static 1.50") for f in r["flags"]), r["flags"]
    assert any(f.startswith("slow cutting") for f in analyze([0.0] + [1.0] * 59, fps)["flags"])
    print("audit ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", nargs="?")
    ap.add_argument("--region", help="x0,y0,x1,y1 fractions of the frame to measure (e.g. skip captions)")
    ap.add_argument("--static", type=float, default=0.35, help="energy below this is 'nothing moves' (%% of full scale)")
    ap.add_argument("--max-static", type=float, default=0.8, help="longest allowed still run (s)")
    ap.add_argument("--max-shot", type=float, default=3.5, help="longest allowed average shot (s)")
    ap.add_argument("--plot", help="write an energy chart PNG")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return test()
    if not a.video:
        ap.error("give a video")
    region = tuple(float(x) for x in a.region.split(",")) if a.region else None
    energy, fps = read_energy(a.video, region)
    r = analyze(energy, fps, a.static, max_static=a.max_static, max_shot=a.max_shot)
    if a.plot:
        plot(energy, fps, r, a.plot)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"{a.video}: {r['duration']}s @ {r['fps']}fps")
        print(f"  per second  {r['per_second']}")
        print(f"  hook {r['hook_energy']} vs typical {r['rest_energy']} | moving {r['moving_share']:.0%} of frames")
        print(f"  cuts {len(r['cuts'])} | avg shot {r['avg_shot']}s | longest {r['longest_shot']}s")
        print("\n".join(f"  ! {f}" for f in r["flags"]) or "  ok: hook, constant motion and cut rhythm within targets")
    return 1 if r["flags"] else 0


if __name__ == "__main__":
    sys.exit(main())
