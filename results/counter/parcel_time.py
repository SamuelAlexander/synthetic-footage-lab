# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""When does the parcel stand still? Finds the parcel's far right part (as it looks at 3.0 s) in every frame from 2.0 to 3.3 s.
    uv run parcel_time.py CLIP.mp4"""
import sys, cv2, numpy as np
c = cv2.VideoCapture(sys.argv[1]); F = []
while True:
    ok, f = c.read()
    if not ok: break
    F.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
x0, y0, x1, y1 = 690, 290, 790, 345; t = F[72][y0:y1, x0:x1]; pos = {}
for i in range(48, 80):
    r = cv2.matchTemplate(F[i][y0 - 60:y1 + 60, x0 - 80:x1 + 80], t, cv2.TM_CCOEFF_NORMED); _, s, _, (mx, my) = cv2.minMaxLoc(r)
    ex = lambda a, b, d: 0 if a + d - 2 * b == 0 else .5 * (a - d) / (a - 2 * b + d)
    dx = ex(r[my, mx - 1], r[my, mx], r[my, mx + 1]) if 0 < mx < r.shape[1] - 1 else 0; dy = ex(r[my - 1, mx], r[my, mx], r[my + 1, mx]) if 0 < my < r.shape[0] - 1 else 0
    pos[i] = (mx + dx - 80, my + dy - 60, s)
for i, (x, y, s) in pos.items(): print(f"{i / 24:.2f} s  {x:+6.1f} {y:+6.1f} px  match {s:.2f}")
still = next(i for i in pos if all(np.hypot(*pos[j][:2]) <= 1 for j in pos if i <= j <= 79)); print(f"within 1 px of its place at 3.0 s from {still / 24:.2f} s on (to 3.29 s)")
t2 = F[90][300:345, 700:770]; far = []                                                  # after the hand is gone: the same face of the parcel, 3.75 s against every later frame
for i in range(84, len(F)):
    r = cv2.matchTemplate(F[i][280:365, 680:790], t2, cv2.TM_CCOEFF_NORMED); _, _, _, (mx, my) = cv2.minMaxLoc(r); far.append(float(np.hypot(mx - 20, my - 20)))
print(f"from 3.50 s to the end it moves {max(far):.0f} px at most, in whole pixels")
