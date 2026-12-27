# Example scene: five plain figures at two ticket gates, 8 s, two of them on a single ticket. The clip at the top of the README was painted over it. Run: scripts/layout.sh examples/gate.py OUT
# Camera 3.2 m up, 1.9 m before the gate line, looking about 40 degrees down.
# x across the gates, y the walking direction, the gate line is y = 0. Lane 1 (left) is x -0.6, lane 2 (right) x +0.6.
DUR = 8.0
PITCH, CAB, TOP, READ = 1.2, .30, 1.0, -.62             # cabinet spacing, width, height; the card readers sit at y = READ

# --- the place: every edge filled ---
box("floor", (16, 20, .1), (0, 3, -.05), (.60, .60, .58))
WALL, DARK = (.74, .73, .70), (.36, .38, .40)
for s in (-1, 1):
    box(f"side{s}", (.12, 9.0, 3.6), (s * 3.55, -.9, 1.8), WALL); box(f"skirt{s}", (.14, 9.0, .14), (s * 3.55, -.9, .07), DARK)
    box(f"front{s}", (2.0, .25, 3.6), (s * 2.6, 3.7, 1.8), WALL); box(f"fskirt{s}", (2.0, .28, .14), (s * 2.6, 3.7, .07), DARK)      # the opening between them is 3.2 m wide
box("far", (16, .12, 3.6), (0, 6.6, 1.8), (.55, .62, .63)); box("farskirt", (16, .16, .14), (0, 6.6, .07), DARK)
for i in range(-2, 3):
    x = i * PITCH
    box(f"cab{i}", (CAB, 1.5, TOP), (x, 0, TOP / 2), (.52, .54, .56)); box(f"cabtop{i}", (CAB + .02, 1.52, .035), (x, 0, TOP + .0175), (.20, .22, .24))
    box(f"reader{i}", (.17, .20, .03), (x, READ, TOP + .05), (.12, .30, .62)); box(f"strip{i}", (.05, .42, .02), (x, -.18, TOP + .045), (.92, .95, .95))
for s in (-1, 1): box(f"rail{s}", (.92, .08, TOP), (s * (2.4 + .15 + .45), 0, TOP / 2), (.66, .72, .74))
flaps = {}                                              # paddles hinged on the cabinets' edges; the outer lanes stay shut
for n, x in (("out1", -1.8), ("lane1", -.6), ("lane2", .6), ("out2", 1.8)):
    for s in (-1, 1): flaps[n, s] = (box(f"flap_{n}{s}", (.40, .035, .62), (x + s * .24, 0, .62), (.60, .84, .88)), x + s * .44, s)


class Path:
    """A smooth way through (t, x, y) points with planted feet, also round a bend."""
    def __init__(s, pts, step=.62, foot=0):
        s.step, s.foot, s.T = step, foot, []
        n = len(pts); m = [None] * n; k = lambda i, j, c: (pts[j][c] - pts[i][c]) / (pts[j][0] - pts[i][0])
        for i in range(n): a, b = max(i - 1, 0), min(i + 1, n - 1); m[i] = (k(a, b, 1), k(a, b, 2))
        s.q = []; t = pts[0][0]; L = 0; i = 0; old = None
        while t <= pts[-1][0] + 1e-9:
            while i < n - 2 and t > pts[i + 1][0]: i += 1
            t0, t1 = pts[i][0], pts[i + 1][0]; h = t1 - t0; u = (t - t0) / h; H = (2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2)
            p = [H[0] * pts[i][c] + H[1] * h * m[i][c - 1] + H[2] * pts[i + 1][c] + H[3] * h * m[i + 1][c - 1] for c in (1, 2)]
            if old: L += math.hypot(p[0] - old[0], p[1] - old[1])
            s.q.append((t, L, p[0], p[1])); old = p; t += .01
    def _find(s, v, c):
        a, b = 0, len(s.q) - 1
        if v <= s.q[0][c]: return 0
        while b - a > 1:
            m = (a + b) // 2
            if s.q[m][c] <= v: a = m
            else: b = m
        return a
    def spot(s, L):
        i = min(max(s._find(L, 1), 3), len(s.q) - 5); a, b = s.q[i - 3], s.q[i + 4]; j = s._find(L, 1); q, r = s.q[j], s.q[min(j + 1, len(s.q) - 1)]
        w = 0 if r[1] == q[1] else min(max((L - q[1]) / (r[1] - q[1]), 0), 1); over = min(L - s.q[0][1], 0) + max(L - s.q[-1][1], 0)
        d = V((b[2] - a[2], b[3] - a[3], 0)).normalized(); return V((q[2] + (r[2] - q[2]) * w, q[3] + (r[3] - q[3]) * w, 0)) + d * over, d
    def at(s, t):
        i = s._find(t, 0); r = s.q[min(i + 1, len(s.q) - 1)]; L = s.q[i][1] + (r[1] - s.q[i][1]) * min(max((t - s.q[i][0]) / .01, 0), 1); st = s.step
        x = L / st; k = int(x); fr = x - k; feet = {}
        for side, sg, par in (("L", -1, s.foot), ("R", 1, 1 - s.foot)):
            if k % 2 == par: e = mj(fr, .1, .9); g = (k - .5 + 2 * e) * st; z = .06 + .09 * math.sin(math.pi * e)
            else: g, z = (k + .5) * st, .06
            p, d = s.spot(g); feet[side] = p + V((d.y, -d.x, 0)) * sg * .085 + V((0, 0, z))
        c, d = s.spot(L); return c, math.atan2(d.y, d.x), feet, math.sin(math.pi * x) * (1 if s.foot == 0 else -1), fr


def mk(name, rgb, stature, build, legs, lane, cross, v, turn, tap, foot=0, wob=.0, hair=(.10, .08, .07), step=.62, **kw):
    """cross: when the body passes the gate line. v: walking speed. turn: -1 left or +1 right after the opening."""
    x = -.6 if lane == "lane1" else .6; f = Figure(name, rgb, stature, build, legs, **kw); f.hair.data.materials.clear(); f.hair.data.materials.append(mat("h_" + name, hair))
    slow = .30 / v if tap else .12 / v                  # a little slower at the reader
    P = [(cross - slow - 3.6 / v, x + wob, -4.4), (cross - slow - 1.7 / v, x + wob, -2.1), (cross - slow * .55 - .62 / v, x + wob * .5, -.74), (cross, x, 0), (cross + 1.3 / v, x - wob, 1.4),
         (cross + 3.2 / v, x + turn * .35, 3.2), (cross + 4.5 / v, x + turn * 1.15, 4.3), (cross + 6.1 / v, x + turn * 2.75, 4.95), (cross + 10.5 / v, x + turn * 7.2, 5.1)]
    return dict(f=f, p=Path(P, step * stature / 1.72, foot), lane=lane, cross=cross, tap=cross - .62 / v - .12 if tap else None, build=build, k=stature / 1.72)


who = dict(
    green=mk("green", (.10, .70, .25), 1.74, 1.16, (.30, .22, .14), "lane1", 1.00, 1.05, -1, True, 0, .02, (.62, .62, .62)),
    yellow=mk("yellow", (.96, .78, .10), 1.72, .98, (.10, .10, .12), "lane2", 2.90, 1.10, 1, True, 1, -.03),
    blue=mk("blue", (.12, .32, .90), 1.75, .95, (.70, .62, .45), "lane2", 3.46, 1.10, 1, False, 0, .04, (.30, .18, .10)),
    red=mk("red", (.86, .12, .14), 1.66, .92, (.25, .35, .60), "lane1", 5.05, 1.12, -1, True, 1, .03, (.55, .38, .18)),
    purple=mk("purple", (.55, .20, .75), 1.80, 1.14, (.14, .16, .20), "lane1", 5.72, 1.10, -1, True, 0, -.02))
bob = add("uv_sphere", "bun", (.10, .08, .07), "yellow", radius=1, segments=20, ring_count=12)
tail = add("uv_sphere", "pony", (.55, .38, .18), "red", radius=1, segments=20, ring_count=12)
pack = boxy_pack = add("uv_sphere", "pack", (.10, .42, .45), "blue", radius=1, segments=32, ring_count=20); boxy(pack, .45)
tote = box("tote", (.12, .34, .36), (0, 0, 0), (.85, .80, .68), owner="green")
bag = add("uv_sphere", "sbag", (.42, .20, .10), "yellow", radius=1, segments=24, ring_count=16); boxy(bag, .5)
phone = {n: box("ph_" + n, (.072, .148, .012), (0, 0, 0), (.05, .05, .06), owner=n) for n in ("blue", "yellow", "purple", "red", "green")}

camera((0, -1.9, 3.2), (0, 0, 1.6), 16.2)
light((0, -1.5, 3.55), 3.0, 170); light((-2.0, 1.8, 3.5), 2.2, 90); light((2.0, 1.8, 3.5), 2.2, 90); light((0, 5.2, 3.4), 3.0, 110); light((0, -4.5, 3.4), 3.0, 90)
OPEN = {"lane1": [(who["green"]["tap"] + .12, 1.75), (who["red"]["tap"] + .12, 6.45)], "lane2": [(who["yellow"]["tap"] + .12, 4.15)]}
for n, w in who.items():
    events += [dict(name="cross", who=n, lane=w["lane"], t=w["cross"])] + ([dict(name="tap", who=n, lane=w["lane"], t=round(w["tap"], 3))] if w["tap"] else [])


def step(t):
    out = {}
    for n, w in who.items():
        f, k, b = w["f"], w["k"], w["build"]; c, yaw, feet, sw, fr = w["p"].at(t); fw = V((math.cos(yaw), math.sin(yaw), 0)); r = V((fw.y, -fw.x, 0)); up = V((0, 0, 1))
        c = c + r * .018 * sw; hip = (.905 + .016 * math.cos(2 * math.pi * fr + math.pi)) * k; H, D = {}, {}
        for side, g in (("L", 1), ("R", -1)):
            H[side] = c - r * g * .27 * b + fw * (.03 + g * sw * (.20 if n != "purple" else .13)) + up * (.90 * k); D[side] = V((0, 0, -1)) + fw * .2
        look, nod = yaw, 0.0; ph = None
        if w["tap"] is not None:                        # the right hand carries a phone or card to the reader and back
            e = mj(t, w["tap"] - .55, w["tap"] - .06) - mj(t, w["tap"] + .16, w["tap"] + .62); rx = 0.0 if w["lane"] == "lane1" else PITCH
            at = V((rx - .05, READ - .13, TOP + .14)); H["R"] = H["R"].lerp(at, e); D["R"] = D["R"].normalized().lerp(V((.25, 1, -.25)), e); nod = .5 * e; look = yaw - .25 * e
            ph = H["R"] + D["R"].normalized() * .13 - up * .015
        if n == "blue":                                 # reads the phone while walking
            q = mj(t, 4.6, 5.4); H["R"] = (c + fw * .30 + r * .08 + up * 1.16 * k).lerp(H["R"], q); D["R"] = (fw * .6 - r * .5 + up * .35).lerp(D["R"], q); nod = .8 * (1 - q); ph = H["R"] + D["R"].normalized() * .13
        if n == "green": H["L"] = c - r * .29 * b + up * .80 * k; tote.location = H["L"] - up * .30 + fw * .02 * sw; tote.rotation_quaternion = Quaternion(up, yaw - math.pi / 2)
        f.pose(c, yaw, hip, H, feet, .05 + .03 * nod, look=look, hdir=D, nod=nod)
        phone[n].location = ph; phone[n].rotation_quaternion = V((0, 1, 0)).rotation_difference(D["R"].normalized())
        h = f.head.location
        if n == "yellow": bob.location = h - fw * .12 - up * .01; bob.scale = (.055, .055, .055); bag.location = c - r * .27 * b - fw * .03 + up * .98; bag.scale = (.15, .07, .13); bag.rotation_quaternion = Quaternion(up, yaw)
        if n == "red": tail.location = h - fw * .13 - up * .08 + r * .015 * sw; tail.scale = (.04, .035, .13)
        if n == "blue": pack.location = c - fw * .19 + up * 1.20 * k; pack.scale = (.09, .15, .22); pack.rotation_quaternion = Quaternion(up, yaw)
        out[n] = dict(at=[round(v, 3) for v in c], head=[round(v, 3) for v in h])
    for (n, s), (o, hx, _) in flaps.items():
        a = sum(mj(t, t0, t0 + .32) - mj(t, t1, t1 + .40) for t0, t1 in OPEN.get(n, [])); th = a * math.pi / 2 * .97          # swings away from the walker
        o.location = (hx - s * .20 * math.cos(th), .20 * math.sin(th), .62); o.rotation_quaternion = Quaternion((0, 0, 1), -s * th)
    out["lanes_open"] = {n: round(sum(mj(t, t0, t0 + .32) - mj(t, t1, t1 + .40) for t0, t1 in OPEN[n]), 2) for n in OPEN}
    return out
