"""Draw a layout: plain colored figures and props that move on a script, with exact truth. Runs inside Blender 5.x.

    scripts/layout.sh SCENE.py OUT_DIR [--still T]  use this: it finds Blender, renders and packs the result
    blender -b --factory-startup -P layout.py -- SCENE.py OUT_DIR [--still T] [--t0 S --t1 S]

SCENE.py is plain Python that runs after the helpers below, in meters and seconds, z up. It must define step(t), which poses everything
for time t and returns a dict of truth to keep (positions, states). It may set DUR (seconds, 5), and it fills `events` with dict(name=, who=, t=).
Start from examples/counter.py (standing, walking) or examples/waiting_hall.py (sitting, stooping, turning, a prop in parts). Helpers:
    Figure(name, rgb, stature, build, legs, hat, long_hair)   a clothed adult; .walk(Walk, t) or .pose(base, yaw, hip_h, hands, feet, lean, look, hdir, grip)
        pose: hands are wrist targets, "L" and "R"; hip_h .91 stands, about .60 sits; lean .04 is upright, .66 stoops to the floor.
        Hold a thing in the hand on the camera's side, or the body hides it.
    Walk([(t0, t1, from, to), ...])                            planted feet along straight lines; it doesn't turn: do that with pose() between two walks
    box / add(kind, ...)   props; owner="name" gives the prop its own mask and box. Both return the object: move, scale and turn it in step(t)
    boxy(object, p)        squares off a sphere, for bags and bodies
    track([(t, V), ...], t), mj(t, a, b)                       smooth moves between keys
    camera(at, to, lens), light(at, size, watts), picture(name, file, w, h)
Writes OUT/rgb and OUT/mask (%04d.png) and OUT/world.json. layout_pack.py turns them into ref.mp4 and truth.json.
"""
import json, math, os, sys, time
if "--help" in sys.argv or "-h" in sys.argv: print(__doc__); sys.exit(0)
try: import bpy
except ImportError: sys.exit("run this inside Blender, through scripts/layout.sh")
T0 = time.time()
from mathutils import Vector as V, Quaternion, Matrix
from pathlib import Path

av = sys.argv[sys.argv.index("--") + 1:]
SCENE, OUT = Path(av[0]).expanduser().resolve(), Path(av[1]).expanduser()
opt = {av[i][2:]: float(av[i + 1]) for i in range(2, len(av) - 1) if av[i].startswith("--")}
FPS, W, H, DUR = 24, 1280, 720, 5.0
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
ids, people = {"_unused": 1}, []                    # name -> id color; 1 is the empty world's grey


def srgb(c): return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c)


def mat(name, rgb, rough=.7, emit=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; n = m.node_tree.nodes; n.clear()
    out = n.new("ShaderNodeOutputMaterial"); s = n.new("ShaderNodeEmission" if emit else "ShaderNodeBsdfPrincipled")
    s.inputs[0].default_value = (*srgb(rgb), 1)
    if not emit: s.inputs["Roughness"].default_value = rough
    m.node_tree.links.new(s.outputs[0], out.inputs[0]); return m


def add(kind, name, rgb, owner=None, **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(**kw)
    o = bpy.context.object; o.name = name; o.data.materials.append(mat("m_%02x%02x%02x" % tuple(int(c * 255) for c in rgb), rgb))
    if kind != "cube": bpy.ops.object.shade_smooth()
    if owner: ids.setdefault(owner, len(ids) + 1)
    o["owner"] = owner or ""; o.rotation_mode = "QUATERNION"; return o


def box(name, size, at, rgb, owner=None, yaw=0):
    o = add("cube", name, rgb, owner, size=1, location=at); o.scale = size
    o.rotation_quaternion = Quaternion((0, 0, 1), yaw); return o


def place_limb(o, a, b, r):
    d = b - a; o.location = (a + b) / 2; o.scale = (r, r, d.length / 2)
    o.rotation_quaternion = V((0, 0, 1)).rotation_difference(d.normalized())


def mj(t, a, b):                                    # minimum-jerk 0..1 between times a and b
    x = min(max((t - a) / (b - a), 0), 1); return x * x * x * (10 - 15 * x + 6 * x * x)


def track(keys, t):                                 # keys: [(time, Vector)], minimum jerk between
    if t <= keys[0][0]: return keys[0][1].copy()
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t <= t1:
            s = mj(t, t0, t1); p = p0.lerp(p1, s); p.z += .06 * math.sin(math.pi * s) * min((p1 - p0).length / .3, 1); return p
    return keys[-1][1].copy()


def capsules(name, segs, voxel=.0028):
    """One smooth mesh from capsules [(a, b, ra, rb)]: spheres along each segment, voxel-remeshed.
    Kept in HANDS (named by its shape), because the remesh takes seconds on a busy Mac."""
    import bmesh, hashlib, numpy as np
    f = HANDS / (hashlib.md5(repr((segs, voxel)).encode()).hexdigest()[:12] + ".npz")
    if f.exists():
        z = np.load(f); out = bpy.data.meshes.new(name); out.from_pydata(z["v"].tolist(), [], z["f"].tolist())
        for p in out.polygons: p.use_smooth = True
        return out
    bm = bmesh.new()
    for a, b, ra, rb in segs:
        a, b = V(a), V(b); n = max(int((b - a).length / (min(ra, rb) * .45)), 1)
        for i in range(n + 1):
            p = a.lerp(b, i / n); r = ra + (rb - ra) * i / n
            g = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=r)["verts"]
            for v in g: v.co += p
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 4
    dg = bpy.context.evaluated_depsgraph_get(); out = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); out.name = name
    bpy.data.objects.remove(o); HANDS.mkdir(parents=True, exist_ok=True)
    np.savez(f, v=np.array([v.co[:] for v in out.vertices]), f=np.array([list(p.vertices) for p in out.polygons]))   # remesh gives quads
    for p in out.polygons: p.use_smooth = True
    return out


HANDS = Path(os.environ.get("HANDS_CACHE") or Path.home() / ".cache/synthetic-footage-lab/hands")
TIP = .150                                          # wrist to the pinch point; a held chip starts here
_hands = {}


def hand_mesh(kind, side):
    """Wrist at the origin, fingers along +x, back of the hand up. kind: flat, pinch, point."""
    if (kind, side) in _hands: return _hands[kind, side]
    m = 1 if side == "R" else -1; q = lambda x, y, z: (x, y * m, z); S = []
    for y in (-.028, -.010, .010, .028): S.append((q(.012, y * .62, 0), q(.088, y, .002), .017, .0125))   # palm
    roots = [(.090, .030), (.095, .010), (.091, -.010), (.083, -.029)]; ln = [.070, .078, .072, .056]
    for (x, y), L in zip(roots, ln):
        if kind == "pinch":                          # fingers bend down to meet the thumb at TIP
            k = (x + .036, y * .75, -.004); S += [(q(x, y, 0), q(*k), .0095, .0088), (q(*k), q(TIP - .006 - abs(y - .012) * .25, y * .5 + .004, -.034), .0088, .0072)]
        elif kind == "point" and y < .02:            # curled away, index stays straight
            S += [(q(x, y, 0), q(x + .030, y, -.012), .0095, .009), (q(x + .030, y, -.012), q(x + .004, y, -.034), .009, .008)]
        else:
            k = (x + L * .52, y * 1.12, .001); S += [(q(x, y, 0), q(*k), .0095, .0086), (q(*k), q(x + L, y * 1.2, -.007), .0086, .0070)]
    if kind == "pinch": S += [(q(.030, .030, -.006), q(.085, .042, -.024), .0145, .0110), (q(.085, .042, -.024), q(TIP - .010, .010, -.044), .0110, .0082)]
    else: S += [(q(.028, .030, -.004), q(.068, .056, -.008), .0145, .0110), (q(.068, .056, -.008), q(.100, .066, -.010), .0110, .0085)]
    _hands[kind, side] = me = capsules(f"hand_{kind}{side}", S); return me


def boxy(o, p=.72, taper=0.0):                      # a sphere squared off, like a clothed body
    for v in o.data.vertices:
        c = [math.copysign(abs(x) ** p, x) for x in v.co]; g = 1 + taper * c[2]; v.co = (c[0] * g, c[1] * g, c[2])


class Figure:
    """Upright clothed figure. Hands are WRIST targets (world); hdir gives finger directions."""
    def __init__(s, name, rgb, stature=1.72, build=1.0, legs=None, skin=(.86, .68, .56), hat=None, long_hair=False):
        s.name, s.k, s.b = name, stature / 1.72, build; ids.setdefault(name, len(ids) + 1); people.append(name)
        n = lambda p: f"{name}_{p}"; dark = legs or tuple(c * .55 for c in rgb); s.skin = skin; s.hat = None
        s.torso = add("uv_sphere", n("torso"), rgb, name, radius=1, segments=48, ring_count=24); boxy(s.torso, .70, .06)
        s.hipb = add("uv_sphere", n("hips"), dark, name, radius=1, segments=32, ring_count=16); boxy(s.hipb, .8)
        s.neck = add("cylinder", n("neck"), skin, name, radius=1, depth=2)
        s.head = add("uv_sphere", n("head"), skin, name, radius=1, segments=32, ring_count=16)
        s.hair = add("uv_sphere", n("hair"), (.14, .10, .08), name, radius=1, segments=32, ring_count=16)
        s.tail = add("uv_sphere", n("tail"), (.14, .10, .08), name, radius=1, segments=24, ring_count=12) if long_hair else None
        if hat: s.hat = add("uv_sphere", n("hat"), hat, name, radius=1, segments=32, ring_count=16)
        s.nose = add("cone", n("nose"), skin, name, radius1=.018, depth=.05)
        s.limb, s.hand = {}, {}; hm = mat("m_%02x%02x%02x" % tuple(int(c * 255) for c in skin), skin)
        for side in "LR":
            for part, c in (("uarm", rgb), ("farm", rgb), ("thigh", dark), ("shin", dark)):
                s.limb[part + side] = add("cylinder", n(part + side), c, name, radius=1, depth=2, vertices=24)
            for part, c in (("sho", rgb), ("elb", rgb), ("knee", dark), ("foot", (.1, .1, .1))):
                s.limb[part + side] = add("uv_sphere", n(part + side), c, name, radius=1, segments=20, ring_count=12)
            for kind in ("flat", "pinch", "point"):
                me = hand_mesh(kind, side).copy(); me.materials.clear(); me.materials.append(hm)
                o = bpy.data.objects.new(n(f"hand{side}_{kind}"), me); sc.collection.objects.link(o); o["owner"] = name; o.rotation_mode = "QUATERNION"; s.hand[side, kind] = o

    def ik(s, a, b, l1, l2, pole):                  # joint position of a two-bone chain
        d = b - a; L = min(d.length, (l1 + l2) * .999); u = d.normalized(); b = a + u * L
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(l1 * l1 - x * x, 0))
        p = pole - u * pole.dot(u); p = p.normalized() if p.length > 1e-6 else V((0, 0, 1)); return a + u * x + p * h, b

    def pose(s, base, yaw, hip_h, hands=None, feet=None, lean=0.0, look=None, hdir=None, grip=None, nod=0.0):
        k, b = s.k, s.b; f = V((math.cos(yaw), math.sin(yaw), 0)); r = V((f.y, -f.x, 0)); up = V((0, 0, 1))
        hip = V((base.x, base.y, hip_h)); axis = (up + f * lean).normalized(); sh = hip + axis * .50 * k
        q = Quaternion(up, yaw)
        s.torso.location = hip + axis * .28 * k; s.torso.scale = (.132 * b, .190 * b, .300 * k)
        s.torso.rotation_quaternion = up.rotation_difference(axis) @ q
        s.hipb.location = hip + axis * .02; s.hipb.scale = (.140 * b, .180 * b, .150 * k); s.hipb.rotation_quaternion = q
        hd = sh + axis * .235 * k + f * (.03 + .05 * nod); place_limb(s.neck, sh - up * .02, hd, .058)
        lk = yaw if look is None else look; g = V((math.cos(lk), math.sin(lk), 0)); ql = Quaternion(up, lk)
        s.head.location = hd; s.head.scale = (.100, .080, .120); s.head.rotation_quaternion = ql
        s.hair.location = hd - g * .018 + up * .020; s.hair.scale = (.104, .092, .116); s.hair.rotation_quaternion = ql
        if s.tail: s.tail.location = hd - g * .075 - up * .09; s.tail.scale = (.055, .085, .14); s.tail.rotation_quaternion = ql
        if s.hat: s.hat.location = hd + up * .060; s.hat.scale = (.135, .112, .085); s.hat.rotation_quaternion = ql
        s.nose.location = hd + g * .105 - up * .012; s.nose.rotation_quaternion = up.rotation_difference(g)
        got = {}
        for side, sg in (("L", -1), ("R", 1)):
            S = sh + r * sg * .185 * b - up * .03
            T = (hands or {}).get(side) or S - up * .50 * k + f * .05 + r * sg * .05
            E, T = s.ik(S, T, .29 * k, .26 * k, -up * .8 + r * sg * .6 - f * .3)
            place_limb(s.limb["uarm" + side], S, E, .056 * b); place_limb(s.limb["farm" + side], E, T, .041 * b)
            for part, p, sc_ in (("sho", S, .064 * b), ("elb", E, .055 * b)): o = s.limb[part + side]; o.location = p; o.scale = (sc_,) * 3
            X = V((hdir or {}).get(side) or (T - E)).normalized(); Z = up if abs(X.z) < .8 else r * sg
            Y = Z.cross(X).normalized(); Z = X.cross(Y); rot = Matrix((X, Y, Z)).transposed().to_quaternion(); kind = (grip or {}).get(side, "flat")
            for kd in ("flat", "pinch", "point"):
                o = s.hand[side, kd]; o.location = T; o.rotation_quaternion = rot; o.scale = (k,) * 3; o.hide_render = kd != kind
            got[side] = T
            P = hip + r * sg * .095; F = (feet or {}).get(side) or V((base.x, base.y, .06)) + r * sg * .11
            K, F = s.ik(P, F, .44 * k, .44 * k, f)
            place_limb(s.limb["thigh" + side], P, K, .086 * b); place_limb(s.limb["shin" + side], K, F, .062)
            o = s.limb["knee" + side]; o.location = K; o.scale = (.072, .072, .072)
            o = s.limb["foot" + side]; o.location = F + f * .06 - up * .02; o.scale = (.14, .055, .05); o.rotation_quaternion = q
        return got

    def walk(s, path, t, hands=None, look=None, hdir=None, grip=None, lean=.04):
        """Follow a Walk with swinging arms, standing still before and after it. hands = {"L": wrist, "R": wrist} overrides one or both arms."""
        c, yaw, feet, sw = path.at(t); f = V((math.cos(yaw), math.sin(yaw), 0)); left = V((-f.y, f.x, 0)); hu, hd = {}, {}
        for side, g in (("L", 1), ("R", -1)):
            hu[side] = c + left * g * .27 * s.b + f * (.03 + g * sw * .24) + V((0, 0, .90 * s.k)); hd[side] = V((0, 0, -1)) + f * .15
        for side, p in (hands or {}).items(): hu[side] = p; hd[side] = (hdir or {}).get(side, f)
        s.pose(c, yaw, .91 * s.k, hu, feet, lean, look=look, hdir=hd, grip=grip); return c, f


class Walk:
    """Planted-foot walk along a straight line between stop times: legs = [(t0, t1, p0, p1)]."""
    def __init__(s, legs, step=.62): s.legs, s.step = legs, step
    def at(s, t):
        t0, t1, p0, p1 = next((l for l in s.legs if t <= l[1]), s.legs[-1]); d = p1 - p0; D = d.length
        if D < 1e-3 or t <= t0 or t >= t1:
            p = p0 if t <= t0 else p1; i = s.legs.index((t0, t1, p0, p1)); ref = d if D > 1e-3 else s.legs[max(i - 1, 0)][3] - s.legs[max(i - 1, 0)][2]
            return p.copy(), math.atan2(ref.y, ref.x), {}, 0.0
        u = d / D; r = V((u.y, -u.x, 0)); n = max(round(D / s.step), 1); st = D / n
        x = (t - t0) / (t1 - t0) * n; i = int(x); fr = x - i; feet, hands = {}, {}
        for side, sg, par in (("L", -1, 0), ("R", 1, 1)):
            if i % 2 == par:                         # this foot swings from i-1 to i+1
                a, b = max(i - 1, -.5) + .5, min(i + 1 + .5, n); e = mj(fr, .1, .9); x_ = (a + (b - a) * e) * st; z = .06 + .09 * math.sin(math.pi * e)
            else: x_, z = min(i + .5, n) * st, .06
            feet[side] = p0 + u * x_ + r * sg * .09 + V((0, 0, z))
        sw = math.sin(math.pi * x); c = p0 + d * (t - t0) / (t1 - t0)
        return c, math.atan2(u.y, u.x), feet, sw


def light(at, size, e, col=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=at); o = bpy.context.object; o.data.size = size; o.data.energy = e; o.data.color = col


def camera(at, to, lens):
    bpy.ops.object.camera_add(location=at); c = bpy.context.object; c.data.lens = lens; c.data.sensor_width = 36
    c.rotation_euler = (V(to) - V(at)).to_track_quat("-Z", "Y").to_euler(); sc.camera = c


def image_mat(name, path, world_xy=False):
    """Picture on a surface: by its UVs, or laid on the table from above over x, y in -1..1 m."""
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    out, p, t = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled"), n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(path)); p.inputs["Roughness"].default_value = .8
    if world_xy:
        g, v = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeVectorMath"); v.operation = "MULTIPLY_ADD"
        v.inputs[1].default_value = (.5, .5, 0); v.inputs[2].default_value = (.5, .5, 0); l.new(g.outputs["Position"], v.inputs[0]); l.new(v.outputs[0], t.inputs[0])
    l.new(t.outputs[0], p.inputs[0]); l.new(p.outputs[0], out.inputs[0]); return m


def picture(name, path, w, h, owner=None):          # flat artwork (a print, a sign, a card), face up, its top edge toward +y; move and turn the object it returns
    me = bpy.data.meshes.new(name); me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(); [setattr(uv.data[i], "uv", c) for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]
    if owner: ids.setdefault(owner, len(ids) + 1)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(image_mat("mat_" + name, path)); o["owner"] = owner or ""; o.rotation_mode = "QUATERNION"; return o


events, world = [], []
exec(compile(SCENE.read_text(), str(SCENE), "exec"), globals())
if "step" not in globals() or not sc.camera: sys.exit(f"{SCENE.name}: a scene needs step(t) and a camera(...)")
if len(ids) > 19: sys.exit("at most 18 named figures and props")
bad = [e for e in events if not {"name", "t"} <= set(e) or not 0 <= e["t"] < DUR]
if bad: sys.exit(f"events need a name and a t inside the clip: {bad}")
if "still" in opt and not 0 <= opt["still"] < DUR: sys.exit(f"--still needs a time from 0 to before the scene's end at {DUR:g} s, not {opt['still']:g}")
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, FPS
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (.8, .85, .9, 1); bg.inputs[1].default_value = .35
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
EE = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    i = ids.get(o.get("owner", ""), 0); o.color = (i / 20, i / 20, i / 20, 1)
frames = [min(round(opt["still"] * FPS), round(DUR * FPS) - 1)] if "still" in opt else range(round(opt.get("t0", 0) * FPS), round(opt.get("t1", DUR) * FPS))
for sub in ("rgb", "mask"): (OUT / sub).mkdir(parents=True, exist_ok=True)
for f in range(round(DUR * FPS)):
    w = step(f / FPS) or {}; world.append(dict(f=f, t=round(f / FPS, 4), **w))
    if f not in frames: continue
    sc.render.engine = EE; sc.eevee.taa_render_samples = 16; sc.render.filter_size = 1.5; sc.view_settings.view_transform = "Standard"
    sc.render.filepath = str(OUT / "rgb" / f"{f:04d}.png"); bpy.ops.render.render(write_still=True)
    sc.render.engine = "BLENDER_WORKBENCH"; s = sc.display.shading; s.light = "FLAT"; s.color_type = "OBJECT"; sc.display.render_aa = "OFF"; sc.view_settings.view_transform = "Raw"
    s.show_cavity = s.show_shadows = s.show_object_outline = False
    sc.render.filepath = str(OUT / "mask" / f"{f:04d}.png"); bpy.ops.render.render(write_still=True)
cam = sc.camera
(OUT / "world.json").write_text(json.dumps(dict(scene=SCENE.stem, fps=FPS, size=[W, H], seconds=DUR, ids=ids, people=people, events=events, frames=world,
    camera=dict(matrix=[list(r) for r in cam.matrix_world], lens=cam.data.lens, sensor=cam.data.sensor_width))))
if "still" in opt: print(f"STILL {frames[0]:04d}.png")         # layout.sh prints this name
print("DONE", SCENE.stem, len(list(frames)), "frames", round(time.time() - T0, 1), "s")
