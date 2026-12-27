# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""layout.py's frames to a reference clip, truth and a look sheet:  uv run layout_pack.py OUT_DIR

ref.mp4     what the video model gets
truth.json  size, fps, people, events, frames[i] = t, boxes (visible part, in fractions of the picture), vis (pixels), scene (what step(t) returned)
sheet.jpg   a frame every 0.5 s with its boxes and time
Stops if a frame is missing. Prints how large each figure is and how long it is seen."""
import json, subprocess, sys
from pathlib import Path
import cv2, numpy as np
if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"): sys.exit(__doc__ if len(sys.argv) != 2 else print(__doc__))
D = Path(sys.argv[1]).expanduser(); w = json.loads((D / "world.json").read_text()); fps = w["fps"]; W, H = w["size"]; N = len(w["frames"]); fr, T = [], []
gone = [f for f in range(N) for k in ("rgb", "mask") if not (D / k / f"{f:04d}.png").exists()]
if gone: sys.exit(f"{len(gone)} frames missing, first {gone[0]}: see {D}/render.log")
for f in range(N):
    m = np.rint(cv2.imread(str(D / "mask" / f"{f:04d}.png"))[:, :, 0].astype(float) / 255 * 20).astype(int); boxes, vis = {}, {}
    for n, i in w["ids"].items():
        ys, xs = np.nonzero(m == i)
        if n == "_unused" or len(xs) < 12: continue
        boxes[n] = [round(float(v), 5) for v in (xs.min() / W, ys.min() / H, (xs.max() + 1) / W, (ys.max() + 1) / H)]; vis[n] = len(xs)
    fr.append(dict(t=round(f / fps, 4), boxes=boxes, vis=vis, scene={k: v for k, v in w["frames"][f].items() if k not in ("f", "t")}))
    if f % (fps // 2) == 0 or f == N - 1:
        im = cv2.imread(str(D / "rgb" / f"{f:04d}.png"))
        for n, b in boxes.items(): p = (int(b[0] * W), int(b[1] * H)); cv2.rectangle(im, p, (int(b[2] * W), int(b[3] * H)), (0, 200, 255), 2); cv2.putText(im, n, (p[0] + 4, max(p[1] - 6, 16)), 0, .6, (0, 0, 200), 2)
        cv2.putText(im, f"{f / fps:.2f} s", (12, H - 16), 0, .9, (0, 0, 0), 5); cv2.putText(im, f"{f / fps:.2f} s", (12, H - 16), 0, .9, (255, 255, 255), 2); T.append(cv2.resize(im, (640, 360), interpolation=cv2.INTER_AREA))
T += [T[0] * 0] * (-len(T) % 3); cv2.imwrite(str(D / "sheet.jpg"), np.vstack([np.hstack(T[i:i + 3]) for i in range(0, len(T), 3)]))
(D / "truth.json").write_text(json.dumps(dict(size=[W, H], fps=fps, scene=w["scene"], people=w["people"], events=w["events"], camera=w["camera"], frames=fr)))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(D / "rgb" / "%04d.png"), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(D / "ref.mp4")], check=True)
print(f"{w['scene']}: {N} frames, {N / fps:.2f} s, {len(w['people'])} people")
for n in w["ids"]:
    if n == "_unused": continue
    b = [x["boxes"][n] for x in fr if n in x["boxes"]]; hs = [(q[3] - q[1]) * H for q in b]; ws = [(q[2] - q[0]) * W for q in b]
    print(f"  {n:10s} seen {len(b)}/{N} frames, height {min(hs, default=0):.0f} to {max(hs, default=0):.0f} px, width {min(ws, default=0):.0f} to {max(ws, default=0):.0f} px")
for e in w["events"]: print(f"  event {e['name']} at {e['t']} s")
