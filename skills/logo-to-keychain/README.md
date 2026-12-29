# logo-to-keychain

A Claude Code skill that turns a **logo, a flat drawing or a name** into a **print-ready multi-colour keychain** (also tags, charms, fridge magnets): a watertight `.stl` plus a **Bambu Studio `.3mf`** with every colour already on its own filament slot.

| Input | Result (Blender preview) |
|---|---|
| ![input](examples/example_logo_input.png) | ![keychain](examples/example_brandmark.png) |

## What you need

- **Python 3.10+** with `numpy pillow opencv-python shapely trimesh manifold3d mapbox_earcut lxml` (the install prompt installs them).
- **Blender 4.2+** (free, blender.org) for `brandmark` mode, the best-looking one. The other two modes are pure Python.
- **Bambu Studio** (free) to open and slice the `.3mf`. Any slicer opens the `.stl`.
- No accounts, no API keys, no cost. Everything runs on your computer.

## Install: paste this into Claude Code

```text
Install the logo-to-keychain skill for me. Clone https://github.com/guyaga/logo-to-keychain into my Claude skills folder as ~/.claude/skills/logo-to-keychain (on Windows %USERPROFILE%\.claude\skills\logo-to-keychain, quote the path); if that folder already exists and is a git clone, run `git pull` in it instead. Install the Python packages with `python -m pip install numpy pillow opencv-python shapely trimesh manifold3d mapbox_earcut lxml` (on Mac/Linux `python3`). Check whether Blender 4.2 or newer can be found (the BLENDER environment variable, a standard install, or `blender` on PATH) and tell me in one line whether brandmark mode is ready, with the download link blender.org if it is not. Then run `python -X utf8 ~/.claude/skills/logo-to-keychain/scripts/brandmark.py --help` to confirm it works.
```

Also part of the **Sparta 3D Print** pack (github.com/guyaga/sparta-3d-print) together with Meshy models and Bambu printing.

## First requests to try

- "Make a keychain from this logo, 45 mm, round." (attach a PNG or SVG export)
- "Make a name keychain that says MAYA, die-cut, black letters on a white plate."
- "Turn this flat cartoon into a 4-colour charm."
- "Make a 70 mm tag from our logo and drop the small tagline if it is too thin to print."

## Three modes

- **brandmark** *(preferred for real logos)*: a flat logo with 2-5 solid colours becomes a layered tag with every colour on its own part, chamfered edges and intact text. Built through the Blender command line, so you also get an editable `.blend` and Cycles renders. Styles `tag`, `circle`, `squircle`, `diecut`.
- **logo** (trimesh): your logo as one silhouette on a shaped tag, with an optional tagline. 9 styles (`baseball`, `circle`, `tag`, `dogtag`, `hexagon`, `shield`, `diecut`, `triangle`, `squircle`).
- **mascot** (trimesh): a flat 3-4 colour cartoon becomes a layered charm.

```bash
# a logo, one part per colour, built in Blender (about 2 minutes, most of it the render)
python -X utf8 scripts/brandmark.py --image logo.png --style circle --colors 2 --width 45 --name mylogo --out ./keychains

# a logo on a baseball-patch tag with an arched tagline
python -X utf8 scripts/keychain.py --mode logo --image logo.png --style baseball --tagline "MYBRAND.COM" \
  --base-color "#141414" --logo-color "#FFFFFF" --accent-color "#E0322B" --width 70 --name mybrand --out ./keychains

# a mascot charm from a flat cartoon
python -X utf8 scripts/keychain.py --mode mascot --image cartoon.png \
  --palette "#141414,#5F632F,#EBD6AA,#D43122" --width 70 --name mascot --out ./keychains
```

Each run writes `<name>.stl`, `<name>_color.3mf` and a preview. `brandmark` also writes `<name>.blend`, per-colour STLs under `parts/`, and `_preview_hero.png` / `_preview_top.png`.

## Print

Flat, back down, **no supports**. 3 mm plate + about 1.5 mm relief. Open the `.3mf` in Bambu Studio: colours are pre-assigned to filament slots (the build prints the order, for example `slots : 1=#FFFFFF 2=#F26B1D`); load the AMS to match. Scale freely in the slicer.

No API keys required. MIT.
