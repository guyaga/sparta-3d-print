# logo-to-keychain

A Claude Code skill that turns a **logo, a flat drawing or a name** into a **print-ready multi-colour keychain** (also tags, charms, fridge magnets): a watertight `.stl` plus a **Bambu Studio `.3mf`** with every colour already on its own filament slot.

## At a glance

- **What it makes:** a print-ready multi-colour keychain, tag, charm or magnet from a logo, flat drawing or name: a watertight `.stl`, a Bambu Studio `.3mf` with every colour on its own filament slot, and a preview render.
- **Good for:** a branded keychain from a company logo; a name keychain or tag; a flat cartoon turned into a 3-4 colour charm; small giveaways and fridge magnets.
- **Models and tools:** no AI models. Python (OpenCV, shapely, trimesh, manifold3d) for the 2D tracing and the `.3mf`; Blender 4.2+ for `brandmark` mode (optional, the best-looking mode); Bambu Studio or any slicer to print.
- **What you need:** Python 3.10+ with `python -m pip install numpy pillow opencv-python shapely trimesh manifold3d mapbox_earcut lxml`; Blender 4.2+ from blender.org for `brandmark` mode; Bambu Studio (free) to slice. No accounts and no API keys: it runs with no key.
- **Cost:** free. Everything runs on your computer (only filament to print it).
- **Time:** about 1-2 minutes per build in Blender, most of it the preview render; the Python-only modes are faster.
- **Works with:** the Sparta 3D Print pack (sparta-3d-print: meshy-3d-print for sculptural figures, bambu-studio-ai for slicing and printing), brand-kit, nano-banano-pro.
- **Install:** Members: copy the install prompt from the skill's page at guyaga.club. Or by hand: `git clone https://github.com/guyaga/logo-to-keychain ~/.claude/skills/logo-to-keychain`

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

---

Made by Guy Aga for **Sparta by Guyaga**, the Hebrew-first AI club at https://guyaga.club. Members get the step-by-step video for this skill, the courses, hourly AI news and the community.
