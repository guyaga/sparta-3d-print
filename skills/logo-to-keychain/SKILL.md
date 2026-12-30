---
name: logo-to-keychain
description: Turn a logo, wordmark, flat drawing, cartoon or a name into a print-ready MULTI-COLOUR keychain, tag, charm, badge, pendant or fridge magnet - a watertight STL plus a Bambu Studio .3mf with every colour already on its own AMS filament slot, and a preview render. Local and free, no API keys. Use when the user wants a keychain, name tag, charm or magnet from a logo, brand mark, text or flat cartoon, or a multi-colour flat print from an image. Uses direct extrusion (not Meshy) so flat designs print clean; for sculptural figures use meshy-3d-print.
---

# Logo → Keychain

Turn a brand logo (or a flat cartoon character) into a **print-ready, multi-colour keychain**. Output per design: a single-colour `.stl`, a **Bambu Studio `.3mf`** with every colour already assigned to a filament slot, a `.blend` you can keep editing, and Cycles preview renders.

**Why not Meshy?** Meshy image-to-3D is for *organic/sculptural* objects and prints rough (not watertight, no flat back). Flat logo/charm keychains should be **extruded** — exact edges, watertight, flat-backed, cleanly separable into colours. (For sculptural figurines use the `meshy-3d-print` skill instead.)

## Engines

| | |
|---|---|
| **Blender** (`brandmark` mode) | `blender_build.py` + `blender_render.py`, driven headless. Gives chamfered edges, robust even-odd hole filling, an editable `.blend`, and Cycles product renders. |
| **trimesh** (`logo` / `mascot` modes) | `keychain.py` — no Blender needed, but square edges and a flat matplotlib preview. |

The split is deliberate. **2D stays in Python** (OpenCV traces the logo's colour partition exactly; Blender has no better tool for that) and **3D goes to Blender** (bevels, fill, an editable scene, real renders). The Bambu `.3mf` is written in Python either way — Blender has no 3MF exporter that writes Bambu's per-part `extruder` metadata.

```
pip install numpy pillow opencv-python shapely trimesh manifold3d mapbox_earcut
```
Blender (4.2+) is only needed for `brandmark` mode. It is found via the `BLENDER` env var, else the newest `~\Tools\blender*\blender.exe`, `C:\Program Files\Blender Foundation\Blender*\blender.exe`, `%LOCALAPPDATA%\Programs\Blender*`, Steam, `/Applications/Blender.app`, or `blender` on PATH. If it lives somewhere else: `$env:BLENDER = "C:\path\to\blender.exe"` (PowerShell) or `export BLENDER=/path/to/blender` (bash).

Windows: run the scripts as `python -X utf8 scripts\brandmark.py ...` (PowerShell or Git Bash) and quote any path with spaces. Mac/Linux: `python3`. A build takes 1-2 minutes, most of it the Cycles preview render; `--no-render` skips it.

## Three modes

### 1) brandmark mode — a flat vector logo → layered tag *(preferred for real logos)*
```bash
python scripts/brandmark.py \
  --image brand_logo.png --style tag --width 70 --margin 5 \
  --colors "#A6D823,#706D6E,#FFFFFF" --plate-color "#FFFFFF" \
  --crop 0,0,1,0.815 --relief 1.6 --name brand_tag70 --out ./keychains

# quickest: a 2-colour mark on a 45 mm disc, colours auto-detected
python -X utf8 scripts/brandmark.py --image lambda.png --style circle --colors 2 --width 45 --name lambda --out ./keychains
```
- **`--style`**: `tag` (rounded rectangle), `circle`, `squircle`, `diecut` (the artwork *is* the shape).
- **`--colors`**: the brand palette as hex (`"#A6D823,#FFFFFF"`), or a number (`--colors 2`) to auto-detect that many flat colours. Omit to auto-detect up to 4.
- **`--plate-color`**, **`--relief`** (mm, default 1.6), **`--width`** (mm), **`--margin`** (mm): plate colour, raised height, overall size, clear space.
- **`--crop l,t,r,b`**: fractions of the source to use — the way to drop a strapline that is too fine to print, or to isolate the symbol from a lockup.
- **`--bleed "#RRGGBB"`**: run that colour's wide band out to the plate edge.
- Colours sharing a slot are merged automatically at **ΔE < 5** (CIELAB), so a white plate and white text cost one filament, not two.
- Prints a **min-stroke report per colour** before building. Read it (see below).

### 2) logo mode — a logo/wordmark on a shaped tag (trimesh)
```bash
python scripts/keychain.py --mode logo --image LOGO.png --style baseball \
  --tagline "MYBRAND.COM" --base-color "#141414" --logo-color "#F2F1ED" \
  --accent-color "#D43122" --width 70 --name mybrand --out ./keychains
```
9 styles: `baseball`, `circle`, `tag`, `dogtag`, `hexagon`, `shield`, `diecut`, `triangle`, `squircle`. Treats the logo as a single silhouette — one colour, plus a ring/tagline accent.

### 3) mascot mode — a flat cartoon → layered charm (trimesh)
```bash
python scripts/keychain.py --mode mascot --image cartoon.png \
  --palette "#141414,#5F632F,#EBD6AA,#D43122" --width 70 --name mascot --out ./keychains
```
k-means clusters the flat colours and snaps them to `--palette` (first = darkest/base). For *cartoons*, not logos — its median blur and despeckle will melt small text.

## A name or text only

Render the text to a PNG first, then run `brandmark` on it (`--style diecut` for letters that are the shape, `tag` for a plate). Use a bold font: strokes under 0.8 mm at the final width do not print.

```bash
python -X utf8 -c "from PIL import Image,ImageDraw,ImageFont;f=ImageFont.truetype('arialbd.ttf',300);im=Image.new('RGBA',(1600,450));ImageDraw.Draw(im).text((30,40),'MAYA',font=f,fill='#141414');im.save('name.png')"
python -X utf8 scripts/brandmark.py --image name.png --style tag --colors "#141414" --plate-color "#FFFFFF" --width 60 --name maya --out ./keychains
```
(On Mac use a font path such as `/System/Library/Fonts/Supplemental/Arial Bold.ttf`.)

## Recommended flow

1. **Get the best source you can.** Ask for a transparent PNG or SVG. A 200 px logo cannot make crisp Hebrew text; ask for a bigger copy before settling.
2. **Measure before choosing a size.** Run the min-stroke report and pick the width from it, not the other way round. This is the step that decides the design.
3. **Rasterise the 2D layout and look at it** before building any 3D. Several defects (a band that swallowed its own text, a loop through a letter) were only visible this way.
4. **Build**, then **look at the Cycles render**, then hand over the `.3mf`.

## Print notes (tell the user)
- Prints **flat, back down, no supports** — the loop hole is vertical and the relief rises from the plate.
- Defaults: 3 mm plate + 1.4–1.6 mm relief. 0.2 mm layers, ~15 % infill, 0.4 nozzle.
- Only the relief layers change colour; the plate below is single-colour, so tool changes are limited to the top ~8 layers. Still run **Purging volumes → auto-calc**.
- Colours are pre-tagged to filament slots — load the AMS in the order the build printed (`slots : 1=… 2=… 3=…`), which is per-file, not fixed.
- Scale freely in the slicer; geometry is watertight.

## Tips learned

- **The strapline is usually the thing that decides the size.** A typical small strapline is an 8 px stroke on a 1024 px logo — 0.55 mm at a 70 mm tag, with many counters under 0.4 mm. It needs a ~100 mm plate to print, so at keychain scale you **crop it off**; a 16 px band of text above it prints fine down to ~60 mm. Measure the source's stroke width in pixels, multiply by `width_mm / image_px`, and compare against 0.8 mm before promising a size.
- **Never segment a logo with the cartoon path.** k-means + median blur + despeckle destroys text. `brandmark` classifies pixels to the nearest brand colour with no smoothing at all.
- **Dilate each colour mask by 1 px and resolve overlaps finest-region-first.** Raw contour tracing of adjacent masks leaves a 1 px seam between colours — a hairline gap in the print. Growing then subtracting in priority order gives neighbouring colours an exactly shared edge.
- **Chamfer the top rim only.** A bevel applied to the whole slab opens a V-groove where a raised colour meets the plate. `blender_build.py` selects edges whose two faces are one up-facing and one side-facing, and bevels just those. The plate gets a *separate, smaller* bottom chamfer (0.25 mm against the top's 0.6 mm) — enough to suppress elephant foot without eating the first-layer contact patch of a small part.
- **`bmesh.ops` do not refresh face normals — call `bm.normal_update()`.** Without it `f.normal` is stale when the rim test runs, the test matches nothing, and the chamfer *silently* never happens. This shipped looking fine: the renders had plausible edge highlights and every part was manifold. It was only caught by measuring the part's width at its top vs its mid-height. **Verify a geometric feature by measuring the geometry, not by looking at a render of it.**
- **Turn `clamp_overlap` OFF for the bevel.** It throttles the entire selected edge set down to the single tightest corner, so one concave notch on a traced contour drags a requested 0.6 mm chamfer down to 0.07 mm. Unclamped, all parts still came out manifold; measure the profile to confirm rather than assuming either way.
- **Triangulate and dissolve degenerates in Blender, not in the STL exporter.** The curve fill leaves large n-gons; the exporter fans them into zero-area slivers at every nearly-collinear contour vertex. Those slivers are what make manifold3d reject a mesh with *"Not all meshes are volumes!"* even though every part reports watertight.
- **Douglas-Peucker, never blanket point-dropping.** Dropping every vertex closer than *d* to its neighbour deletes small features whole — it cut a grey layer from 0.246 to 0.063 cm³. `simplify(0.04)` removes the same near-collinear wobble while leaving distinct features intact.
- **Clean polygons before handing them to Blender.** A buffer-union outline (die-cut especially) ends up with two boundary stretches meeting at a single vertex — legal in shapely, non-manifold once filled and extruded. `erode(0.02) → dilate(0.02) → simplify` fixes it, and cut the plate from 2884 to 788 vertices as a bonus.
- **A die-cut of a wordmark needs its counters filled and its notches closed.** Otherwise the buffer leaves a hairline slot inside an `n` and a pinhole inside an `o`. Close with `buffer(+r).buffer(-r)`, then drop interior rings under ~12 mm².
- **Bridge the key loop with a neck.** Union a ring onto a die-cut outline whose top edge is off-centre and the ring floats free as a second body.
- **Shrink surfaces 5 µm before rendering.** Adjacent colour parts share exactly coincident vertical walls, which is right for printing but z-fights in Cycles as black streaks across the very text you are checking. It looks exactly like broken geometry; it isn't. Pull every vertex 0.005 mm along its normal in the render script only.
- **Render with `Standard`, not AgX.** These previews exist to check brand colour; a filmic curve desaturates exactly the hues being judged. A 0.2 mm layer-line bump makes the preview read as a print rather than as CAD.
- **Union the single-colour STL in manifold3d, not in Blender.** Neighbouring colour parts share exactly coincident walls (white glyphs cut out of a green band come from the same shapely difference). Blender's EXACT solver mis-handles that and returns an inside-out or non-watertight result; `trimesh.boolean.union(..., engine="manifold")` fuses them correctly. The `.3mf` keeps the parts separate — only the STL wants them merged.
- **`recalc_face_normals` guarantees consistent winding, not *outward* winding.** A fill built from a clockwise spline comes out inside-out, reads as negative volume, and poisons the merged STL. Settle it on `bm.calc_volume(signed=True)` and flip if negative.
- **Namespace per-part output.** Several variants built into one `--out` will otherwise overwrite each other's `parts/plate.stl`, and a later inspection silently reads a mix of two designs.
- White text inside a coloured band is **flush, not recessed** — the band carries the glyphs as holes and the glyphs are their own part at the same height, sharing the plate's white slot.

See `examples/` for an input logo and the brandmark result.

Part of Sparta by Guyaga (https://guyaga.club). If you copy or adapt this skill, keep this credit.
