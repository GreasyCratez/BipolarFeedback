"""Optional art bake: blender -b -P tools/render_pedal.py [-- --draft] (Blender 5.x), after python tools/face_paint.py.

The normal MPC build uses this script's checked-in results in tools/chassis/: pedal.png (the colour plate, 1280 x 628),
anchors.json (where every live control sits on the screen) and the toggle patches (tog_<name>_<0|1>.png: each mini
toggle in each position). All geometry, materials and lighting are original. Positions are in inches (face_geom.py).
Same route as Junkz / Howlz 0.2.0 (handbook references/pedal-3d-process.md); new here: the pedal stands on a warm
varnished wooden table (a procedural plank material, a soft spot of light with a natural vignette, a soft shadow).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

DRAFT = "--draft" in sys.argv
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 260
scene.cycles.use_denoising = True
scene.cycles.seed = 7
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = "RGB"
scene.world = bpy.data.worlds.new("Dim room")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.17, 0.14, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.08
    return m


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


ALU = srgb((184, 185, 187))
chrome = material("Chrome", (0.86, 0.86, 0.86), 1.0, 0.08)
nickel = material("Satin nickel", (0.40, 0.40, 0.40), 1.0, 0.48)
black = material("Gloss black knob", (0.010, 0.010, 0.011), 0.0, 0.30, 0.22)
rubber = material("Black plastic", (0.012, 0.012, 0.012), 0.0, 0.5)
lens = material("Chrome dome lens", srgb((226, 228, 214)), 1.0, 0.16)


# ----------------------------------------------------------------------------------------------------------------
# the wooden table: planks along x, each with its own grain phase and tint, a varnish coat
# ----------------------------------------------------------------------------------------------------------------
def wood_material():
    m = bpy.data.materials.new("Varnished planks")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")                     # object coordinates, inches
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    # planks: 3.3 in wide, 38 in long, staggered
    brick = N.new("ShaderNodeTexBrick")
    brick.offset = 0.37
    brick.offset_frequency = 2
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.022
    brick.inputs["Mortar Smooth"].default_value = 0.35
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = 64.0
    brick.inputs["Row Height"].default_value = 5.6
    brick.inputs["Color1"].default_value = (0.0, 0.0, 0.0, 1)
    brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1)
    brick.inputs["Mortar"].default_value = (0.0, 0.0, 0.0, 1)
    L.new(mp.outputs["Vector"], brick.inputs["Vector"])
    rnd = N.new("ShaderNodeRGBToBW")
    L.new(brick.outputs["Color"], rnd.inputs["Color"])
    # grain: bands across the plank, stretched along it, distorted by noise, a different phase per plank
    mp2 = N.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (0.11, 1.0, 1.0)
    L.new(tc.outputs["Object"], mp2.inputs["Vector"])
    phase = N.new("ShaderNodeMath")
    phase.operation = "MULTIPLY"
    phase.inputs[1].default_value = 37.0
    L.new(rnd.outputs["Val"], phase.inputs[0])
    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 2.3
    wave.inputs["Distortion"].default_value = 11.0
    wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 0.9
    wave.inputs["Detail Roughness"].default_value = 0.65
    L.new(mp2.outputs["Vector"], wave.inputs["Vector"])
    L.new(phase.outputs["Value"], wave.inputs["Phase Offset"])
    # fine fibres: noise stretched hard along x
    mp3 = N.new("ShaderNodeMapping")
    mp3.inputs["Scale"].default_value = (0.30, 110.0, 3.0)
    L.new(tc.outputs["Object"], mp3.inputs["Vector"])
    fib = N.new("ShaderNodeTexNoise")
    fib.inputs["Scale"].default_value = 3.0
    fib.inputs["Detail"].default_value = 6.0
    fib.inputs["Roughness"].default_value = 0.6
    L.new(mp3.outputs["Vector"], fib.inputs["Vector"])
    # slow cloud for large tonal drift
    mp4 = N.new("ShaderNodeMapping")
    mp4.inputs["Scale"].default_value = (0.05, 0.25, 0.3)
    L.new(tc.outputs["Object"], mp4.inputs["Vector"])
    cloud = N.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value = 2.0
    cloud.inputs["Detail"].default_value = 2.0
    L.new(mp4.outputs["Vector"], cloud.inputs["Vector"])
    # height = bands + fibres
    mixh = N.new("ShaderNodeMix")
    mixh.data_type = "FLOAT"
    mixh.inputs["Factor"].default_value = 0.30
    L.new(wave.outputs["Fac"], mixh.inputs["A"])
    L.new(fib.outputs["Fac"], mixh.inputs["B"])
    # tonal value: height, plank tint, clouds
    tone = N.new("ShaderNodeMath")
    tone.operation = "MULTIPLY_ADD"
    tone.inputs[1].default_value = 0.44
    L.new(mixh.outputs["Result"], tone.inputs[0])
    tint = N.new("ShaderNodeMath")                      # plank tint, -0.12 .. +0.12
    tint.operation = "MULTIPLY_ADD"
    tint.inputs[1].default_value = 0.62
    tint.inputs[2].default_value = -0.31
    L.new(rnd.outputs["Val"], tint.inputs[0])
    cl = N.new("ShaderNodeMath")
    cl.operation = "MULTIPLY_ADD"
    cl.inputs[1].default_value = 0.24
    cl.inputs[2].default_value = -0.12
    L.new(cloud.outputs["Fac"], cl.inputs[0])
    t2 = N.new("ShaderNodeMath")
    t2.operation = "ADD"
    L.new(tone.outputs["Value"], t2.inputs[0])
    L.new(tint.outputs["Value"], t2.inputs[1])
    t3 = N.new("ShaderNodeMath")
    t3.operation = "ADD"
    L.new(t2.outputs["Value"], t3.inputs[0])
    L.new(cl.outputs["Value"], t3.inputs[1])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.22
    cr.elements[0].color = (*srgb((70, 38, 20)), 1)
    cr.elements[1].position = 0.80
    cr.elements[1].color = (*srgb((150, 92, 50)), 1)
    mid = cr.elements.new(0.5)
    mid.color = (*srgb((98, 56, 29)), 1)
    L.new(t3.outputs["Value"], ramp.inputs["Fac"])
    # seams: darker, from the brick mortar mask
    seam = N.new("ShaderNodeMix")
    seam.data_type = "RGBA"
    seam.inputs["B"].default_value = (*srgb((18, 9, 4)), 1)
    L.new(brick.outputs["Fac"], seam.inputs["Factor"])
    L.new(ramp.outputs["Color"], seam.inputs["A"])
    L.new(seam.outputs["Result"], bsdf.inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.02
    L.new(mixh.outputs["Result"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.55
    bsdf.inputs["Coat Roughness"].default_value = 0.16
    return m


wood = wood_material()

# the top: the print on stone-washed aluminium. Bare metal is metallic, the black ink is not; the walls are plain metal.
alu = material("Stone-washed aluminium", ALU, 1.0, 0.42)
nt = alu.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Location"].default_value = (0.5, 0.5, 0)
mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(OUT / "face.png"))
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
top = nt.nodes.new("ShaderNodeMapRange")
top.inputs["From Min"].default_value = 0.55
top.inputs["From Max"].default_value = 0.90
mixc = nt.nodes.new("ShaderNodeMix")
mixc.data_type = "RGBA"
mixc.inputs["A"].default_value = (*ALU, 1)
bw = nt.nodes.new("ShaderNodeRGBToBW")
inkm = nt.nodes.new("ShaderNodeMapRange")           # luminance -> 1 on the ink, 0 on the metal
inkm.inputs["From Min"].default_value = 0.10
inkm.inputs["From Max"].default_value = 0.04
mul = nt.nodes.new("ShaderNodeMath")
mul.operation = "MULTIPLY"
metal = nt.nodes.new("ShaderNodeMath")
metal.operation = "SUBTRACT"
metal.inputs[0].default_value = 1.0
rough = nt.nodes.new("ShaderNodeMapRange")
rough.inputs["To Min"].default_value = 0.42
rough.inputs["To Max"].default_value = 0.80
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], top.inputs["Value"])
nt.links.new(top.outputs["Result"], mixc.inputs["Factor"])
nt.links.new(tex.outputs["Color"], mixc.inputs["B"])
nt.links.new(mixc.outputs["Result"], bsdf.inputs["Base Color"])
nt.links.new(tex.outputs["Color"], bw.inputs["Color"])
nt.links.new(bw.outputs["Val"], inkm.inputs["Value"])
nt.links.new(inkm.outputs["Result"], mul.inputs[0])
nt.links.new(top.outputs["Result"], mul.inputs[1])
nt.links.new(mul.outputs["Value"], metal.inputs[1])
nt.links.new(metal.outputs["Value"], bsdf.inputs["Metallic"])
nt.links.new(mul.outputs["Value"], rough.inputs["Value"])
nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
spec = nt.nodes.new("ShaderNodeMapRange")            # the ink: little sheen, so it reads black, not grey
spec.inputs["To Min"].default_value = 0.5
spec.inputs["To Max"].default_value = 0.12
nt.links.new(mul.outputs["Value"], spec.inputs["Value"])
nt.links.new(spec.outputs["Result"], bsdf.inputs["Specular IOR Level"])
# a fine bead-blast bump on every face of the box
grit = nt.nodes.new("ShaderNodeTexNoise")
grit.inputs["Scale"].default_value = 420.0
grit.inputs["Detail"].default_value = 2.0
nt.links.new(tc.outputs["Object"], grit.inputs["Vector"])
gb = nt.nodes.new("ShaderNodeBump")
gb.inputs["Strength"].default_value = 0.10
gb.inputs["Distance"].default_value = 0.01
nt.links.new(grit.outputs["Fac"], gb.inputs["Height"])
nt.links.new(gb.outputs["Normal"], bsdf.inputs["Normal"])


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def lathe(name, x, y, z0, profile, mat, knurl=0, depth=0.0, seg=240):
    """A turned part from (z, r, knurl weight) rings; knurl > 0 cuts that many fine ribs where the weight is 1."""
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            rib = 1.0 - depth * kw * (0.5 - 0.5 * math.cos(knurl * a)) if knurl else 1.0
            r = rf * rib
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    cap = bm.verts.new((0, 0, profile[-1][0]))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], cap))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def knob_profile(R, h):
    """The pedal's knob: a knurled skirt with a bright rolled rim, a short chamfer, a flat glossy top."""
    return [(0.00, 0.97 * R, 1.0), (0.02 * h, R, 1.0), (0.66 * h, R, 1.0), (0.72 * h, 0.99 * R, 0.5), (0.78 * h, 0.96 * R, 0.0),
            (0.84 * h, 0.93 * R, 0.0), (0.92 * h, 0.89 * R, 0.0), (0.985 * h, 0.855 * R, 0.0), (h, 0.83 * R, 0.0), (h + 0.010, 0.62 * R, 0.0),
            (h + 0.017, 0.36 * R, 0.0), (h + 0.021, 0.0001, 0.0)]


H = G.PED_H
U = G.UNIT
TABLE = box("Table", (0, 0, -0.05), (400, 400, 0.1), wood, 0)
body = box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), alu, 0.085, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), rubber, 0.01)
for fx_, fy_ in ((-1, -1), (1, -1), (-1, 1), (1, 1)):          # four rubber feet hint at the table
    pass

anchors = {"knobs": {}}


def knob_anchor(name, x, y, z, r):
    anchors["knobs"][name] = dict(c=(x, y, z), ex=(x + r, y, z), ey=(x, y + r, z), ez=(x, y, z - r))


for name, (u, v), Rf, h, nrib in (("Feed", G.FEED, G.FEED_R, 0.52, 72), ("Wet", G.WET, G.MID_R, 0.46, 56), ("Dry", G.DRY, G.MID_R, 0.46, 56)):
    x, y = G.model_xy(u, v)
    R = Rf * U
    cyl("Pot nut", (x, y, H + 0.012), 0.20, 0.024, nickel, bevel=0.004, n=6)
    lathe(name + " knob", x, y, H + 0.03, knob_profile(R, h), black, knurl=nrib, depth=0.04)
    knob_anchor(name, x, y, H + 0.03 + h + 0.012, R * 0.80)

# footswitch: washer, hex nut, threaded bushing, the plunger
fx, fy = G.model_xy(*G.FS)
cyl("Switch washer", (fx, fy, H + 0.010), 0.372, 0.020, rubber, bevel=0.004)
o = cyl("Switch nut", (fx, fy, H + 0.062), 0.36, 0.084, chrome, bevel=0.015, n=6)
o.rotation_euler = (0, 0, math.radians(21))
cyl("Switch bushing", (fx, fy, H + 0.15), 0.27, 0.12, chrome, bevel=0.013)
cyl("Switch plunger", (fx, fy, H + 0.28), 0.215, 0.20, chrome, bevel=0.044)

# the mini toggles' nuts and bushings (their bats are rendered per position below)
TOG = {}
for name, (u, v) in G.TOGGLES.items():
    tx, ty = G.model_xy(u, v)
    TOG[name] = (tx, ty)
    cyl("Toggle washer", (tx, ty, H + 0.006), 0.135, 0.012, nickel, bevel=0.003)
    cyl("Toggle nut", (tx, ty, H + 0.030), 0.118, 0.040, chrome, bevel=0.008, n=6)
    cyl("Toggle bushing", (tx, ty, H + 0.078), 0.074, 0.060, chrome, bevel=0.010)
    cyl("Toggle well", (tx, ty, H + 0.109), 0.046, 0.006, rubber, bevel=0)

# the LED: a chrome bezel and a ribbed, pale dome (the glow is drawn live in the skin)
lx, ly = G.model_xy(*G.LED)
LR = G.LED_R * U
lathe("LED bezel", lx, ly, H + 0.004, [(0.0, LR * 1.02, 0), (0.03, LR * 1.02, 0), (0.05, LR * 0.92, 0), (0.05, LR * 0.78, 0), (0.0, LR * 0.78, 0)], chrome)
dome = [(0.04, LR * 0.80, 1.0)]
for k in range(1, 9):
    a = k / 8 * math.pi / 2
    dome.append((0.04 + 0.050 * math.sin(a), LR * 0.80 * math.cos(a), 1.0))
dome[-1] = (dome[-1][0], 0.0001, 1.0)
lathe("LED lens", lx, ly, H, dome, lens, knurl=0, depth=0.0, seg=96)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


def spot(name, loc, power, color, angle, blend, aim):
    bpy.ops.object.light_add(type="SPOT", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.spot_size = math.radians(angle)
    ob.data.spot_blend = blend
    ob.data.shadow_soft_size = 1.3


# a warm pool of light on the table that falls off at the edges (the vignette is the light itself)
CX = 0.0                                            # the pedal sits left of the optical axis
spot("Warm key spot", (CX - 5.0, -6.0, 16.0), 6500, (1.0, 0.86, 0.68), 50, 1.0, (CX + 0.3, -0.2, 0.4))
area("Soft fill", (CX + 2.0, -9, 7), 110, (1.0, 0.92, 0.84), 9, 3)
area("Cool edge", (8, 1, 5), 160, (0.80, 0.88, 1.0), 4, 6)
area("Overhead reflector", (CX, 6.0, 19.0), 560, (1.0, 0.98, 0.95), 16, 12, aim=(CX, 0, 0))

# camera: in front of and above the pedal, the pedal on the left of the screen
TILT = math.radians(14)
DIST = 18.0
target = Vector((0, -0.05, H * 0.55))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 70
cam.data.shift_x = 0.215
cam.data.shift_y = 0.0
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors["knobs"].items()}}
layout["led"] = dict(c=pixel((lx, ly, H + 0.06)), r=round(pixel((lx + LR * 0.8, ly, H + 0.04))[0] - pixel((lx, ly, H + 0.04))[0], 2))
layout["footswitch"] = dict(c=pixel((fx, fy, H + 0.25)), top=pixel((fx, fy + 0.40, H + 0.40)), bottom=pixel((fx, fy - 0.41, H)),
                            left=pixel((fx - 0.42, fy, H + 0.1)), right=pixel((fx + 0.42, fy, H + 0.1)))
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
PATCH = (76, 66)
layout["toggles"] = {}
for name, (tx, ty) in TOG.items():
    c = pixel((tx, ty, H + 0.16))
    gx, gy = round(c[0]), round(c[1])
    layout["toggles"][name] = dict(c=c, patch=[gx - PATCH[0] // 2, gy - PATCH[1] // 2 - 4, PATCH[0], PATCH[1]])
(OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / ("pedal_draft.png" if DRAFT else "pedal.png"))
bpy.ops.render.render(write_still=True)


def bat(tx, ty, ang):
    """The toggle's bat, leaning toward '-' on the right (ang > 0) or toward '+' on the left (ang < 0)."""
    pivot = Vector((tx, ty, H + 0.090))
    d = Vector((math.sin(ang), 0, math.cos(ang)))
    rot = (0, ang, 0)
    a = cyl("Toggle bat", pivot + 0.14 * d, 0.032, 0.28, chrome, rot, 0.028, 48)
    b = cyl("Toggle bat root", pivot + 0.01 * d, 0.046, 0.05, chrome, rot, 0.018, 48)
    return a, b


if DRAFT:
    objs = [o for name, (tx, ty) in TOG.items() for o in bat(tx, ty, 0.42)]
    scene.render.filepath = str(OUT / "pedal_draft_bats.png")
    bpy.ops.render.render(write_still=True)
else:
    # each toggle in each position, as a patch of whole screen pixels that lines up with the plate
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    for name, (tx, ty) in TOG.items():
        x0, y0, pw, ph = layout["toggles"][name]["patch"]
        scene.render.border_min_x = (x0 + 0.01) / SW
        scene.render.border_max_x = (x0 + pw + 0.01) / SW
        scene.render.border_min_y = (SH - y0 - ph + 0.01) / SH
        scene.render.border_max_y = (SH - y0 + 0.01) / SH
        for pos, ang in enumerate((-0.42, 0.42)):
            objs = bat(tx, ty, ang)
            scene.render.filepath = str(OUT / ("tog_%s_%d.png" % (name.lower(), pos)))
            bpy.ops.render.render(write_still=True)
            for o in objs:
                bpy.data.objects.remove(o, do_unlink=True)
