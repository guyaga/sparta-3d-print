#!/usr/bin/env python3
"""
brandmark mode -- turn a FLAT VECTOR-STYLE logo (2-5 solid brand colours) into a
multi-colour keychain, preserving crisp edges.

Different from `mascot` mode: no k-means, no median blur, no morphological
smoothing. A brand logo's colours are already exact, so we classify each opaque
pixel to its nearest brand colour and trace that partition directly. Text stays
readable; a cartoon-oriented despeckle would destroy it.

Emits a JSON spec of 2D contours (mm) which scripts/blender_build.py turns into
beveled, watertight solids.
"""
import os, json, math, argparse
import numpy as np, cv2
from PIL import Image
from shapely.geometry import Polygon, Point, box, MultiPolygon, GeometryCollection
from shapely.ops import unary_union
from shapely.affinity import translate, scale as sscale


# ---------- shared helpers (kept local so this module stands alone) ----------
def as_polys(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        return [g for g in geom.geoms if isinstance(g, Polygon) and not g.is_empty]
    return []


def hexp(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexs(c):
    return "#%02X%02X%02X" % tuple(int(v) for v in c)


def mask_to_polys(mask, pitch, min_mm2=0.0, eps=0.35):
    """Trace a binary mask into shapely polygons with holes. pitch = mm per pixel."""
    cnts, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hier is None:
        return []
    hier = hier[0]
    H = mask.shape[0]
    outers, holes = {}, {}
    for i, hh in enumerate(hier):
        pts = cv2.approxPolyDP(cnts[i], eps, True)
        if len(pts) < 3:
            continue
        r = pts.reshape(-1, 2).astype(float)
        r = np.column_stack([r[:, 0] * pitch, (H - 1 - r[:, 1]) * pitch])
        if hh[3] == -1:
            outers[i] = r
            holes.setdefault(i, [])
        else:
            holes.setdefault(hh[3], []).append(r)
    out = []
    for i, sh in outers.items():
        try:
            p = Polygon(sh, [h for h in holes.get(i, []) if len(h) >= 3])
        except Exception:
            continue
        if not p.is_valid:
            p = p.buffer(0)
        for q in as_polys(p):
            if q.area > max(pitch * pitch * 8, min_mm2):
                out.append(q)
    return out


def fit_box(polys, max_w, max_h, cx=0.0, cy=0.0):
    polys = [p for p in polys if not p.is_empty]
    u = unary_union(polys)
    x0, y0, x1, y1 = u.bounds
    f = min(max_w / (x1 - x0), max_h / (y1 - y0))
    return f, [translate(sscale(p, f, f, origin=(0, 0)),
                         cx - f * (x0 + x1) / 2, cy - f * (y0 + y1) / 2) for p in polys]


def fill_small_holes(p, min_mm2):
    """Drop interior rings below min_mm2 -- a die-cut outline otherwise keeps a
    hairline slot in a letter counter that the buffer very nearly closed."""
    keep = [h for h in p.interiors if Polygon(h).area >= min_mm2]
    return Polygon(p.exterior, keep) if len(keep) != len(p.interiors) else p


def rrect(w, h, r):
    return box(-w / 2, -h / 2, w / 2, h / 2).buffer(-r, join_style=1).buffer(r, join_style=1)


def loop_top(shape, ro=5.5, rh=2.8, overlap=2.2):
    """
    Union a key loop onto the top of `shape`, bridged by a neck so the result is
    always ONE connected body -- a diecut outline whose top edge sits away from
    x=0 would otherwise leave the ring floating.
    """
    b = shape.bounds
    strip = shape.intersection(box(-max(ro * 0.85, 2.5), b[1] - 1, max(ro * 0.85, 2.5), b[3] + 1))
    ty = strip.bounds[3] if not strip.is_empty else b[3]
    cy = ty + ro - overlap
    neck = box(-ro * 0.55, ty - 1.5, ro * 0.55, cy)
    body = unary_union([shape, neck, Point((0, cy)).buffer(ro, 40)])
    body = body.difference(Point((0, cy)).buffer(rh, 32))
    ps = as_polys(body)
    return max(ps, key=lambda g: g.area) if ps else shape


# ---------- exact flat-colour segmentation ----------
def segment_flat(path, colors=None, n_auto=4, alpha_thresh=128, crop=None):
    """
    Classify every opaque pixel to its nearest brand colour, with NO smoothing.
    Returns (labels HxW int32 with -1 = background, colours list, opaque mask).
    `colors` may be None -> the dominant flat colours are detected automatically.
    `crop` = (top, bottom) or (left, top, right, bottom) fractions to keep.
    """
    a = np.array(Image.open(path).convert("RGBA"))
    if crop:
        H, W = a.shape[:2]
        if len(crop) == 2:
            a = a[int(H * crop[0]):int(H * crop[1])]
        else:
            l, t, r, b = crop
            a = a[int(H * t):int(H * b), int(W * l):int(W * r)]
    op = a[..., 3] > alpha_thresh
    rgb = a[..., :3].astype(np.int16)
    if colors is None:
        from collections import Counter
        # quantise to a 16-level cube so antialiased fringes collapse onto their parent
        q = (rgb[op] // 16) * 16 + 8
        cnt = Counter(map(tuple, q))
        tot = op.sum()
        colors = []
        for col, n in cnt.most_common(40):
            if n / tot < 0.02:
                break
            if any(sum(abs(np.array(col) - np.array(c))) < 90 for c in colors):
                continue
            sel = np.all(np.abs(rgb[op] - np.array(col)) <= 8, axis=1)
            colors.append(tuple(np.round(rgb[op][sel].mean(axis=0)).astype(int)))
            if len(colors) >= n_auto:
                break
    C = np.array(colors, dtype=np.int16)
    d = np.stack([np.abs(rgb - c).sum(axis=2) for c in C])
    lab = np.argmin(d, axis=0).astype(np.int32)
    lab[~op] = -1
    return lab, [tuple(int(v) for v in c) for c in C], op


def layers_from_labels(lab, colors, pitch, dilate=1, min_mm2=0.10):
    """
    One polygon set per colour. Each mask is dilated by `dilate` px and the
    overlaps are then resolved finest-region-first, so neighbouring colours share
    an EXACT boundary instead of the 1 px seam raw contour tracing leaves behind.
    """
    masks = {}
    k = np.ones((3, 3), np.uint8)
    for i in range(len(colors)):
        m = (lab == i).astype(np.uint8) * 255
        if m.sum() == 0:
            continue
        masks[i] = cv2.dilate(m, k, iterations=dilate) if dilate else m
    order = sorted(masks, key=lambda i: (lab == i).sum())      # finest detail wins
    taken = None
    out = {}
    for i in order:
        pl = mask_to_polys(masks[i], pitch, min_mm2)
        if not pl:
            continue
        g = unary_union(pl)
        if taken is not None:
            g = g.difference(taken)
        g = [p for p in as_polys(g) if p.area > min_mm2]
        if g:
            out[i] = g
        taken = unary_union(pl) if taken is None else unary_union([taken, unary_union(pl)])
    return out          # {colour_index: [Polygon, ...]}


# ---------- layouts ----------
def layout(style, layers, width, margin, bleed=None, loop=True,
           loop_ro=None, loop_rh=None):
    """
    Returns (plate_polygon, {colour_index: [polys]}) positioned in mm, centred on
    the origin, with the key loop unioned into the plate.
    """
    allp = [p for v in layers.values() for p in v]
    u = unary_union(allp)
    lw = u.bounds[2] - u.bounds[0]
    lh = u.bounds[3] - u.bounds[1]

    if style == "tag":
        f = (width - 2 * margin) / lw
        plate_h = lh * f + 2 * margin
        plate = rrect(width, plate_h, min(6.0, plate_h * 0.22))
    elif style == "circle":
        # fit the artwork inside the disc's inscribed rectangle
        R = width / 2
        f = min((width - 2 * margin) / lw, (width * 0.66) / lh)
        plate = Point(0, 0).buffer(R, 84)
    elif style == "squircle":
        f = (width - 2 * margin) / lw
        plate = rrect(width, max(width * 0.62, lh * f + 2 * margin), width * 0.20)
    elif style == "diecut":
        f = width / lw
        plate = unary_union([p.buffer(margin / max(f, 1e-6), join_style=1) for p in allp])
        plate = unary_union(as_polys(sscale(plate, f, f, origin=(0, 0))))
        if isinstance(plate, MultiPolygon):
            plate = max(plate.geoms, key=lambda g: g.area)
        # close the notches the buffer left between glyphs, then drop the hairline
        # counters that survived -- both print as fragile slivers otherwise
        r = margin * 0.9
        plate = unary_union(as_polys(plate.buffer(r, join_style=1).buffer(-r, join_style=1)))
        if isinstance(plate, MultiPolygon):
            plate = max(plate.geoms, key=lambda g: g.area)
        plate = fill_small_holes(plate, min_mm2=max(12.0, margin * margin * 1.6))
    else:
        raise SystemExit("style must be tag|circle|squircle|diecut")

    cx = (u.bounds[0] + u.bounds[2]) / 2
    cy = (u.bounds[1] + u.bounds[3]) / 2

    def place(p):
        return translate(sscale(p, f, f, origin=(0, 0)), -f * cx, -f * cy)

    art = {i: [place(p) for p in v] for i, v in layers.items()}
    if style == "diecut":
        b = plate.bounds
        plate = translate(plate, -(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2)

    if bleed is not None and bleed in art:
        pb = plate.bounds
        grown = []
        for p in art[bleed]:
            b = p.bounds
            if (b[2] - b[0]) > 0.55 * (pb[2] - pb[0]):        # only the wide band bleeds
                grown.append(box(pb[0] - 1, b[1], pb[2] + 1, b[3]).intersection(plate))
            else:
                grown.append(p)
        g = unary_union(grown)
        # re-cut the finer colours out of the widened band, or the parts overlap
        others = [q for i, v in art.items() if i != bleed for q in v]
        if others:
            g = g.difference(unary_union(others))
        art[bleed] = as_polys(g)

    art = {i: [q for p in v for q in as_polys(p.intersection(plate))] for i, v in art.items()}
    art = {i: v for i, v in art.items() if v}
    if loop:
        ro = loop_ro if loop_ro else max(4.6, width * 0.075)
        rh = loop_rh if loop_rh else max(2.4, width * 0.038)
        plate = loop_top(plate, ro=ro, rh=rh)
    return plate, art


def thin_report(polys, nozzle=0.4):
    """Smallest printable feature check: returns (min_stroke_mm, n_thin_features)."""
    import shapely
    worst = 1e9
    thin = 0
    for p in polys:
        # erode by half a nozzle; anything that vanishes was thinner than the nozzle
        e = p.buffer(-nozzle / 2, join_style=1)
        if e.is_empty:
            thin += 1
        # binary search the largest inscribed erosion -> stroke width
        lo, hi = 0.0, 6.0
        for _ in range(18):
            mid = (lo + hi) / 2
            if p.buffer(-mid, join_style=1).is_empty:
                hi = mid
            else:
                lo = mid
        worst = min(worst, 2 * lo)
    return (worst if worst < 1e9 else 0.0), thin


# ---------- spec emission ----------
def clean(p, eps=0.02, simp=0.04):
    """
    Open up pinch points before the outline is handed to Blender.

    A buffer-union outline (diecut especially) often ends up with two boundary
    stretches meeting at a single vertex. That is a legal shapely polygon but a
    non-manifold vertex once filled and extruded, so erode-then-dilate to break
    the contact, and drop slivers the nozzle could not print anyway.
    """
    q = p.buffer(-eps, join_style=1).buffer(eps, join_style=1)
    out = []
    for r in as_polys(q):
        # Douglas-Peucker at `simp` mm: removes the near-collinear wobble a
        # buffer/smoothing pass leaves along a straight edge, which otherwise
        # survives as micro-segments that pinch when the rim is beveled. Blanket
        # point-dropping cannot be used instead -- it deletes small features whole.
        r = r.simplify(simp, preserve_topology=True)
        if r.is_valid and r.area > 4 * eps * eps:
            out.append(r)
    return out or ([p] if p.is_valid else [])


def ring_list(p, rnd=4, min_seg=0.012):
    """
    Emit a ring, dropping points closer together than `min_seg` mm.

    A buffer + simplify outline can leave two vertices a micron apart. Blender
    fills that happily, but the float32 STL round-trip welds them, collapsing the
    edge and quietly making a "manifold" part non-manifold on the way back in.
    """
    def r(cs):
        pts = np.asarray(cs)[:-1]
        out = []
        for x, y in pts:
            if out and (abs(x - out[-1][0]) + abs(y - out[-1][1])) < min_seg:
                continue
            out.append([round(float(x), rnd), round(float(y), rnd)])
        if len(out) > 2 and (abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1])) < min_seg:
            out.pop()
        return out
    return {"shell": r(p.exterior.coords), "holes": [r(h.coords) for h in p.interiors]}


def emit(spec_path, parts, meta):
    spec = {"meta": meta, "parts": []}
    for p in parts:
        spec["parts"].append({
            "name": p["name"], "color": p["color"], "slot": p["slot"],
            "z0": p["z0"], "z1": p["z1"], "bevel": p["bevel"],
            "bevel_bottom": float(p.get("bevel_bottom", 0.0)),
            "polys": [ring_list(r) for q in p["polys"] for r in clean(q)],
        })
    with open(spec_path, "w") as f:
        json.dump(spec, f)
    return spec


# ---------- colour utilities ----------
def srgb_to_lab(c):
    def f(u):
        u = u / 255.0
        u = u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
        return u
    r, g, b = (f(v) for v in c)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 1.00000
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    def g_(t):
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t + 16 / 116)
    fx, fy, fz = g_(x), g_(y), g_(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(a, b):
    la, lb = srgb_to_lab(a), srgb_to_lab(b)
    return math.sqrt(sum((la[i] - lb[i]) ** 2 for i in range(3)))


def assign_slots(colors, merge_de=5.0):
    """Map each colour to a filament slot, merging perceptually identical ones."""
    slots, mapping = [], {}
    for i, c in enumerate(colors):
        hit = next((s for s, sc in enumerate(slots) if delta_e(c, sc) < merge_de), None)
        if hit is None:
            slots.append(c); hit = len(slots) - 1
        mapping[i] = hit + 1                        # 1-indexed filament slot
    return mapping, slots


# ---------- Bambu 3MF ----------
def write_bambu_3mf(path, parts, slot_colors, obj_name="keychain",
                    filament_id="Generic PLA @BBL H2C", ftype="PLA"):
    """
    parts: [(name, slot, trimesh.Trimesh), ...]  slot is 1-indexed and MAY repeat.
    Printer-neutral project settings only -- Studio derives nozzle/flush/printer
    from the selected machine (hand-written printer keys get the file rejected).
    """
    import zipfile
    ids = list(range(2, 2 + len(parts)))

    def mesh_xml(m, oid):
        vs = "".join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(v) for v in m.vertices)
        ts = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in m.faces)
        return ('<object id="%d" type="model"><mesh><vertices>%s</vertices>'
                '<triangles>%s</triangles></mesh></object>' % (oid, vs, ts))

    res = "".join(mesh_xml(m, oid) for oid, (_, _, m) in zip(ids, parts))
    comps = "".join('<component objectid="%d" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' % o for o in ids)
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
             '<metadata name="Application">BambuStudio-01.09.00.00</metadata>\n'
             '<resources>\n' + res +
             '<object id="1" type="model"><components>' + comps + '</components></object>\n'
             '</resources>\n<build>'
             '<item objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0" printable="1"/>'
             '</build>\n</model>\n')

    msp = ""
    for oid, (nm, slot, m) in zip(ids, parts):
        msp += ('    <part id="%d" subtype="normal_part">\n'
                '      <metadata key="name" value="%s"/>\n'
                '      <metadata key="extruder" value="%d"/>\n'
                '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                '      <mesh_stat face_count="%d" edges_fixed="0" degenerate_facets="0" '
                'facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n'
                '    </part>\n' % (oid, nm, slot, len(m.faces)))
    ms = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <object id="1">\n'
          '    <metadata key="name" value="%s"/>\n'
          '    <metadata key="extruder" value="1"/>\n%s  </object>\n'
          '  <plate>\n    <metadata key="plater_id" value="1"/>\n'
          '    <metadata key="plater_name" value=""/>\n'
          '    <metadata key="locked" value="false"/>\n'
          '    <model_instance><metadata key="object_id" value="1"/>'
          '<metadata key="instance_id" value="0"/>'
          '<metadata key="identify_id" value="1"/></model_instance>\n  </plate>\n'
          '  <assemble></assemble>\n</config>\n' % (obj_name, msp))

    cols = ", ".join('"%sFF"' % hexs(c) for c in slot_colors)
    proj = ('{\n  "filament_colour": [%s],\n  "filament_type": [%s],\n'
            '  "filament_settings_id": [%s],\n'
            '  "from": "project",\n  "name": "project_settings",\n'
            '  "version": "01.09.00.00"\n}\n'
            % (cols,
               ", ".join('"%s"' % ftype for _ in slot_colors),
               ", ".join('"%s"' % filament_id for _ in slot_colors)))

    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types '
          'xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
          '<Default Extension="png" ContentType="image/png"/>\n</Types>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
            'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", ms)
        z.writestr("Metadata/project_settings.config", proj)


# ---------- Blender plumbing ----------
def _blender_candidates():
    """$BLENDER first, then the usual install places on Windows / macOS / Linux."""
    import glob
    home = os.path.expanduser("~")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    lad = os.environ.get("LOCALAPPDATA", "")

    def newest(pat):
        return sorted(glob.glob(pat), reverse=True)

    return ([os.environ.get("BLENDER", "")]
            + newest(os.path.join(home, "Tools", "blender*", "blender.exe"))
            + newest(os.path.join(pf, "Blender Foundation", "Blender*", "blender.exe"))
            + (newest(os.path.join(lad, "Programs", "Blender*", "blender.exe")) if lad else [])
            + [os.path.join(pf, "Steam", "steamapps", "common", "Blender", "blender.exe"),
               "/Applications/Blender.app/Contents/MacOS/Blender",
               "blender"])


def find_blender():
    import shutil
    for c in _blender_candidates():
        if not c:
            continue
        if os.path.isfile(c):
            return c
        w = shutil.which(c)
        if w:
            return w
    raise SystemExit("Blender not found (needs 4.2+). Install it from blender.org, or set the "
                     "BLENDER environment variable to the full path of blender.exe.")


def run_blender(script, args, quiet=True):
    import subprocess
    cmd = [find_blender(), "--background", "--factory-startup",
           "--python", os.path.join(os.path.dirname(os.path.abspath(__file__)), script),
           "--"] + [str(a) for a in args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-4000:])
        print(r.stderr[-4000:])
        raise SystemExit(f"blender {script} failed ({r.returncode})")
    return r.stdout


def main():
    ap = argparse.ArgumentParser(description="flat brand logo -> multi-colour keychain (Blender engine)")
    ap.add_argument("--image", required=True)
    ap.add_argument("--name", default="keychain")
    ap.add_argument("--out", default="./keychains")
    ap.add_argument("--style", default="tag", choices=["tag", "circle", "squircle", "diecut"])
    ap.add_argument("--width", type=float, default=70.0, help="overall width / diameter (mm)")
    ap.add_argument("--margin", type=float, default=5.0, help="clear space around the artwork (mm)")
    ap.add_argument("--plate-thick", type=float, default=3.0)
    ap.add_argument("--relief", type=float, default=1.6)
    ap.add_argument("--plate-color", default=None,
                    help="hex; default = the logo's lightest colour")
    ap.add_argument("--colors", default=None,
                    help="comma hex list of the brand colours (e.g. '#A6D823,#FFFFFF'), or a "
                         "NUMBER to auto-detect that many colours; default = auto-detect up to 4")
    ap.add_argument("--crop", default=None,
                    help="l,t,r,b fractions of the source image to use (e.g. 0,0,1,0.815)")
    ap.add_argument("--bleed", default=None,
                    help="hex of the colour whose wide band should run to the plate edge")
    ap.add_argument("--bevel-plate", type=float, default=None)
    ap.add_argument("--bevel-relief", type=float, default=None)
    ap.add_argument("--bevel-base", type=float, default=None,
                    help="chamfer on the bed-facing edge; suppresses elephant foot")
    ap.add_argument("--no-loop", action="store_true")
    ap.add_argument("--loop-ro", type=float, default=None,
                    help="key-loop OUTER radius mm (default width*0.075)")
    ap.add_argument("--loop-rh", type=float, default=None,
                    help="key-loop HOLE radius mm; ro-rh is the ring wall, "
                         "keep it >=1.4 mm for strength and <=2.0 mm to stay slim")
    ap.add_argument("--filament", default="Generic PLA @BBL H2C")
    ap.add_argument("--no-render", action="store_true")
    args = ap.parse_args()

    # A die-cut outline is far more concave than a tag or disc, and the bevel runs
    # unclamped (see blender_build.py) -- at tag-sized offsets it self-intersects in
    # the tight notches between glyphs, which shows up as black shading, not as a
    # failed manifold check. Scale the defaults to the style unless told otherwise.
    dflt = (0.20, 0.12, 0.15) if args.style == "diecut" else (0.35, 0.20, 0.20)
    if args.bevel_plate is None:
        args.bevel_plate = dflt[0]
    if args.bevel_relief is None:
        args.bevel_relief = dflt[1]
    if args.bevel_base is None:
        args.bevel_base = dflt[2]

    os.makedirs(args.out, exist_ok=True)
    crop = tuple(float(v) for v in args.crop.split(",")) if args.crop else None
    n_auto, cols_in = 4, None
    if args.colors and args.colors.strip().isdigit():
        n_auto = max(1, int(args.colors))
    elif args.colors:
        cols_in = [hexp(c) for c in args.colors.split(",")]

    lab, colors, _ = segment_flat(args.image, colors=cols_in, n_auto=n_auto, crop=crop)
    layers = layers_from_labels(lab, colors, pitch=1.0 / lab.shape[1], dilate=1, min_mm2=0.0)
    bleed_i = None
    if args.bleed:
        t = hexp(args.bleed)
        bleed_i = min(layers, key=lambda i: delta_e(colors[i], t))
    plate, art = layout(args.style, layers, args.width, args.margin, bleed_i,
                        not args.no_loop, args.loop_ro, args.loop_rh)

    # plate colour: explicit, else the lightest brand colour (logos sit on white)
    plate_rgb = hexp(args.plate_color) if args.plate_color else \
        max(colors, key=lambda c: srgb_to_lab(c)[0])

    ordered = [plate_rgb] + [colors[i] for i in art]
    slot_of, slot_colors = assign_slots(ordered)

    z0, z1 = 0.0, args.plate_thick
    parts = [dict(name="plate", color=list(plate_rgb), slot=slot_of[0], z0=z0, z1=z1,
                  bevel=args.bevel_plate, bevel_bottom=args.bevel_base, polys=[plate])]
    print(f"\n  plate  {hexs(plate_rgb)}  slot {slot_of[0]}   "
          f"{plate.bounds[2]-plate.bounds[0]:.1f} x {plate.bounds[3]-plate.bounds[1]:.1f} mm")
    for k, i in enumerate(art):
        mn, thin = thin_report(art[i])
        nm = "c%d_%s" % (k + 1, hexs(colors[i])[1:])
        parts.append(dict(name=nm, color=list(colors[i]), slot=slot_of[k + 1],
                          z0=z1, z1=z1 + args.relief, bevel=args.bevel_relief,
                          bevel_bottom=0.0, polys=art[i]))
        flag = "  <-- BELOW 0.4 mm NOZZLE" if mn < 0.42 else ("  (thin)" if mn < 0.8 else "")
        print(f"  {nm:16s} {hexs(colors[i])}  slot {slot_of[k+1]}   "
              f"{len(art[i]):3d} islands  min stroke {mn:.2f} mm{flag}")

    spec_path = os.path.join(args.out, args.name + "_spec.json")
    emit(spec_path, parts, {"name": args.name, "width": args.width})

    out = run_blender("blender_build.py", [spec_path, args.out, args.name])
    keep = False
    for line in out.splitlines():
        if "BUILD_REPORT_START" in line:
            keep = True; continue
        if "BUILD_REPORT_END" in line:
            keep = False; continue
        if keep:
            print(" ", line.rstrip())

    # assemble the Bambu 3MF from the per-part STLs Blender wrote
    import trimesh
    tri_parts = []
    for p in parts:
        f = os.path.join(args.out, "parts", args.name, p["name"] + ".stl")
        if not os.path.exists(f):
            continue
        m = trimesh.load(f, force="mesh")
        m.merge_vertices()
        tri_parts.append((p["name"], p["slot"], m))
    mf = os.path.join(args.out, args.name + "_color.3mf")
    write_bambu_3mf(mf, tri_parts, slot_colors, obj_name=args.name, filament_id=args.filament)

    # single-colour STL: a true union, not a pile of touching shells. Blender's
    # EXACT solver mis-handles the perfectly coincident walls where glyphs are cut
    # out of a band; manifold3d takes them in its stride.
    stl = os.path.join(args.out, args.name + ".stl")
    meshes = [m for _, _, m in tri_parts]
    try:
        solid = trimesh.boolean.union(meshes, engine="manifold")
    except Exception as e:
        print("  union fallback (%s)" % e)
        solid = trimesh.util.concatenate(meshes)
    solid.export(stl)
    print(f"  union : watertight={solid.is_watertight}  "
          f"{solid.volume/1000:.2f} cm3  ~{solid.volume/1000*1.24:.1f} g PLA")

    print(f"\n  STL   : {os.path.join(args.out, args.name + '.stl')}")
    print(f"  3MF   : {mf}")
    print(f"  BLEND : {os.path.join(args.out, args.name + '.blend')}")
    print(f"  slots : " + "  ".join("%d=%s" % (i + 1, hexs(c)) for i, c in enumerate(slot_colors)))

    if not args.no_render:
        png = os.path.join(args.out, args.name + "_preview.png")
        run_blender("blender_render.py", [os.path.join(args.out, args.name + ".blend"), png])
        print(f"  PNG   : {png}")


if __name__ == "__main__":
    main()
