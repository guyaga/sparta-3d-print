# logo-to-keychain

Turn any **logo, wordmark, or flat cartoon** into a **print-ready, multi-colour keychain** — a watertight `.stl` plus a **Bambu Studio `.3mf`** with each colour already assigned to a filament. A Claude Code skill.

![styles](examples/showcase_styles.png)

## What it does

- **brandmark mode** *(preferred for real logos)* — takes a flat vector-style logo with 2–5 solid brand colours and rebuilds it as a layered tag with **every colour on its own part**, edges chamfered, text intact. Built through the **Blender CLI**, so you also get an editable `.blend` and Cycles product renders.
- **logo mode** — drops your logo onto a shaped tag and raises it in colour: 9 styles (`baseball`, `circle`, `tag`, `dogtag`, `hexagon`, `shield`, `diecut`, `triangle`, `squircle`), optional tagline, full colour control, integrated keychain loop.
- **mascot mode** — takes a flat 3–4 colour cartoon (e.g. a GPT-Image cartoon of a person/brand character) and builds a **layered colour charm** by segmenting the flat colours.

It uses **direct geometric extrusion**, so designs come out **watertight, flat-backed, and clean to print**. 2D contour work stays in OpenCV/shapely (exact tracing of the logo's colour partition); `brandmark` hands the outlines to **Blender** for filling, extrusion, chamfering and rendering; the Bambu `.3mf` is written in Python either way — and each colour is a separate part, so Bambu's AMS prints them in the right filament with zero setup. (For *sculptural* 3D objects, use Meshy instead — this is for flat charms/tags.)

## Install

It's a Claude Code skill — drop the folder in your skills directory and invoke `/logo-to-keychain`, or run the engine directly:

```bash
pip install numpy pillow opencv-python shapely trimesh manifold3d mapbox_earcut
```

## Use

```bash
# a real brand logo, one part per brand colour, built in Blender
python scripts/brandmark.py --image logo.png --style tag --width 70 --margin 5   --colors "#A6D823,#706D6E,#FFFFFF" --plate-color "#FFFFFF"   --name mybrand --out ./keychains

# logo on a baseball-patch tag, brand colours, with an arched tagline
python scripts/keychain.py --mode logo --image logo.png \
  --style baseball --tagline "MYBRAND.COM" \
  --base-color "#141414" --logo-color "#FFFFFF" --accent-color "#E0322B" \
  --width 70 --name mybrand --out ./keychains

# mascot charm from a flat cartoon
python scripts/keychain.py --mode mascot --image cartoon.png \
  --palette "#141414,#5F632F,#EBD6AA,#D43122" --width 70 --name mascot --out ./keychains
```

Each run writes `<name>.stl`, `<name>_color.3mf` and a preview. `brandmark` additionally writes `<name>.blend`, per-colour STLs under `parts/`, and `_preview_hero.png` / `_preview_top.png` rendered in Cycles.

`brandmark` needs Blender 4.2+ on `$BLENDER` or in a standard install location; the other two modes are pure Python.

## Print

Flat, back down, **no supports**. 3 mm base + 2 mm relief by default. Open the `.3mf` in Bambu Studio — colours are pre-assigned to filaments 1/2/3 (base, logo, accent); set your AMS slots to match. Scale freely in the slicer.

## Examples

| Logo charm | Mascot charm |
|---|---|
| ![2color](examples/example_2color.png) | ![mascot](examples/example_mascot.png) |

---

No API keys required. MIT.
