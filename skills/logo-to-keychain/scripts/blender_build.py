"""
Blender-side builder for logo-to-keychain.

Run headless:
    blender --background --python blender_build.py -- spec.json outdir name

Reads the 2D contour spec written by brandmark.py / keychain.py and builds one
solid per colour:

  filled 2D curve (even-odd, so holes just work)
      -> mesh -> extrude to thickness
      -> chamfer ONLY the top rim edges (a bevel on the seated face would open a
         V-groove where a raised colour meets the plate, and would shrink the
         plate's first-layer contact patch)
      -> manifold check
      -> per-part STL + a materialled .blend for rendering

Everything is authored in millimetres; the scene unit scale is set to match so
the STL/3MF land at true size.
"""
import bpy, bmesh, sys, os, json
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SPEC, OUTDIR, NAME = os.path.abspath(ARGS[0]), os.path.abspath(ARGS[1]), ARGS[2]


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001      # 1 Blender unit == 1 mm
    sc.unit_settings.length_unit = "MILLIMETERS"


def curve_from_polys(name, polys):
    """A 2D filled curve; nested splines become holes via even-odd fill."""
    cu = bpy.data.curves.new(name + "_cu", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.resolution_u = 1
    for poly in polys:
        for ring in [poly["shell"]] + poly.get("holes", []):
            if len(ring) < 3:
                continue
            sp = cu.splines.new("POLY")
            sp.points.add(len(ring) - 1)
            for i, (x, y) in enumerate(ring):
                sp.points[i].co = (x, y, 0.0, 1.0)
            sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    return ob


def to_mesh(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    return bpy.context.view_layer.objects.active


def solidify_and_chamfer(ob, z0, z1, bevel, bevel_bottom, segments=1):
    """Extrude the flat fill to a slab and chamfer its top (and optionally bottom) rim."""
    h = z1 - z0
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)

    faces = list(bm.faces)
    if not faces:
        bm.free()
        return None, "empty fill"
    ret = bmesh.ops.extrude_face_region(bm, geom=faces)
    nv = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=(0.0, 0.0, h))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # move the whole slab so its base sits at z0
    zmin = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, verts=list(bm.verts), vec=(0.0, 0.0, z0 - zmin))

    # bmesh face normals are NOT refreshed by ops; without this, f.normal is stale
    # here, the rim test matches nothing and the chamfer silently never happens.
    bm.normal_update()

    def rim(up):
        out = []
        for e in bm.edges:
            if len(e.link_faces) != 2:
                continue
            nz = [f.normal.z for f in e.link_faces]
            flat = max(nz) if up else min(nz)
            side = min(abs(n) for n in nz)
            if (flat > 0.9 if up else flat < -0.9) and side < 0.3:
                out.append(e)
        return out

    # Top and bottom get separate offsets: the top chamfer is decorative, the
    # bottom one only needs to be big enough to suppress elephant foot -- matching
    # it to the top would eat the first-layer contact patch of a small part.
    # clamp_overlap is deliberately OFF: it throttles the whole edge set down to
    # the single tightest corner, which on a traced contour means ~0.07 mm.
    for up, off in ((True, bevel), (False, float(bevel_bottom or 0.0))):
        if off <= 0:
            continue
        edges = rim(up)
        if not edges:
            continue
        bmesh.ops.bevel(bm, geom=edges, offset=off, segments=segments,
                        profile=0.5, affect="EDGES", clamp_overlap=False,
                        offset_type="OFFSET")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

    # recalc_face_normals only guarantees CONSISTENT winding, not outward winding:
    # a fill whose source spline wound clockwise comes out inside-out, which reads
    # as negative volume and makes the merged STL non-watertight. Settle it on the
    # signed volume, which is unambiguous for a closed shell.
    vol = bm.calc_volume(signed=True)
    if vol < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        vol = -vol

    # The curve fill leaves big n-gons; STL triangulates them with a fan that turns
    # every nearly-collinear contour vertex into a zero-area sliver. Those slivers
    # are what make a boolean engine reject the mesh as "not a volume", so dissolve
    # and triangulate here rather than letting the exporter improvise.
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=list(bm.edges))
    bmesh.ops.triangulate(bm, faces=list(bm.faces),
                          quad_method="BEAUTY", ngon_method="BEAUTY")
    degen = sum(1 for f in bm.faces if f.calc_area() < 1e-9)

    nonman = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.to_mesh(me)
    bm.free()
    me.update()
    status = f"{nonman} non-manifold edges" if nonman else "manifold"
    if degen:
        status += f" +{degen} degenerate"
    return ob, f"{status}  {vol/1000:6.3f} cm3"


def material(name, rgb, rough=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    m.diffuse_color = (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1)
    return m


def export_stl(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    try:                                     # Blender 4.2+ / 5.x
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              global_scale=1.0, apply_modifiers=True)
    except AttributeError:                   # legacy exporter
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True, global_scale=1.0)


def main():
    spec = json.load(open(SPEC))
    reset_scene()
    partdir = os.path.join(OUTDIR, "parts", NAME)   # namespaced: several
    os.makedirs(partdir, exist_ok=True)         # variants share one --out

    built, report = [], []
    for p in spec["parts"]:
        ob = curve_from_polys(p["name"], p["polys"])
        ob = to_mesh(ob)
        ob, status = solidify_and_chamfer(ob, p["z0"], p["z1"], p["bevel"],
                                          p.get("bevel_bottom", False))
        if ob is None:
            report.append((p["name"], "SKIPPED: " + status))
            continue
        ob.data.materials.append(material(p["name"], p["color"]))
        ob.name = p["name"]
        built.append(ob)
        nv, nf = len(ob.data.vertices), len(ob.data.polygons)
        report.append((p["name"], f"{status}  slot {p['slot']}  {nv}v/{nf}f"))
        export_stl([ob], os.path.join(partdir, f"{p['name']}.stl"))

    if built:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTDIR, f"{NAME}.blend"))

    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in built:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo[i], w[i]) for i in range(3)))
            hi = Vector((max(hi[i], w[i]) for i in range(3)))
    print("BUILD_REPORT_START")
    for n, s in report:
        print(f"  {n:14s} {s}")
    print(f"  bbox mm: {hi[0]-lo[0]:.1f} x {hi[1]-lo[1]:.1f} x {hi[2]-lo[2]:.1f}")
    print("BUILD_REPORT_END")


main()
