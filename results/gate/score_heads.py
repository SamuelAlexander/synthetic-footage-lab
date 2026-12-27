"""The gate scene: when and how far apart two people pass on a single ticket, and how many heads a head detector found.
    python3 score_heads.py truth.json [HEADS.jsonl ...]        needs nothing but Python; free

truth.json is what `scripts/layout.sh examples/gate.py OUT` writes. HEADS.jsonl has a line for each frame at 12 a second, {"f": 0, "d": [[name, score,
x0, y0, x1, y1], ...]}, in pixels of the middle square of the picture at 640 x 640: that is what the ticket gate app looks at.
A head counts as found when a box with a score of 0.35 or more has its center on it. Looked at from the picture's lower edge to 2.5 m past the gate line."""
import json, math, sys
T = json.load(open(sys.argv[1])); W, H = T["size"]; M = T["camera"]["matrix"]; F = T["camera"]["lens"] / T["camera"]["sensor"] * W; k = 640 / H


def to(q):                                                                      # a point of the scene, in meters -> pixels of the picture
    d = [q[i] - M[i][3] for i in range(3)]; x, y, z = (sum(M[i][c] * d[i] for i in range(3)) for c in range(3)); return W / 2 - F * x / z, H / 2 + F * y / z


t = next(e["t"] for e in T["events"] if e["name"] == "cross" and e["who"] == "blue"); s = min(T["frames"], key=lambda f: abs(f["t"] - t))["scene"]
print(f"blue, the second person on the ticket, passes the gate line at {t:.2f} s; at that moment the two heads are {math.dist(s['yellow']['head'][:2], s['blue']['head'][:2]):.2f} m apart")
for name in sys.argv[2:]:
    per = {}
    for r in map(json.loads, open(name)):
        for who in T["people"]:
            q = T["frames"][2 * r["f"]]["scene"][who]["head"]
            if not -1.55 <= q[1] <= 2.5: continue
            x, y = to(q); rad = abs(to([q[0] + .13, q[1], q[2]])[0] - x); x -= (W - H) / 2
            if y > H - rad or not 0 <= x <= H: continue
            hit = any(b[0] == "head" and b[1] >= .35 and abs((b[2] + b[4]) / 2 - x * k) < rad * k and abs((b[3] + b[5]) / 2 - y * k) < 1.3 * rad * k for b in r["d"])
            c = per.setdefault(who, [0, 0]); c[0] += hit; c[1] += 1
    print(f"{name}: {sum(c[0] for c in per.values())} of {sum(c[1] for c in per.values())} heads found;", ", ".join(f"{w} {a} of {b}" for w, (a, b) in per.items()))
