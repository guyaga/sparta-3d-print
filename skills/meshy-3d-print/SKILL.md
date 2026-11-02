---
name: meshy-3d-print
description: Turn a sentence or a photo/drawing into a 3D-printable model with the Meshy AI API, then automatically clean it (largest piece only, holes filled, watertight, flat base, scaled to mm, on the bed) and export a print-ready STL + 3MF. Use when the user wants to 3D print a figurine, character, toy, statue or any organic/sculptural object from a description or an image, or wants to clean up / fix a raw AI mesh (GLB/STL) for printing. Not for flat logos or keychains (use logo-to-keychain).
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
argument-hint: [image-path-or-description]
---

# Meshy → print-ready model

A sentence or an image goes in; a cleaned, watertight `<name>_ready.stl` and `<name>_ready.3mf` come out, sized in millimetres and standing on the bed.

```
text or image ──► Meshy API ──► download glb/stl/3mf ──► cleanup.py ──► <name>_ready.stl + .3mf
```

Two scripts in `scripts/` (run from this skill folder, PowerShell or Git Bash; on Mac/Linux use `python3`):

| Script | What it does | Needs |
|---|---|---|
| `meshy.py` | Sends the job, polls until `SUCCEEDED`, downloads, then runs cleanup | `MESHY_API_KEY` env var, stdlib only |
| `cleanup.py` | Makes any STL/GLB/OBJ print-ready. Works on its own, no key, no cost | trimesh, numpy, scipy, networkx, lxml |

## The API key

Read **only** from the environment variable `MESHY_API_KEY`. Never ask the user to paste the key into chat, never write it into a file, never echo it. If it is missing, `meshy.py` prints how to set it (Hebrew + English) and exits with code 3. Windows, once, in PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("MESHY_API_KEY", "msy_YOUR_KEY_HERE", "User")
# then restart the terminal and Claude Code
```

## Always dry-run first

Every real call costs Meshy credits. Before the first real run in a session, show the user the dry run and get a yes:

```bash
python -X utf8 scripts/meshy.py image "C:\path with spaces\owl.png" --name owl --dry-run
python -X utf8 scripts/meshy.py text "a small owl figurine, standing on a round base" --name owl --dry-run
```

The dry run prints the exact request and the estimated credits, sends nothing.

Credit guide (docs.meshy.ai/en/api/pricing, Nov 2026, may change):

| Job | `latest` / `meshy-6` | `meshy-6-lite` |
|---|---|---|
| image → 3D, mesh only (`--no-texture`) | 20 | 5 |
| image → 3D, textured (default) | 30 | 15 |
| text → 3D preview (mesh) | 20 | 5 |
| text refine (texture, `--refine`) | +10 | +10 |

For a single-colour print the texture is not used, so `--no-texture` (image) or no `--refine` (text) saves credits.

## Real runs

```bash
# image -> 3D -> cleaned, 70 mm tall (default)
python -X utf8 scripts/meshy.py image owl.png --name owl --out ./3d-assets

# text -> 3D, 120 mm tall, cheapest model
python -X utf8 scripts/meshy.py text "a chunky spartan helmet on a plinth" --name helmet --height 120 --model meshy-6-lite

# resume / re-download a task (e.g. after closing the terminal)
python -X utf8 scripts/meshy.py status <task_id>
python -X utf8 scripts/meshy.py download <task_id> --name owl
```

Options: `--height` mm (default 70), `--orient upright|auto|none`, `--formats glb,stl,3mf`, `--polycount 30000`, `--no-cleanup`, `--out`.

## Cleanup on its own (free, no key)

```bash
python -X utf8 scripts/cleanup.py "D:\models\spartan.glb" --height 70
python -X utf8 scripts/cleanup.py model.stl --orient auto --json
```

What it does, in order:
1. Loads the mesh and drops texture seams (they split one surface into hundreds of "pieces").
2. **GLB/glTF is metres and Y-up** → converts to mm and Z-up. Other formats: guessed (`--unit` to force).
3. Keeps the **largest connected piece** and reports how many fragments it removed (raw Meshy output: 26 fragments).
4. Repairs: normals, hole filling. If that still is not watertight, falls back to a voxel remesh (always watertight, slightly softer detail) and says so.
5. Orients (upright as modelled by default), scales to `--height`, slices `--base-cut` 0.4 mm off the bottom for a flat footprint, centres it on z=0.
6. Writes `<name>_ready.stl` and `<name>_ready.3mf` and prints: watertight yes/no, fragments removed, size in mm, volume, rough PLA grams.

Exit code 2 means the result is still not watertight. Tell the user, do not hand it over as print-ready.

## Workflow when asked "make me a 3D print of X"

1. Get a reference: the user's image, or a sentence. For text-to-3D, describe one object on a simple base, chunky shapes, no thin loose parts.
2. Dry run, show the cost, wait for a yes.
3. Run. When it finishes, read the cleanup report back in plain words.
4. Hand over `<name>_ready.3mf`. If the `bambu-studio-ai` skill is installed, offer `analyze.py` on the `_ready.stl` for a supports/walls check, then open it in Bambu Studio.

## Errors

| HTTP | Meaning | What to do |
|---|---|---|
| 400 | bad request | check the image (PNG/JPG/WebP, ≤ 20 MB) or prompt (≤ 800 chars) |
| 401 | bad key | the env var is wrong or revoked |
| 402 | no credits | top up at meshy.ai |
| 404 | task not found | wrong id, or pass `--kind image` / `--kind text` |
| 429 | rate limited | the script waits 30 s and retries |

## API reference (what meshy.py calls)

| Action | Method | Endpoint |
|---|---|---|
| Image → 3D | POST | `https://api.meshy.ai/openapi/v1/image-to-3d` (`image_url` = base64 data URI) |
| Text → 3D preview / refine | POST | `https://api.meshy.ai/openapi/v2/text-to-3d` (`mode: preview` then `mode: refine` + `preview_task_id`) |
| Task status | GET | same path + `/{task_id}` → `status`, `progress`, `model_urls` |

Statuses: `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `CANCELED`. `model_urls` keys: `glb`, `stl`, `obj`, `fbx`, `usdz`, `3mf` (only when requested). Remesh (`/v1/remesh`, 5 credits) and retexture (`/v1/retexture`, 10 credits) exist too but are not needed for printing: cleanup.py does the print prep locally for free.
