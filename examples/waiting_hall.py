# Sitting, stooping, putting a thing on the floor, turning round (all with pose()), and a prop built from parts.
# Waiting hall: a traveler sets a backpack on the floor beside a bench at 2.0 s and leaves; another person stays seated. 5 s.
DUR = 5.0
DOWN = 2.0

# Room
box("floor", (16, 16, .1), (0, 0, -.05), (.56, .55, .53))
box("back wall", (16, .1, 3.6), (0, 2.3, 1.8), (.66, .63, .56))
box("skirting", (16, .04, .14), (0, 2.23, .07), (.25, .22, .20))
box("left wall", (.1, 12, 3.6), (-2.9, 0, 1.8), (.52, .57, .60))
# Bench: seat top at .48 m, x from -1.15 to .85
wood, steel = (.45, .29, .17), (.22, .23, .25)
box("seat", (2.0, .46, .06), (-.15, .02, .45), wood)
box("backrest", (2.0, .06, .34), (-.15, .29, .78), wood)
for i, x in enumerate((-1.05, .75)):
    box(f"leg{i}", (.07, .40, .42), (x, .02, .21), steel)
    box(f"post{i}", (.06, .05, .50), (x, .29, .62), steel)

# Backpack (green), all parts owned by "bag"
green, dgreen = (.10, .62, .28), (.05, .36, .18)
def part(kind, name, rgb, scale, **kw):
    o = add(kind, name, rgb, "bag", **kw); o.scale = scale; return o
body = part("uv_sphere", "bag_body", green, (.165, .105, .225), radius=1, segments=40, ring_count=20); boxy(body, .55)
pocket = part("uv_sphere", "bag_pocket", dgreen, (.125, .05, .115), radius=1, segments=32, ring_count=16); boxy(pocket, .6)
handle = part("torus", "bag_handle", dgreen, (1, 1, 1), major_radius=.048, minor_radius=.011)
handle.rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)

traveler = Figure("traveler", (.85, .16, .12), 1.74, 1.0)
sitter = Figure("sitter", (.14, .32, .88), 1.68, .96, long_hair=True)

start, stop, gone = V((3.45, -.15, 0)), V((1.90, -.15, 0)), V((4.90, -.45, 0))
come = Walk([(0, 1.4, start, stop)])
leave = Walk([(2.75, 4.85, stop, gone)])
spot = V((1.37, -.40, .225))                 # bag centre when standing on the floor
UP = V((0, 0, .345))                         # wrist above the bag centre while holding the handle

camera((.55, -4.7, 2.25), (.55, 0, .72), 30)
light((0, -.8, 3.3), 2.0, 130); light((2.8, -2.6, 3.2), 2.5, 80); light((-2.2, -2, 3.2), 2.5, 60)
events += [dict(name="bag_down", who="traveler", t=DOWN)]


def step(t):
    down = V((0, 0, -1))
    carried = lambda c: V((c.x, c.y - .31, .90))                        # left hand, on the camera side
    if t < 1.4:                                                         # walks in, facing -x
        c = come.at(t)[0]; w = carried(c); bag = w - UP
        traveler.walk(come, t, {"L": w}, hdir={"L": down}, grip={"L": "pinch"})
    elif t < 2.75:                                                      # stoops, sets down, lets go, rises, turns
        s = mj(t, 1.4, DOWN) - mj(t, 2.12, 2.65)                        # how far bent over
        yaw = math.pi + math.pi * mj(t, 2.35, 2.75)                     # turns by way of facing the camera
        w = carried(stop).lerp(spot + UP, mj(t, 1.4, DOWN))
        bag = w - UP if t < DOWN else spot
        f = V((math.cos(yaw), math.sin(yaw), 0)); r = V((f.y, -f.x, 0))
        side = lambda g: stop + r * g * .27 + f * .03 + V((0, 0, .90))  # hanging arms, as walk() has them
        left = w if t < 2.08 else (spot + UP).lerp(side(-1), mj(t, 2.08, 2.55))
        traveler.pose(stop, yaw, .91 - .30 * s, {"L": left, "R": side(1)}, None, .04 + .62 * s,
                      hdir={"L": down, "R": down}, grip={"L": "pinch" if t < 2.08 else "flat"}, nod=.6 * s)
    else:                                                               # walks away to the right, empty handed
        bag = spot
        traveler.walk(leave, t)
    body.location = bag; pocket.location = bag + V((0, -.095, -.06)); handle.location = bag + V((0, 0, .245))

    b = .004 * math.sin(2 * t)                                          # seated, hands on the thighs, a slow glance
    x = -.65
    sitter.pose(V((x, .04, 0)), -math.pi / 2, .60 + b,
                {"L": V((x + .14, -.24, .66 + b)), "R": V((x - .14, -.24, .66 + b))},
                {"L": V((x + .12, -.44, .06)), "R": V((x - .12, -.44, .06))},
                -.02, look=-math.pi / 2 - .35 * (mj(t, .5, 1.3) - mj(t, 3.6, 4.4)), hdir={"L": V((0, -1, -.15)), "R": V((0, -1, -.15))}, nod=.15)
    return dict(bag=[round(v, 3) for v in bag], bag_state="carried" if t < DOWN else "on floor")
