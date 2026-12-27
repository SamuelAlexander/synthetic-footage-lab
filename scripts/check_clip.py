# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Check a painted clip against its layout.

    uv run scripts/check_clip.py LAYOUT_DIR CLIP.mp4 [--boxes BOXES.jsonl] [--every 2] [--crop X0,Y0,X1,Y1 --ct T0,T1]

LAYOUT_DIR holds truth.json (from layout.sh). Prints the length and how far the still background moves (3 px or less is fine), and writes
CLIP_sheet.jpg, a frame every 0.25 s with the layout's boxes: read it for extra people, missing hands and things that change.

--boxes   what your own detector found in the clip, a line of JSON per frame you ran: {"t": 1.25, "boxes": [[x0, y0, x1, y1], ...]}, with t in
          seconds and the corners as fractions of the picture (0 to 1). For each person it prints the share of frames where a box of yours
          overlaps the layout's box at IoU 0.5 or more.
--crop    with --ct writes CLIP_event.jpg, every frame of that part and time window, to read an event's time by eye.

This checks the clip. It is never the accuracy of an app.
"""
import argparse, json
from pathlib import Path
import cv2, numpy as np
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("ref", metavar="LAYOUT_DIR"); ap.add_argument("clip", metavar="CLIP.mp4")
ap.add_argument("--boxes"); ap.add_argument("--every", type=int, default=2, help="with --boxes: score every Nth layout frame"); ap.add_argument("--crop"); ap.add_argument("--ct")
a = ap.parse_args(); T = json.loads((Path(a.ref) / "truth.json").read_text()); W, H = T["size"]; fps = T["fps"]
cap = cv2.VideoCapture(a.clip); cf = cap.get(5); F = []
while True:
    ok, im = cap.read()
    if not ok: break
    F.append(cv2.resize(im, (W, H)) if im.shape[1] != W else im)
print(f"{Path(a.clip).name}: {len(F)} frames at {cf:g} fps = {len(F) / cf:.2f} s (layout {len(T['frames']) / fps:.2f} s)")
at = lambda i: F[min(round(i / fps * cf), len(F) - 1)]
if a.crop:
    x0, y0, x1, y1 = (float(v) for v in a.crop.split(",")); t0, t1 = (float(v) for v in a.ct.split(",")); cs = []
    for j in range(round(t0 * cf), round(t1 * cf)):
        c = cv2.resize(F[j][int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)], (300, int(300 * (y1 - y0) * H / ((x1 - x0) * W)))); cv2.putText(c, f"{j / cf:.2f}", (6, 22), 0, .7, (255, 255, 255), 2); cs.append(c)
    while len(cs) % 6: cs.append(cs[-1] * 0)
    cv2.imwrite(a.clip[:-4] + "_event.jpg", np.vstack([np.hstack(cs[i:i + 6]) for i in range(0, len(cs), 6)]))
# still background: corners outside every layout box (grown), tracked from frame 0
m = np.full((H, W), 255, np.uint8)
for fr in T["frames"]:
    for b in fr["boxes"].values(): cv2.rectangle(m, (int(b[0] * W) - 25, int(b[1] * H) - 25), (int(b[2] * W) + 25, int(b[3] * H) + 25), 0, -1)
g0 = cv2.cvtColor(F[0], cv2.COLOR_BGR2GRAY); p0 = cv2.goodFeaturesToTrack(g0, 200, .01, 12, mask=m); sh = []
for f in F[::6]:
    p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), p0, None, winSize=(31, 31)); sh.append(float(np.median(np.linalg.norm((p1 - p0)[st == 1], axis=-1))))
print(f"  background shift, median of {len(p0)} points: worst {max(sh):.2f} px, end {sh[-1]:.2f} px")
tiles = []
for i in range(0, len(T["frames"]), max(round(fps / 4), 1)):
    im = at(i).copy()
    for n, b in T["frames"][i]["boxes"].items(): p = (int(b[0] * W), int(b[1] * H)); cv2.rectangle(im, p, (int(b[2] * W), int(b[3] * H)), (0, 200, 255), 1); cv2.putText(im, n, (p[0] + 3, max(p[1] - 5, 14)), 0, .55, (0, 200, 255), 1)
    cv2.putText(im, f"{i / fps:.2f} s", (12, H - 14), 0, .9, (0, 0, 0), 5); cv2.putText(im, f"{i / fps:.2f} s", (12, H - 14), 0, .9, (255, 255, 255), 2); tiles.append(cv2.resize(im, (640, 360), interpolation=cv2.INTER_AREA))
tiles += [tiles[0] * 0] * (-len(tiles) % 4); out = str(Path(a.clip).with_suffix("")) + "_sheet.jpg"; cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)])); print("  look at", out)
if not a.boxes: raise SystemExit


def iou(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]); i = max(w, 0) * max(h, 0)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i or 1)


rows = [json.loads(l) for l in open(a.boxes) if l.strip()]; S = {n: [] for n in T["people"]}; extra = []
for i in range(0, len(T["frames"]), a.every):
    r = min(rows, key=lambda r: abs(r["t"] - i / fps))
    if abs(r["t"] - i / fps) > .5 / fps: continue                          # your app didn't run on this frame
    used = set()
    for n in S:
        if n not in T["frames"][i]["boxes"]: continue
        v, k = max(((iou(x, T["frames"][i]["boxes"][n]), k) for k, x in enumerate(r["boxes"]) if k not in used), default=(0, -1)); S[n].append(v >= .5)
        if v >= .5: used.add(k)
    extra.append(len(r["boxes"]) - len(used))
for n, v in S.items(): print(f"  {n:10s} found in {sum(v)} of {len(v)} frames")
print(f"  boxes that match nobody: in {sum(e > 0 for e in extra)} of {len(extra)} frames")
