# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Does fine detail fade during the counter clip? Variance of the Laplacian (higher is sharper) on parts of the picture that nothing passes in front of.
    uv run sharpness.py CLIP.mp4"""
import sys, cv2, numpy as np
c = cv2.VideoCapture(sys.argv[1]); F = []
while True:
    ok, f = c.read()
    if not ok: break
    F.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
n = len(F) // 5
for name, (x0, y0, x1, y1) in {"the clerk's face and hair": (765, 118, 830, 195), "wood, front of the counter": (700, 420, 920, 600), "wood, top of the counter": (850, 370, 960, 420)}.items():
    v = [cv2.Laplacian(f[y0:y1, x0:x1], cv2.CV_64F).var() for f in F]
    m = [np.mean(v[i:i + n]) for i in range(0, 5 * n, n)]
    print(f"{name}, x {x0} to {x1}, y {y0} to {y1}: mean of each second {' '.join(f'{x:.0f}' for x in m)}; lowest second {min(m) / m[0] - 1:+.0%}, last second {m[-1] / m[0] - 1:+.0%} against the first")
