# Example scene: a customer walks up to a counter and sets a parcel down in front of a clerk. 5 s. Run: scripts/layout.sh examples/counter.py OUT
DUR = 5.0
DOWN, LET_GO = 2.9, 3.1                                                    # the parcel touches the counter; the hands open

# Room. Fill every edge of the picture, or the video model invents something there.
box("floor", (12, 12, .1), (0, 0, -.05), (.55, .54, .52))
box("back wall", (12, .1, 3.4), (0, 2.6, 1.7), (.62, .60, .55)); box("side wall", (.1, 12, 3.4), (-3.2, 0, 1.7), (.55, .58, .60))
box("counter", (3.0, .60, .95), (0, 0, .475), (.45, .32, .22))
parcel = box("parcel", (.36, .26, .22), (0, 0, 0), (.80, .62, .30), owner="parcel")      # owner: gets its own box in truth.json

# People. One bright color each, so the prompt can say who is who.
clerk = Figure("clerk", (.15, .30, .85), 1.76, 1.04)
customer = Figure("customer", (.95, .78, .10), 1.68, .97, long_hair=True)
way = Walk([(0, 2.2, V((.3, -3.1, 0)), V((.3, -.72, 0)))])                 # moving from the first frame

camera((2.7, -3.0, 2.5), (.05, -.35, .95), 27)
light((0, -.5, 3.2), 1.8, 130); light((2.4, -2.6, 3.2), 2.5, 90); light((-2.2, -2, 3.2), 2.5, 70)
events += [dict(name="parcel_down", who="customer", t=DOWN)]


def step(t):
    c = way.at(t)[0]; carried = c + V((0, .40, 1.12)); spot = V((.3, -.08, .95 + .11))
    parcel.location = p = carried.lerp(spot, mj(t, 2.1, DOWN))
    hold = {"L": p + V((-.215, -.13, .02)), "R": p + V((.215, -.13, .02))}        # wrists beside the parcel, fingers forward
    away = {"L": c + V((-.27, .03, .88)), "R": c + V((.27, .03, .88))}; k = mj(t, LET_GO, 4.1)
    hands = {s: hold[s].lerp(away[s], k) for s in "LR"}; aim = V((0, 1, 0)).lerp(V((0, .15, -1)), k)
    customer.walk(way, t, hands, hdir={"L": aim, "R": aim}, lean=.04 + .10 * (mj(t, 2.1, DOWN) - mj(t, LET_GO, 4.1)))
    clerk.pose(V((.1 + .01 * math.sin(t), .75, 0)), -math.pi / 2, .92, {"L": V((.38, .28, .99)), "R": V((-.18, .28, .99))}, None, .08, hdir={"L": V((-.2, -1, 0)), "R": V((.2, -1, 0))}, nod=.6)
    return dict(parcel=[round(v, 3) for v in p], parcel_state="carried" if t < DOWN else "on counter")
