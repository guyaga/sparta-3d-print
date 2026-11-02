"""
Studio preview for a keychain .blend built by blender_build.py.

    blender --background --python blender_render.py -- in.blend out.png [samples]

Writes <out>_hero.png (three-quarter) and <out>_top.png (orthographic plan).

Two deliberate choices:
  * view transform is Standard, not AgX -- these renders exist to check BRAND
    colour, and a filmic curve desaturates the very hues being judged.
  * a faint 0.2 mm layer-line bump, so the preview reads as an FDM print rather
    than as injection moulding.
"""
import bpy, sys, os, math
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BLEND, OUT = os.path.abspath(ARGS[0]), os.path.abspath(ARGS[1])
SAMPLES = int(ARGS[2]) if len(ARGS) > 2 else 96
# views: hero | top | edge | back | turnN (N azimuths around the piece)
VIEWS = (ARGS[3] if len(ARGS) > 3 else "hero,top").split(",")
STEM = os.path.splitext(OUT)[0]

bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene

lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for o in [o for o in sc.objects if o.type == "MESH"]:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector((min(lo[i], w[i]) for i in range(3)))
        hi = Vector((max(hi[i], w[i]) for i in range(3)))
ctr = (lo + hi) / 2
dim = hi - lo
S = max(dim.x, dim.y)
radius = 0.5 * math.sqrt(dim.x ** 2 + dim.y ** 2 + dim.z ** 2)


def layer_lines(mat, strength=0.28, pitch=0.2):
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if not bsdf:
        return
    tex = nt.nodes.new("ShaderNodeTexWave")
    tex.wave_type = "BANDS"
    tex.bands_direction = "Z"
    tex.wave_profile = "SIN"
    tex.inputs["Scale"].default_value = 1.0
    tex.inputs["Distortion"].default_value = 0.0
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 1.0 / max(pitch, 1e-4))
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.42


for m in bpy.data.materials:
    layer_lines(m)

# Adjacent colour parts share EXACTLY coincident vertical walls (white glyphs cut
# out of a green band). That is correct for printing but z-fights in the render as
# black streaks across the very text being judged. Shrink every surface by 5 um
# along its normals -- invisible at 40-70 mm, and the coincidence is gone.
import bmesh as _bm
for o in [o for o in sc.objects if o.type == "MESH"]:
    b = _bm.new()
    b.from_mesh(o.data)
    b.normal_update()
    for v in b.verts:
        v.co -= v.normal * 0.005
    b.to_mesh(o.data)
    b.free()
    o.data.update()

# ---- backdrop ----
bpy.ops.mesh.primitive_plane_add(size=S * 20, location=(ctr.x, ctr.y, lo.z - 0.02))
bd = bpy.context.active_object
bdm = bpy.data.materials.new("backdrop")
bdm.use_nodes = True
bb = bdm.node_tree.nodes["Principled BSDF"]
bb.inputs["Base Color"].default_value = (0.855, 0.840, 0.815, 1)
bb.inputs["Roughness"].default_value = 0.72
bd.data.materials.append(bdm)

# ---- lighting: key / fill / rim, all aimed at the piece ----
aim = bpy.data.objects.new("aim", None)
aim.location = ctr
bpy.context.collection.objects.link(aim)


def area(name, loc, energy, sz):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = sz
    o = bpy.data.objects.new(name, d)
    o.location = loc
    bpy.context.collection.objects.link(o)
    t = o.constraints.new("TRACK_TO")
    t.target = aim
    t.track_axis = "TRACK_NEGATIVE_Z"
    t.up_axis = "UP_Y"
    return o


area("key", (ctr.x - S * 0.75, ctr.y - S * 0.85, hi.z + S * 1.25), S * S * 1.15, S * 0.9)
area("fill", (ctr.x + S * 1.15, ctr.y - S * 0.35, hi.z + S * 0.75), S * S * 0.38, S * 1.5)
area("rim", (ctr.x + S * 0.35, ctr.y + S * 1.25, hi.z + S * 0.80), S * S * 0.45, S * 0.8)

w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.70, 0.695, 0.685, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
sc.world = w

# ---- render settings ----
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.image_settings.file_format = "PNG"
sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"     # brand-accurate colour
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0


def shoot(name, res, ortho=None, azim=None, elev=None, lens=85.0, margin=1.14):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
        loc = Vector((ctr.x, ctr.y, hi.z + S * 3))
    else:
        cd.type = "PERSP"
        cd.lens = lens
        cd.sensor_width = 36.0
        half = math.atan(18.0 / lens)
        d = radius / math.sin(half) * margin
        a, e = math.radians(azim), math.radians(elev)
        loc = ctr + Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a),
                            math.sin(e))) * d
    cam = bpy.data.objects.new(name, cd)
    cam.location = loc
    bpy.context.collection.objects.link(cam)
    t = cam.constraints.new("TRACK_TO")
    t.target = aim
    t.track_axis = "TRACK_NEGATIVE_Z"
    t.up_axis = "UP_Y"
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = f"{STEM}_{name}.png"
    bpy.ops.render.render(write_still=True)
    print("WROTE", sc.render.filepath)


ar = dim.x / max(dim.y, 1e-6)
tw = 1500
HERO = (tw, int(tw / max(ar * 0.92, 1.0)))
SQ = (1200, 1200)

for tok in VIEWS:
    tok = tok.strip()
    if tok == "hero":
        shoot("hero", HERO, azim=-24, elev=48, lens=95, margin=1.10)
    elif tok == "top":
        shoot("top", (tw, int(tw / max(ar, 1e-6))), ortho=max(dim.x, dim.y * ar) * 1.06)
    elif tok == "edge":                      # low angle: shows the 4-5 mm stack
        shoot("edge", (tw, int(tw * 0.42)), azim=0, elev=9, lens=110, margin=1.05)
    elif tok == "back":
        shoot("back", (tw, int(tw / max(ar, 1e-6))), azim=180, elev=-62, lens=95, margin=1.12)
    elif tok.startswith("turn"):              # turnN: N azimuths around the piece
        n = int(tok[4:] or 8)
        for i in range(n):
            shoot(f"turn{i:02d}", SQ, azim=-180 + 360.0 * i / n, elev=38,
                  lens=95, margin=1.16)
    else:
        print("unknown view:", tok)
