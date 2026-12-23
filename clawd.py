"""3D Clawd: one looping animation per Claude Code status.

Render:  blender -b -P clawd.py -- coding [thinking ...]   -> build/<state>/0001.png + blend/<state>.blend
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TAU = math.tau
CAM = Vector((3.4, -13.0, 4.6))
LOOK = Vector((0, 0, 1.68))
YAW = math.atan2(CAM.x, -CAM.y)  # rotation that turns flat props towards the camera

# state: frames at 20 fps
STATES = {
    "thinking": 48,
    "coding": 48,
    "running": 40,
    "searching": 60,
    "waiting": 40,
    "done": 48,
    "sleeping": 60,
}


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


def material(color, rough=.45, glow=0, metal=0, alpha=1):
    m = bpy.data.materials.new("clawd")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    b.inputs["Emission Color"].default_value = rgb(color)
    b.inputs["Emission Strength"].default_value = glow
    return m


def add(data, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("part", data)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        data.materials.append(mat)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    return o


def mesh(fill, bevel=0):
    me = bpy.data.meshes.new("part")
    bm = bmesh.new()
    fill(bm)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=5, profile=.5, affect="EDGES")
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    return me


def box(size, mat, loc=(0, 0, 0), bevel=.06, off=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """Rounded box; `off` moves the mesh away from its pivot."""
    m = Matrix.Translation(off) @ Matrix.Diagonal((*size, 1))
    o = add(mesh(lambda bm: bmesh.ops.create_cube(bm, size=1, matrix=m), bevel), mat, loc, rot, parent)
    wn = o.modifiers.new("n", "WEIGHTED_NORMAL")
    wn.keep_sharp = False
    return o


def cone(r1, r2, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, off=(0, 0, 0), bevel=.03):
    def fill(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=r1, radius2=r2, depth=depth,
                              matrix=Matrix.Translation(off))
    o = add(mesh(fill), mat, loc, rot, parent)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
    o.modifiers.new("n", "WEIGHTED_NORMAL")
    return o


def ball(r, mat, loc=(0, 0, 0), parent=None):
    return add(mesh(lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)), mat, loc, parent=parent)


def ring(r, thick, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    c = bpy.data.curves.new("ring", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", thick, 6
    s = c.splines.new("POLY")
    s.points.add(63)
    for i, p in enumerate(s.points):
        p.co = (r * math.cos(TAU * i / 64), r * math.sin(TAU * i / 64), 0, 1)
    s.use_cyclic_u = True
    return add(c, mat, loc, rot, parent)


def text(s, size, mat, loc=(0, 0, 0), parent=None):
    c = bpy.data.curves.new("text", "FONT")
    c.body, c.size, c.extrude, c.bevel_depth, c.bevel_resolution = s, size, .07, .02, 3
    c.align_x = c.align_y = "CENTER"
    return add(c, mat, loc, (math.pi / 2, 0, YAW), parent)


def empty(loc=(0, 0, 0), parent=None):
    return add(None, None, loc, parent=parent)


def light(loc, energy, size, color, target=LOOK):
    d = bpy.data.lights.new("light", "AREA")
    d.energy, d.size, d.color = energy, size, rgb(color)[:3]
    return add(d, None, loc, (target - Vector(loc)).to_track_quat("-Z", "Y").to_euler())


def stage(state):
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                 bpy.data.lights, bpy.data.cameras, bpy.data.actions):
        for x in list(coll):
            coll.remove(x)
    sc = bpy.context.scene
    frames = STATES[state]
    sc.frame_start, sc.frame_end, sc.render.fps = 1, frames, 20
    sc.render.resolution_x = sc.render.resolution_y = 512
    sc.render.resolution_percentage = 100
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = engine
            break
        except TypeError:
            pass
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_raytracing = True
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"

    if not sc.world:
        sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    w = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    w.inputs["Color"].default_value = rgb("#C9D4FF")
    w.inputs["Strength"].default_value = .45

    cd = bpy.data.cameras.new("cam")
    cd.lens = 94
    sc.camera = add(cd, None, CAM, (LOOK - CAM).to_track_quat("-Z", "Y").to_euler())
    light((-5, -7, 8), 1150, 4, "#FFF1E0")
    light((6, -5, 3), 220, 5, "#CFE0FF")
    light((3, 5, 6), 900, 3, "#FFFFFF")


def clawd():
    skin, black = material("#D97757", .5), material("#0B0908", .18)
    o = {"root": empty()}
    o["body"] = body = box((2.4, 1.5, 1.6), skin, (0, 0, .5), .16, (0, 0, .8), parent=o["root"])
    for side, n in ((-1, "L"), (1, "R")):
        o["arm" + n] = box((.62, .5, .46), skin, (side * 1.12, -.1, .72), .1, (side * .27, 0, 0), parent=body)
        o["eye" + n] = box((.2, .12, .46), black, (side * .58, -.75, 1.02), .05, parent=body)
    for i, x in enumerate((-.96, -.46, .46, .96)):
        o[f"leg{i}"] = box((.34, .5, .75), skin, (x, -.1, .6), .08, (0, 0, -.225), parent=o["root"])
    o["rest"] = {k: (v.location.copy(), v.rotation_euler.copy()) for k, v in o.items()}
    return o


def smooth(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def pop(age, life):
    """Scale of a particle: grows in, shrinks out, 0 outside its life."""
    return 0 if age >= life else smooth(age / life / .2) * smooth((1 - age / life) / .3)


# Each builder adds props and returns pose(t), t in [0, 1), which must loop.

def thinking(o):
    cream = material("#FFE9D6", .4, .7)
    spark = empty((0, 0, 3.15), o["root"])
    spark.rotation_euler = (0, 0, YAW)
    spin = empty(parent=spark)
    rays = [box((.13, .13, .48), cream, bevel=.05, off=(0, 0, .3), rot=(0, TAU * i / 10, 0), parent=spin) for i in range(10)]

    def pose(t, S):
        spin.rotation_euler.y = TAU * t / 5 * 2  # tenfold symmetry: loops after 2/5 turn
        spark.location.z = 3.15 + .08 * S(1)
        for i, r in enumerate(rays):
            r.scale.z = 1 + .22 * S(2, i / 5)
        o["body"].rotation_euler = (-.07, .05 * S(1), .1 * S(1))
        o["body"].scale.z = 1 + .02 * S(2)
        for n in "LR":
            o["eye" + n].location.z += .16
            o["eye" + n].location.x += .1 * S(1)
        o["armR"].rotation_euler.y = -.95 - .16 * S(4)  # scratching its head
        o["armR"].location += Vector((.16, 0, .35))
    return pose


def coding(o):
    metal, dark = material("#D5DAE6", .3, 0, .7), material("#20232E", .5)
    logo = material("#FFB899", .4, 1.5)
    lap = empty((0, -1.6, 0), o["root"])
    box((2.1, 1.2, .1), metal, (0, 0, .32), .04, parent=lap)
    box((1.8, .7, .03), dark, (0, .15, .385), .01, parent=lap)
    lid = box((2.1, .09, 1.2), metal, (0, -.6, .36), .04, (0, 0, .6), (.22, 0, 0), lap)
    for i in range(3):
        box((.08, .04, .44), logo, (0, -.05, .62), .015, rot=(0, TAU * i / 6, 0), parent=lid)
    box((2.7, 1.7, .26), material("#F4EDE4", .6), (0, 0, .13), .08, parent=lap)
    glow = light((0, -2.1, 1.3), 45, 1.4, "#9FD0FF", Vector((0, 0, 1.7)))
    code = [text(s, .62, material(c, .4, .8), parent=o["root"]) for s, c in
            (("{ }", "#FFE08A"), ("</>", "#A8F0FF"), (";", "#FFC2D8"), ("( )", "#C6FFB3"))]
    spots = ((-1.75, 0), (1.6, .25), (-.75, .5), (.7, .75))

    def pose(t, S):
        glow.data.energy = 45 + 8 * S(3)
        o["body"].location.y += .1
        o["body"].location.z += .16 + .035 * abs(S(2))
        o["body"].rotation_euler = (.08, 0, .04 * S(1))
        for side, n in ((-1, "L"), (1, "R")):
            o["arm" + n].location += Vector((-side * .02, -.62, -.12))
            o["arm" + n].rotation_euler = (0, 0, -side * 1.75)
            o["arm" + n].location.z += .13 * max(0, S(4, .5 * (side > 0)))
            o["eye" + n].location.x += .07 * S(2)
            o["eye" + n].location.z += .06
            o["eye" + n].scale.z = .1 if .46 < t < .51 else 1
        for c, (x, ph) in zip(code, spots):
            a = (t + ph) % 1
            c.location = (x + .1 * math.sin(TAU * a), .2, 2.2 + 1.35 * a)
            c.scale = [pop(a, 1)] * 3
    return pose


def running(o):
    steel, wood = material("#AEB6C6", .25, 0, .9), material("#8A5A3A", .6)
    hot, spark = material("#FF8A2B", .4, 2.2), material("#FFD257", .4, 5)
    o["root"].location.x = -.85
    ham = empty((.5, 0, 0), o["armR"])
    cone(.075, .075, 1.25, wood, (.42, 0, 0), (0, math.pi / 2, 0), ham)
    cone(.27, .27, .74, steel, (.98, 0, 0), parent=ham, bevel=.06)
    anvil = material("#5B6178", .4, 0, .6)
    box((1.15, 1.0, .3), anvil, (1.85, -.1, .15), .07)
    box((.65, .65, .4), anvil, (1.85, -.1, .4), .05)
    box((1.4, .95, .3), anvil, (1.85, -.1, .68), .07)
    bar = box((.62, .4, .2), hot, (1.8, -.1, .92), .05)
    rnd = random.Random(4)
    bits = [(box((.1, .1, .1), spark, bevel=.02), Vector((rnd.uniform(-2.2, 2.2), rnd.uniform(-2, .6), rnd.uniform(2.2, 4.8))))
            for _ in range(22)]

    def pose(t, S):
        u = (2 * t) % 1
        lift = smooth(u / .5) if u < .5 else 1 - min(1, (u - .5) / .14) ** 2
        age = (u - .64) % 1
        hit = math.exp(-age * 14)
        o["armR"].rotation_euler.y = -(-.03 + 1.15 * lift)
        o["armL"].rotation_euler.y = .25 + .3 * lift
        o["body"].rotation_euler.y = .07 - .15 * lift
        o["body"].scale = (1 + .04 * hit, 1 + .04 * hit, 1 - .08 * hit)
        for n in "LR":
            o["eye" + n].location.x += .1
            o["eye" + n].scale.z = 1 - .75 * hit
        bar.scale = (1 + .15 * hit, 1, 1 - .3 * hit)
        for b, v in bits:
            a = age * 1.0
            b.location = Vector((1.8, -.1, 1.05)) + v * a + Vector((0, 0, -6 * a * a))
            b.rotation_euler = v * a * 3
            b.scale = [pop(age + .03, .5) * 1.1] * 3
    return pose


def searching(o):
    rim, wood = material("#F7C948", .25, 0, .8), material("#7A4A2E", .5)
    lens = empty(parent=o["root"])
    lens.rotation_euler = (math.pi / 2, 0, YAW * .6)
    ring(.56, .085, rim, parent=lens)
    cone(.54, .54, .02, material("#DDF6FF", .05, .02, 0, .1), parent=lens, bevel=.001)
    cone(.1, .085, .8, wood, (.62, -.72, 0), (math.pi / 2, 0, .71), lens)
    paper, ink = material("#FFFDF5", .7), material("#9FB3C8", .7)
    for x, y, r in ((-2.1, .9, .35), (2.15, 1.1, -.3), (-1.75, -1.0, .5)):
        p = box((.8, .07, 1.0), paper, (x, y, 0), .03, (0, 0, .5), (-.15, 0, r))
        for i in range(3):
            box((.5 - .12 * (i == 2), .02, .07), ink, (-.05 * (i == 2), -.04, .75 - .2 * i), .01, parent=p)

    def pose(t, S):
        s = S(1)
        o["root"].location.x = .42 * s
        o["root"].rotation_euler.z = .16 * math.cos(TAU * t)
        o["body"].location.z += .05 * abs(S(4))
        o["body"].rotation_euler.y = .03 * S(4)
        for i in range(4):
            o[f"leg{i}"].rotation_euler.x = .4 * S(4, .5 * (i % 2))
        lens.location = (.62 + .05 * S(2), -1.3, 1.55 + .06 * S(2, .25))
        o["armR"].location += Vector((.05, -.55, -.02))
        o["armR"].rotation_euler = (0, .1, -1.35)
        o["eyeR"].scale = (1.6, 1, 1.45)  # magnified
        for n in "LR":
            o["eye" + n].location.x += .1 * math.cos(TAU * t)
            if .7 < t < .75:
                o["eye" + n].scale.z = .1
    return pose


def waiting(o):
    red = material("#E5383B", .3, .35)
    mark = empty((0, 0, 2.65), o["root"])
    mark.rotation_euler.z = YAW
    cone(.13, .25, .85, red, (0, 0, .78), parent=mark, bevel=.08)
    ball(.18, red, (0, 0, .1), mark)

    def pose(t, S):
        hop = abs(S(1))
        o["body"].location.z += .32 * hop
        sq = max(0, 1 - hop * 3)
        o["body"].scale = (1 + .05 * sq, 1 + .05 * sq, 1 - .1 * sq)
        for i in range(4):
            o[f"leg{i}"].location.z += .32 * hop
        o["armR"].rotation_euler.y = -.75 - .5 * S(4)
        o["armR"].location += Vector((.2, 0, .3))
        o["armL"].rotation_euler.y = .25 + .2 * hop
        for n in "LR":
            o["eye" + n].scale = (1.1, 1, 1.12)
        mark.location.z = 2.5 + .34 * hop
        mark.rotation_euler.y = .16 * S(2)
        mark.scale = [1 + .08 * S(2)] * 3
    return pose


def done(o):
    black = material("#0B0908", .18)
    for side, n in ((-1, "L"), (1, "R")):  # happy ^ ^ eyes
        o["eye" + n].hide_render = o["eye" + n].hide_viewport = True
        for d in (-1, 1):
            box((.13, .12, .42), black, (side * .56 + d * .115, -.75, 1.05), .04, rot=(0, d * -.72, 0), parent=o["body"])
    rnd = random.Random(7)
    cols = [material(c, .5, .25) for c in ("#FFD166", "#EF476F", "#4CC9F0", "#FFFFFF", "#B388FF")]
    conf = [(box((.2, .03, .13), cols[i % 5], bevel=.01), rnd.uniform(-2.5, 2.5), rnd.uniform(-1.6, 1.6), rnd.random(),
             rnd.choice((-2, -1, 1, 2))) for i in range(44)]

    def pose(t, S):
        # one jump with a full spin, then a happy little bounce
        j = max(0, math.sin(math.pi * (t - .12) / .42)) if .12 < t < .54 else 0
        crouch = math.exp(-((t - .08) / .045) ** 2) + math.exp(-((t - .59) / .045) ** 2)
        o["root"].location.z = .8 * j
        o["root"].rotation_euler.z = TAU * smooth((t - .12) / .42)
        small = .1 * abs(math.sin(TAU * 2 * (t - .66) / .68)) if t > .66 else 0
        o["body"].location.z += small
        o["body"].scale = (1 + .07 * crouch, 1 + .07 * crouch, 1 - .16 * crouch)
        for n, sd in (("L", 1), ("R", -1)):
            o["arm" + n].rotation_euler.y = sd * (.7 + .3 * j + .25 * S(4))
            o["arm" + n].location += Vector((-sd * .18, 0, .3))
        for c, x, y, ph, k in conf:
            a = (t + ph) % 1
            c.location = (x + .15 * math.sin(TAU * (a + ph)), y, 4.6 - 4.7 * a)
            c.rotation_euler = (TAU * k * a, TAU * a, ph * 6)
            c.scale = [smooth(a / .08) * smooth((1 - a) / .06) * 1.1] * 3
    return pose


def sleeping(o):
    cap, white = material("#4F6BED", .8), material("#FFFFFF", .9)
    hat = empty((.42, 0, 1.58), o["body"])
    hat.rotation_euler = (0, .28, 0)
    ring(.58, .13, white, (0, 0, .05), parent=hat)
    cone(.57, .33, .5, cap, (0, 0, .3), parent=hat)
    tip = empty((.03, 0, .52), hat)
    ball(.335, cap, parent=tip)
    cone(.33, .1, .75, cap, (.3, 0, .1), (0, 1.25, 0), tip)
    ball(.17, white, (.72, 0, .2), tip)
    zs = [text("z", .95, material("#DCE6FF", .4, .9), parent=o["root"]) for _ in range(3)]

    def pose(t, S):
        b = S(1)
        o["body"].location.z = .06
        o["body"].scale = (1.06 + .015 * b, 1.04, .84 + .045 * b)
        o["body"].rotation_euler.y = -.03
        for i in range(4):
            o[f"leg{i}"].location += Vector((0, -.45, -.42))
            o[f"leg{i}"].rotation_euler.x = -1.45
        for n, sd in (("L", 1), ("R", -1)):
            o["arm" + n].rotation_euler.y = -sd * (.45 - .05 * b)
            o["eye" + n].scale = (1.7, 1, .14)
            o["eye" + n].location.z -= .1
        tip.rotation_euler.y = .1 + .1 * S(1, -.1)
        for i, z in enumerate(zs):
            a = (t + i / 3) % 1
            z.location = (-.75 - .75 * a + .12 * math.sin(TAU * a), -.2, 1.75 + 1.7 * a)
            z.rotation_euler.y = .2 * math.sin(TAU * a)
            z.scale = [pop(a, 1) * (.45 + .7 * a)] * 3
    return pose


def build(state):
    stage(state)
    o = clawd()
    pose = globals()[state](o)
    frames = STATES[state]
    base_root = o["root"].location.copy()
    moving = [x for x in bpy.data.objects if x.type not in ("CAMERA",)]
    for f in range(frames):
        t = f / frames
        for k, (loc, rot) in o["rest"].items():
            o[k].location, o[k].rotation_euler, o[k].scale = loc, rot, (1, 1, 1)
        o["root"].location = base_root
        pose(t, lambda k, p=0: math.sin(TAU * (k * t + p)))
        for x in moving:
            for path in ("location", "rotation_euler", "scale"):
                x.keyframe_insert(path, frame=f + 1)
    bpy.context.scene.frame_set(1)


if __name__ == "__main__" and "--" in sys.argv:
    os.makedirs(os.path.join(HERE, "blend"), exist_ok=True)
    for state in sys.argv[sys.argv.index("--") + 1:] or STATES:
        build(state)
        bpy.context.scene.render.filepath = os.path.join(HERE, "build", state, "")
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "blend", state + ".blend"))
        bpy.ops.render.render(animation=True)
