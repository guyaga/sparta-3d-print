#!/usr/bin/env python3
"""
cleanup.py - turn a raw AI mesh (Meshy GLB/STL/OBJ/3MF) into a print-ready part.

    python -X utf8 cleanup.py model.glb                 # -> model_ready.stl + model_ready.3mf, 70 mm tall
    python -X utf8 cleanup.py model.glb --height 120 --out "D:\\prints"
    python -X utf8 cleanup.py model.stl --orient auto --json

Steps (all automatic):
  1. load the mesh, drop textures/UV seams so the surface welds into one shell
  2. units: GLB/glTF is metres + Y-up -> convert to mm + Z-up
  3. keep the largest connected piece (raw Meshy output often has 20+ loose fragments)
  4. repair: fix normals, fill holes; if still not watertight, voxel-remesh as a fallback
  5. orient (upright by default), scale to --height mm, cut a thin flat base, sit on z=0
  6. export <name>_ready.stl and <name>_ready.3mf and print a short report

Needs: trimesh, numpy, scipy, networkx, lxml (see the pack's requirements.txt).
"""

import argparse
import json
import os
import sys

for _s in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PLA_DENSITY = 1.24  # g/cm3


def _die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def load_clean(path):
    import trimesh
    try:
        loaded = trimesh.load(path, force="mesh")
    except Exception as e:
        _die(f"could not load '{path}': {e}")
    if loaded is None or len(getattr(loaded, "faces", [])) == 0:
        _die(f"'{path}' has no triangles")
    # Rebuild without visuals: texture seams duplicate vertices, which splits a
    # single surface into hundreds of "parts" and makes it look non-watertight.
    mesh = trimesh.Trimesh(vertices=loaded.vertices.copy(), faces=loaded.faces.copy(), process=True)
    mesh.merge_vertices(digits_vertex=6)
    return mesh


def to_mm_zup(mesh, path, unit):
    """Return a short description of what was done."""
    import numpy as np
    import trimesh
    ext = os.path.splitext(path)[1].lower()
    notes = []
    if ext in (".glb", ".gltf"):
        # glTF is Y-up by spec; printers are Z-up.
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        notes.append("Y-up -> Z-up")
    if unit == "auto":
        if ext in (".glb", ".gltf"):
            unit = "m"
        else:
            unit = "m" if max(mesh.extents) < 5 else "mm"
    scale = {"mm": 1.0, "cm": 10.0, "in": 25.4, "m": 1000.0}[unit]
    if scale != 1.0:
        mesh.apply_scale(scale)
        notes.append(f"{unit} -> mm (x{scale:g})")
    return ", ".join(notes) or "already mm"


def keep_largest(mesh):
    parts = mesh.split(only_watertight=False)
    if len(parts) <= 1:
        return mesh, 1
    main = max(parts, key=lambda p: len(p.faces))
    return main, len(parts)


def repair(mesh, voxel_res=256):
    """Make the mesh watertight. Returns (mesh, method)."""
    import trimesh
    from trimesh import repair as tr
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.update_faces(mesh.unique_faces())
    mesh.remove_unreferenced_vertices()
    mesh.merge_vertices()
    tr.fix_normals(mesh)
    if not mesh.is_watertight:
        tr.fill_holes(mesh)
        tr.fix_normals(mesh)
    if mesh.is_watertight and mesh.is_volume:
        return mesh, "hole fill"
    # Fallback: voxel remesh. Always watertight, loses detail finer than one voxel.
    pitch = max(mesh.extents) / voxel_res
    vox = mesh.voxelized(pitch).fill()
    rebuilt = vox.marching_cubes
    rebuilt.apply_transform(vox.transform)
    rebuilt = trimesh.Trimesh(rebuilt.vertices, rebuilt.faces, process=True)
    rebuilt, _ = keep_largest(rebuilt)
    tr.fix_normals(rebuilt)
    return rebuilt, f"voxel remesh ({voxel_res} voxels on the long side)"


def orient(mesh, mode):
    if mode == "auto":
        import trimesh
        try:
            transforms, probs = trimesh.poses.compute_stable_poses(mesh, n_samples=30)
            best, best_score = None, -1.0
            for T, p in zip(transforms[:8], probs[:8]):
                c = mesh.copy()
                c.apply_transform(T)
                zmin = c.bounds[0][2]
                low = c.triangles[:, :, 2].max(axis=1) <= zmin + 0.5
                base = c.area_faces[low & (c.face_normals[:, 2] < -0.9)].sum()
                score = p * (1 + base)
                if score > best_score:
                    best, best_score = T, score
            if best is not None:
                mesh.apply_transform(best)
                return "auto (most stable pose, largest base)"
        except Exception as e:
            print(f"   (auto orient skipped: {e})")
    return "upright (as modelled)" if mode != "none" else "unchanged"


def scale_to_height(mesh, height):
    h = mesh.extents[2]
    if h <= 0:
        _die("model has zero height")
    mesh.apply_scale(height / h)


def flat_base(mesh, cut_mm):
    """Slice a thin layer off the bottom so the part has a flat footprint."""
    if cut_mm <= 0:
        return mesh, 0.0
    import numpy as np
    zmin = mesh.bounds[0][2]
    try:
        cut = mesh.slice_plane([0, 0, zmin + cut_mm], [0, 0, 1], cap=True)
    except Exception:
        return mesh, 0.0
    if cut is None or len(cut.faces) == 0 or not cut.is_watertight:
        return mesh, 0.0
    cut.merge_vertices()
    zmin2 = cut.bounds[0][2]
    low = cut.triangles[:, :, 2].max(axis=1) <= zmin2 + 1e-3
    area = float(cut.area_faces[low & (cut.face_normals[:, 2] < -0.99)].sum())
    return cut, area


def place_on_bed(mesh):
    b = mesh.bounds
    mesh.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])


def cleanup(path, height=70.0, out_dir=None, unit="auto", orient_mode="upright",
            base_cut=0.4, voxel_res=256, name=None):
    import trimesh
    if not os.path.isfile(path):
        _die(f"file not found: {path}")
    name = name or os.path.splitext(os.path.basename(path))[0]
    out_dir = out_dir or os.path.dirname(os.path.abspath(path))
    os.makedirs(out_dir, exist_ok=True)

    raw = trimesh.load(path, force="mesh")
    before = {
        "faces": int(len(raw.faces)),
        "watertight": bool(raw.is_watertight),
        "extents_raw": [round(float(x), 4) for x in raw.extents],
    }
    mesh = load_clean(path)
    units_note = to_mm_zup(mesh, path, unit)
    before["extents_mm"] = [round(float(x), 1) for x in mesh.extents]

    mesh, n_parts = keep_largest(mesh)
    before["fragments"] = n_parts

    mesh, repair_method = repair(mesh, voxel_res)
    orient_note = orient(mesh, orient_mode)
    scale_to_height(mesh, height)
    mesh, base_area = flat_base(mesh, base_cut)
    if base_cut > 0 and base_area > 0:
        scale_to_height(mesh, height)  # restore exact height after the cut
    place_on_bed(mesh)

    stl = os.path.join(out_dir, f"{name}_ready.stl")
    tmf = os.path.join(out_dir, f"{name}_ready.3mf")
    mesh.export(stl)
    try:
        mesh.export(tmf)
    except Exception as e:
        print(f"   3MF export failed ({e}); STL is fine to use.")
        tmf = None

    vol_cm3 = float(mesh.volume) / 1000 if mesh.is_volume else None
    report = {
        "input": os.path.abspath(path),
        "units": units_note,
        "before": before,
        "fragments_removed": n_parts - 1,
        "repair": repair_method,
        "orientation": orient_note,
        "flat_base_cut_mm": base_cut if base_area > 0 else 0,
        "flat_base_area_mm2": round(base_area, 1),
        "after": {
            "watertight": bool(mesh.is_watertight),
            "is_volume": bool(mesh.is_volume),
            "faces": int(len(mesh.faces)),
            "size_mm": [round(float(x), 1) for x in mesh.extents],
            "volume_cm3": round(vol_cm3, 2) if vol_cm3 else None,
            "est_pla_g_solid": round(vol_cm3 * PLA_DENSITY, 1) if vol_cm3 else None,
        },
        "outputs": {"stl": stl, "3mf": tmf},
    }
    return report


def print_report(r):
    b, a = r["before"], r["after"]
    print("\n== cleanup report ==")
    print(f"  input       : {r['input']}")
    print(f"  units       : {r['units']}")
    print(f"  before      : {b['faces']:,} faces, {b['fragments']} fragment(s), "
          f"watertight={'yes' if b['watertight'] else 'no'}, {' x '.join(str(x) for x in b['extents_mm'])} mm")
    print(f"  removed     : {r['fragments_removed']} loose fragment(s)")
    print(f"  repair      : {r['repair']}")
    print(f"  orientation : {r['orientation']}")
    if r["flat_base_area_mm2"]:
        print(f"  flat base   : cut {r['flat_base_cut_mm']} mm, footprint {r['flat_base_area_mm2']} mm2")
    print(f"  after       : watertight={'yes' if a['watertight'] else 'NO'}, {a['faces']:,} faces, "
          f"{' x '.join(str(x) for x in a['size_mm'])} mm (X x Y x Z)")
    if a["volume_cm3"]:
        print(f"  volume      : {a['volume_cm3']} cm3  (~{a['est_pla_g_solid']} g PLA if solid; "
              f"real prints at 15% infill use far less)")
    print(f"  STL         : {r['outputs']['stl']}")
    if r["outputs"]["3mf"]:
        print(f"  3MF         : {r['outputs']['3mf']}")


def main():
    ap = argparse.ArgumentParser(description="Clean a raw AI mesh into a print-ready STL + 3MF")
    ap.add_argument("file", help="input .glb / .gltf / .stl / .obj / .3mf")
    ap.add_argument("--height", type=float, default=70.0, help="final height in mm (default 70)")
    ap.add_argument("--out", default=None, help="output folder (default: next to the input)")
    ap.add_argument("--name", default=None, help="output base name (default: input name)")
    ap.add_argument("--unit", default="auto", choices=["auto", "mm", "cm", "in", "m"],
                    help="source unit; auto = metres for GLB, guess for others")
    ap.add_argument("--orient", default="upright", choices=["upright", "auto", "none"],
                    help="upright keeps the model standing as designed; auto picks the most stable pose")
    ap.add_argument("--base-cut", type=float, default=0.4,
                    help="mm sliced off the bottom for a flat footprint (0 = off)")
    ap.add_argument("--voxel-res", type=int, default=256, help="resolution of the voxel fallback repair")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    a = ap.parse_args()
    r = cleanup(a.file, a.height, a.out, a.unit, a.orient, a.base_cut, a.voxel_res, a.name)
    if a.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
    else:
        print_report(r)
    if not r["after"]["watertight"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
