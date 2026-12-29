---
name: bambu-studio-ai
description: "Bambu Lab printer control and print prep: analyze a model for printability (supports, walls, watertight, fit), repair/orient/scale it, colorize for AMS, preview, open in Bambu Studio, send to the printer over LAN or cloud, and monitor the job. Use for printer status, slicing, AMS filament, 'is this printable', 'does it need supports', 'send it to the printer', or any Bambu Lab task (A1 Mini, A1, P1S, P2S, X1C, X1E, H2C, H2S, H2D, X2D). For a NEW model from a sentence or photo use meshy-3d-print first; for a flat logo or keychain use logo-to-keychain."
version: "1.0.2"
license: MIT
author: Yixuan He (heyixuan2) - packaged with fixes in Sparta 3D Print (guyaga.club)
metadata:
  openclaw:
    emoji: "🖨️"
    os: ["macos"]
    os_note: "Core scripts (analyze, generate, colorize, search) work cross-platform. macOS required for: Bambu Studio integration (open -a), Homebrew cask installs, macOS notifications (osascript). Linux/Windows users can run the Python scripts directly but lose BS integration."
    requires:
      bins: ["python3", "pip3"]
    install:
      - id: pip-deps
        kind: pip
        packages: ["bambulabs-api", "bambu-lab-cloud-api", "requests", "trimesh", "numpy", "Pillow", "ddgs", "pygltflib", "cryptography", "paho-mqtt", "scipy", "manifold3d"]
        required: true
      - id: ffmpeg
        kind: brew
        package: ffmpeg
        optional: true
        label: "Camera snapshots (LAN mode)"
      - id: bambu-studio
        kind: cask
        package: bambu-studio
        optional: true
        label: "Model preview and manual slicing (macOS)"
      - id: blender
        kind: cask
        package: blender
        optional: true
        label: "Multi-color pipeline + HQ preview rendering (macOS)"
      - id: orcaslicer
        kind: cask
        package: orcaslicer
        optional: true
        label: "Optional CLI slicing backend (macOS)"
env:
  - name: BAMBU_MODE
    required: false
    description: "Connection mode: local (default, recommended) or cloud"
  - name: BAMBU_MODEL
    required: false
    description: "Printer model (e.g., X2D, H2D, A1 Mini, X1C)"
  - name: BAMBU_EMAIL
    required: false
    description: "Bambu account email (cloud mode only)"
  - name: BAMBU_IP
    required: false
    description: "Printer LAN IP (local mode only)"
  - name: BAMBU_SERIAL
    required: false
    description: "Printer serial number (local mode only)"
  - name: BAMBU_ACCESS_CODE
    required: false
    description: "LAN access code from printer touchscreen (local mode only)"
  - name: BAMBU_VERIFY_CODE
    required: false
    description: "Cloud login verification code (one-time, cloud mode only)"
  - name: BAMBU_DEVICE_ID
    required: false
    description: "Cloud device ID (auto-detected, cloud mode only)"
  - name: BAMBU_3D_PROVIDER
    required: false
    description: "AI 3D gen provider: meshy, tripo, printpal, 3daistudio, rodin (optional)"
  - name: BAMBU_3D_API_KEY
    required: false
    description: "API key for chosen 3D generation provider (optional)"
secrets:
  - name: BAMBU_PASSWORD
    required_when: "mode=cloud"
    storage: ".secrets.json"
    description: "Bambu Lab account password (cloud mode only)"
  - name: BAMBU_ACCESS_CODE
    required_when: "mode=local"
    storage: ".secrets.json"
    description: "LAN access code from printer Settings → Device (local mode only)"
  - name: BAMBU_3D_API_KEY
    required_when: "3D generation enabled"
    storage: ".secrets.json"
    description: "API key from chosen 3D generation provider (optional)"
---

# 🖨️ Bambu Studio AI

Request → Collect Info → Search/Generate → Analyze(11pt) → [Colorize] → Preview(chat) → Open BS → [User Slices in BS] → Confirm → Print → Monitor

> **Sparta 3D Print pack notes (Windows-first)**
> - Run every script as `python -X utf8 scripts/<name>.py ...` (PowerShell or Git Bash; `python3` on Mac/Linux). Quote paths with spaces.
> - Do **not** add `-I` (isolated mode): the scripts import `common.py` from their own folder and `-I` breaks that.
> - Fixed here: the overhang check no longer counts faces lying on the build plate, so flat-bottomed models (cubes, keychains, figurine bases) are no longer falsely flagged "supports: needed". Regression test: `tests/test_bed_contact_overhang.py`.
> - Analysis, repair, colorize, search, parametric and the LAN MQTT/FTP send work on Windows. Opening Bambu Studio automatically (`open -a`), Homebrew installs and desktop notifications are macOS-only; on Windows, open the exported `.3mf` in Bambu Studio yourself. Printer control is most polished on a Mac.
> - Printer keys (LAN mode): IP, serial and access code go in `config.json` / `.secrets.json` (copy from `config/*.example.json`). Both are git-ignored. Never paste them into chat or commit them.

Pre-check: If `config.json` does not exist → run First-Time Setup before any operation.

**At the start of each turn:** If handling a print request, re-read the Pipeline Checklist and Compliance Rules. Ensure you are not skipping any MUST step.

---

## ⛔ COMPLIANCE RULES — Follow Strictly

**Before every action, verify you are not violating these rules:**

| Rule | Meaning |
|------|---------|
| **MUST** | Non-negotiable. Skip = failure. |
| **NEVER** | Forbidden. Doing it = failure. |
| **WAIT** | Do not proceed until user responds. |

### NEVER Do These
- ❌ **NEVER skip Information Collection** — Always ask: model source (search/generate), dimensions (if generating), single/multi-color, material
- ❌ **NEVER generate without dimensions** — MUST ask "How big? e.g., 80mm tall" before `generate.py`
- ❌ **NEVER skip analyze** — Every model MUST go through `analyze.py --orient --repair`
- ❌ **NEVER skip preview** — MUST send preview image/GIF to chat before opening Bambu Studio. User must SEE the model.
- ❌ **NEVER skip Bambu Studio confirmation** — MUST open in BS, tell user to inspect, WAIT for explicit "looks good" / "print it"
- ❌ **NEVER auto-print** — No `bambu.py print` without user confirmation. AI models have errors.
- ❌ **NEVER skip model source choice** — MUST ask user: search vs generate vs not sure (default: search first)

### MUST Do These (in order)
1. **Collect info** → Ask model source, dimensions (if generate), colors, material
2. **Get model** → Search or generate per user choice
3. **Analyze** → `analyze.py --orient --repair` on every model
4. **Preview to chat** → `preview.py --views turntable` → **send image/GIF to user**
5. **Open Bambu Studio** → Mac: `open -a "BambuStudio" model.3mf`; Windows: `Start-Process "$env:ProgramFiles\Bambu Studio\bambu-studio.exe" -ArgumentList '"<full path>.3mf"'` (or .stl/.obj)
6. **User slices in Bambu Studio** → Tell user to slice, inspect, and confirm
7. **Wait for confirmation** → Do not proceed until user says ready
8. **Print** → Only after confirmation

> **Note:** `slice.py` (CLI slicing) is **optional**: use it when the user wants print time and grams without opening anything, or asks for CLI slicing. It uses Bambu Studio's own command line (tested on Windows with Bambu Studio 2.0, Dec 2026), else OrcaSlicer (same flags), and prints the print time and grams. Always pass `--no-detect --printer <model>` unless the printer is configured. The default is still that the user slices in Bambu Studio, where they can adjust supports and infill visually.

### Pipeline Checklist (verify before claiming done)
```
[ ] Info collected (source, dimensions, colors, material)
[ ] Model obtained (search/generate/download)
[ ] analyze.py --orient --repair run
[ ] Preview image/GIF sent to chat
[ ] Opened in Bambu Studio
[ ] User sliced + inspected in Bambu Studio
[ ] User confirmed "looks good" / "print it"
[ ] Print started (only after confirmation)
```

---

## Quick Reference

| I want to... | Command |
|---|---|
| Printer status | `python3 scripts/bambu.py status` |
| Print progress | `python3 scripts/bambu.py progress` |
| Printer hardware info | `python3 scripts/bambu.py info` |
| Start a print | `python3 scripts/bambu.py print <file> --confirmed` |
| Pause / Resume / Cancel | `python3 scripts/bambu.py pause\|resume\|cancel` |
| Speed mode | `python3 scripts/bambu.py speed silent\|standard\|sport\|ludicrous` |
| Light on/off | `python3 scripts/bambu.py light on\|off` |
| AMS filament info | `python3 scripts/bambu.py ams` |
| Camera snapshot | `python3 scripts/bambu.py snapshot` |
| Send G-code | `python3 scripts/bambu.py gcode "G28"` |
| Notification | `python3 scripts/bambu.py notify --message "done"` |
| Generate 3D (prefer the meshy-3d-print skill) | `python3 scripts/generate.py text "desc" --wait --height 80` (`--raw` skips auto-enhancement; `--height` sets target mm, default auto 80mm) |
| Generate 3D (image) | `python3 scripts/generate.py image photo.jpg --wait --height 80` (auto: validate, bg-remove, prompt enhance; `--no-bg-remove` / `--raw` to skip) |
| Download model | `python3 scripts/generate.py download <task_id> --height 80` |
| Analyze model | `python3 scripts/analyze.py model.stl --height 80 --orient --repair --material PLA` (always exports `_scaled` file when `--height` is used) |
| Keep main only (remove fragments) | `python3 scripts/analyze.py model.stl --repair --keep-main` |
| Multi-color | `python3 scripts/colorize model.glb --height 80 --max_colors 8 -o out.obj` (tunable: `--min-pct`, `--no-merge`, `--island-size`, `--smooth`, `--bambu-map`) |
| Slice (optional CLI, time + grams) | `python3 scripts/slice.py model.stl --no-detect --printer A1 --orient --arrange --quality fine` |
| Slice (specific setup, optional) | `python3 scripts/slice.py model.stl --printer A1 --filament "Bambu PETG Basic"` |
| List slicer profiles | `python3 scripts/slice.py --list-profiles` |
| Preview (quick) | `python3 scripts/preview.py model.stl` (`--height 80` to verify dimensions) |
| Preview (HQ Blender) | `python3 scripts/preview.py model.stl --hq` |
| Search models | `python3 scripts/search.py "phone stand" --limit 5` |
| Monitor print | `python3 scripts/monitor.py --auto-pause` |
| Check deps | `python3 scripts/doctor.py` |
| Parametric box | `python3 scripts/parametric.py box 30 20 10 -o box.stl` |
| Parametric cylinder | `python3 scripts/parametric.py cylinder --radius 5 --height 20 -o cyl.stl` |
| Parametric bracket | `python3 scripts/parametric.py bracket --width 30 --height 40 --thickness 3 --hole-diameter 3.2 -o bracket.stl` |
| Parametric plate with holes | `python3 scripts/parametric.py plate-with-holes --width 60 --depth 40 --holes 4 --hole-diameter 3.2 --hole-spacing 25 -o plate.stl` |
| Parametric enclosure | `python3 scripts/parametric.py enclosure --width 60 --depth 40 --height 30 --wall 2 --lid -o case.stl` |
| Parametric CSG (complex) | `python3 scripts/parametric.py csg spec.json -o assembly.stl` |

All scripts support `--help`. `generate.py` auto-enhances prompts and limits size to printer build volume.

---

## Overall Flow

```
User Request
    │
    ▼
Information Collection
    │
    ▼
Decision 1: Model Source
    ├─ A: Internet Search (preferred default)
    ├─ B: AI Generate (single-color)
    ├─ C: AI Generate (multi-color)
    ├─ D: User-provided file
    ├─ E: Image to 3D
    └─ F: Parametric (functional parts — manifold3d)
    │
    ▼
Model Processing (analyze → repair → orient → [colorize])
    │
    ▼
Report Results to User
    │
    ▼
⛔ Open in Bambu Studio → User Inspects
    │
    ▼
User Confirms ("looks good" / "print it")
    │
    ▼
Decision 2: Print Method
    ├─ E: Auto Print (Developer Mode only, not recommended)
    └─ F: Manual Print (user handles in Bambu Studio)
    │
    ▼
Print Monitoring (both workflows, or on user request)
```

---

## Step 1: Information Collection

**Gate:** Before ANY search/generate/download, you MUST complete this step.

Collect before proceeding:

**Model requirements:**
- What to print (object description)
- Target dimensions — MUST ask before generating ("How big? e.g., 80mm tall")
- Style / appearance (optional)

**Print parameters:**
- Single-color or multi-color (AMS)
- Material (default: PLA)
- Quality: draft / standard / fine / extra (optional)
- Purpose: functional or decorative (optional, affects walls + infill)

**Model source — ask user:**
> "Do you want me to:
> 1. 🔎 Search online — existing models, usually higher quality
> 2. 🎨 AI generate — custom model from scratch
> 3. 🤷 Not sure — I'll search first, generate if nothing fits"

Default: search first. Common objects (phone stand, hook, vase) almost always exist online.

**Decision flow:** User says "search" / "generate" / "not sure" → If "not sure" → search first → if no good results → offer generate.

**Auto-routing (agent determines path based on description):**

| Signal in user's description | Route to | Examples |
|------------------------------|----------|----------|
| Specific dimensions / tolerances / fit | Parametric (Workflow F) | "M3 screw hole", "inner diameter 40mm", "press fit" |
| Standard interfaces / mounting | Parametric (Workflow F) | "USB-C cutout", "GoPro mount", "VESA mount" |
| Functional part keywords | Parametric (Workflow F) | "bracket", "hinge", "hook", "clip", "gear", "mount", "enclosure", "stand" |
| Characters / figurines / organic | AI Generate (Workflow B/C) | "pikachu", "dragon", "bust", "sculpture" |
| Decorative / artistic | AI Generate (Workflow B/C) | "vase", "lamp shade", "desk ornament" |
| Photo reference | Image-to-3D (Workflow E) | user sends image file or URL |

When the description clearly matches functional/precision signals, skip the source question and route directly to Workflow F. If ambiguous (e.g., "phone stand" — could be searched or parametric), default to search first.

---

## Step 2: Model Source (Decision Point 1)

**Gate:** Before this step, you MUST have asked user: "Search, generate, or not sure?" Default: search first.

### Workflow A — Internet Search (preferred)

1. `search.py "query" --limit 5` → MakerWorld, Printables, Thingiverse, Thangs
2. Present results with name, source, URL
3. User selects → download → validate format (STL/OBJ/3MF)
4. → Model Processing

If no good results → offer AI generate.

### Workflow B/C — AI Generate (single- or multi-color)

Use the **`meshy-3d-print`** skill (Meshy API v2, prices shown first, free printability check, repair, and a `.3mf` already split into filament colours by Meshy's Multi-Color Print). It hands back a `_ready.stl/.3mf` or a colour `.3mf`; continue here at Model Processing.

`generate.py` is kept for other providers (Tripo, Printpal, 3D AI Studio, Rodin) and as a plain Meshy fallback (v2, untextured, STL + 3MF): `generate.py text "prompt" --wait --height <mm>`. For a textured model from another provider, `python3 scripts/colorize model.glb --height <mm> --max_colors 8 --bambu-map` makes a vertex-colour OBJ + `_color_map.txt`; tuning flags and the report template are in `references/setup-and-troubleshooting.md`.

### Workflow D — User-Provided File

1. Validate format (STL/OBJ/3MF/GLB), convert if needed
2. → Model Processing

### Workflow E — Image to 3D

Photo(s) of an object → use **`meshy-3d-print`** (`meshy.py make --image photo.jpg --height-mm <mm>`; 2-4 photos of the same object work too). Ask for the size, not the colours: colours come from the photo.

### Workflow F — Parametric (functional parts)

**Trigger:** User requests a part with precise dimensions, standard interfaces (screw holes, mounts), or functional keywords (bracket, hinge, enclosure). See auto-routing table in Step 1.

**Checkpoint:** MUST have exact dimensions in mm. Do NOT accept vague sizes like "about 80mm" — ask for precise values.

1. Collect **exact dimensions** — width, height, depth, wall thickness, hole sizes, spacing
2. Identify standard interfaces: screw size (M3? M4?), mounting pattern, clearance vs press fit
3. Choose the right `parametric.py` command:
   - Simple shapes → `box`, `cylinder`, `sphere`, `extrude`
   - L-brackets → `bracket --width W --height H --thickness T --hole-diameter D`
   - Mounting plates → `plate-with-holes --width W --depth D --holes N --hole-diameter D --hole-spacing S`
   - Enclosures → `enclosure --width W --depth D --height H --wall T [--lid]`
   - Complex assemblies → write a JSON spec, use `csg spec.json`
4. `python3 scripts/parametric.py <command> [args] -o model.stl`
5. `preview.py model.stl --views turntable -o preview.gif` → **send GIF to chat**
6. Report dimensions, volume, triangle count (printed by parametric.py)
7. **WAIT for user approval** — user may request dimension adjustments
8. If adjustments needed → modify command/spec, regenerate, re-preview
9. When user approves → Model Processing

**Advantages over AI generation:**
- Exact dimensions (to 0.01mm precision)
- Guaranteed watertight mesh (no repair needed)
- Instant generation (no API call, no waiting)
- Free (no API credits consumed)
- Reproducible (same params = same output)

**Limitations:**
- Geometric shapes only — no organic/artistic forms
- Single-color output (STL) — no vertex colors or textures

**Reference:** See `references/manifold-examples.md` for tolerance tables, CSG JSON patterns, and design rules.

---

## Step 3: Model Processing

**Gate:** Before this step, you MUST have a model file (from search, generate, or user).

All models MUST go through this. No exceptions. **NEVER skip analyze or preview.**

**Analysis (11-point check):**
```
analyze.py model.stl --orient --repair --material PLA --purpose functional
```
Checks: dimensional tolerance, wall thickness, load direction, overhangs (>45°), print orientation, floating parts, layer height, infill rate, wall count, top layers, material compatibility. Also: watertight, manifold, build volume fit.

**Auto-repair:** Fix normals, fill holes, remove degenerate faces.

**Auto-orient:** Optimal stability, auto unit detection (meters→mm).

**Report to user (MANDATORY):**
- Printability score (X/10)
- Warnings and issues
- Repairs performed
- Recommended settings (layer height, infill, walls, temps, supports)

Example: "Score 8/10. Repaired 58K non-manifold edges. Walls: 1.5mm ✅ Overhangs: 3.2% ✅ Recommended: 0.20mm layers, 20% infill, PLA 210°C."

**Preview rendering (MANDATORY — NEVER skip):**
```
preview.py model.stl --views turntable -o model_preview.gif
```
- Single-color: renders STL/3MF with default blue material
- Multi-color: renders colorize'd OBJ with vertex colors
- **MUST send the preview image/GIF to the chat** — user cannot proceed without seeing it
- If turntable too slow, use `--views perspective` for a single image
- **Checkpoint:** Have you attached the preview to your message? If not, do it before opening BS

**Optional CLI Slice** (only if user explicitly requests):
```
slice.py model.stl --orient --arrange --quality standard
```
Auto-detects printer + nozzle. Quality: draft(0.24) / standard(0.20) / fine(0.12) / extra(0.08). Output: .3mf with G-code.

---

## Step 4: User Confirmation

⛔ **MANDATORY — NEVER SKIP**

**Gate:** Before this step, you MUST have: (1) sent preview to chat.

1. Open in Bambu Studio: `open -a "BambuStudio" model.3mf` (or .stl/.obj)
2. **Multi-color OBJ — special import procedure (BS import is unstable):**
   - Always open via **File → New Project → Import**, NOT "Import to current plate"
   - After import: check color count in right panel — if BS shows 1 color instead of N:
     1. Close BS completely, reopen, then import again
     2. Or drag-and-drop the OBJ file into an empty BS window
   - If BS still refuses to recognize vertex colors → flag as BS import compatibility issue; do NOT re-run colorize
3. Tell user to inspect and slice:
   > "I've opened the model in Bambu Studio. Please:
   > - Check: does it look correct? Missing or deformed parts?
   > - Check: floating/disconnected pieces?
   > - Check: correct size? (check dimensions in bottom bar)
   > - **For multi-color:** verify the right panel shows the correct number of colors
   > - **Slice** in Bambu Studio (Ctrl+R / Cmd+R) and review: estimated time, filament usage, supports.
   > Let me know when ready!"
4. WAIT for explicit confirmation.

⛔ NEVER auto-print. AI models frequently have errors analysis can't fully catch.

5. Ask print method:
   - Direct automatic printing → Workflow E (Developer Mode only, not recommended)
   - Manual in Bambu Studio → Workflow F

---

## Step 5: Print Execution (Decision Point 2)

### Workflow E — Auto Print (Developer Mode only, not recommended)
⚠️ Requires Developer Mode ON. Bambu Studio and Bambu Handy will disconnect.
1. `bambu.py print model.3mf --confirmed`
2. Confirm: "Print started!"
3. → Monitoring

### Workflow F — Manual Print
- Model already open in Bambu Studio
- User adjusts settings and prints manually from BS/Handy

**Print detection — two methods:**

1. **Active listen (after model handoff):** When agent opens a model in BS (Workflow B/C/D), immediately start a background MQTT listener (30 min window). If printer state changes to RUNNING → notify user and offer monitoring.
   - Implementation: background `exec` running paho-mqtt subscribe loop, poll every 30s for state change
   - Auto-stop after 30 min if no print detected
   - On detection: "🖨️ I see you started printing [filename]! Want me to monitor with live updates and snapshots?"

2. **Heartbeat fallback:** During regular heartbeats, check printer MQTT status. If RUNNING and not already monitoring → notify user.

- If user accepts → Start Monitoring (Step 6)

---

## Step 6: Print Monitoring

Trigger: Auto print (Workflow E), manual print (Workflow F), or user request. Requires LAN mode.

⚠️ Always ask: "Want me to monitor? Auto-pause on serious issues?"

**Monitoring method:** Direct MQTT subscription via paho-mqtt (NOT bambulabs_api — it has SSL issues).
Connect to `{printer_ip}:8883`, subscribe to `device/{serial}/report`, parse `print` messages.

**Camera snapshots are MANDATORY during monitoring:**
- Capture via RTSP: `bambu.py snapshot` (ffmpeg → rtsps://bblp:{code}@{ip}:322/streaming/live/1)
- Send snapshot with EVERY progress update to user
- Include snapshot in anomaly alerts

**Default monitoring schedule (milestone-based, ~5 messages per print):**
| Event | Trigger | Action |
|---|---|---|
| Print start | State → RUNNING | Notify + 📸 snapshot |
| 25% progress | mc_percent ≥ 25 | Status + 📸 snapshot |
| 50% progress | mc_percent ≥ 50 | Status + 📸 snapshot |
| 75% progress | mc_percent ≥ 75 | Status + 📸 snapshot |
| Print complete | State → FINISH/IDLE | Completion + 📸 final snapshot |
| Anomaly | Any time | Immediate alert + 📸 snapshot + auto-pause (if enabled) |

User can adjust frequency. Track reported milestones to avoid duplicates.

**Anomaly detection:**
| Anomaly | Severity | Action |
|---|---|---|
| Progress stall >10min | Warning | Alert user + snapshot |
| Temperature anomaly | Critical | Alert + snapshot + auto-pause |
| Print failure/error | Critical | Alert + snapshot + auto-pause |
| Unexpected pause | Warning | Alert user + snapshot |
| Bed detachment | Critical | Auto-pause + alert + snapshot |
| Spaghetti | Critical | Auto-pause + alert + snapshot |

**Status report format (send to user):**
```
🖨️ Print Update — {filename}
📊 Progress: {percent}% | Layer {current}/{total}
⏱️ Remaining: {time}
🔥 Nozzle: {temp}°C | 🛏️ Bed: {temp}°C
📸 [attached snapshot]
```

---

## First-Time Setup, dependencies, troubleshooting

Read `references/setup-and-troubleshooting.md` when `config.json` is missing (printer model, LAN or cloud, print mode, secrets), when a dependency is missing (`scripts/doctor.py` lists them), or when something fails (LAN connection, camera, multi-colour import). Keep `print_mode: "manual"` unless the user asks for auto-print and understands Developer Mode.

---

## Reference Documents

- `references/model-specs.md` — All 10 printer specifications
- `references/manifold-examples.md` — Parametric modeling API, tolerance tables, CSG patterns
- `references/bambu_filament_colors.json` — Bambu Lab 43-color palette (reference only, colorize v4 uses texture-native colors)
- `references/bambu-mqtt-protocol.md` — MQTT protocol
- `references/bambu-cloud-api.md` — Cloud API
- `references/3d-generation-apis.md` — Provider API endpoints
- `references/3d-prompt-guide.md` — Prompt engineering for 3D
- `references/setup-and-troubleshooting.md` — First-time setup, dependencies, colorize tuning, common issues, limits

## License

MIT · GitHub: https://github.com/heyixuan2/bambu-studio-ai
