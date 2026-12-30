---
name: meshy-3d-print
description: Make a 3D-printable model with Meshy AI from a text description, one photo, or two to four photos of the same object, then check that it prints, repair it, and hand over an STL or 3MF for Bambu Studio, in one colour or split into filament colours. Also cuts a big model into parts that fit the plate and turns a photo into a bas-relief plaque. Shows the price in credits before anything is spent. Use when the user wants to 3D print a figurine, toy, character, animal, prop or statue, wants an image or photos turned into a 3D model, STL, GLB or 3MF, wants a multi-colour print, or wants a relief plaque from a photo. For a flat logo, name tag or keychain use logo-to-keychain; to slice or send to a Bambu printer continue with bambu-studio-ai.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
argument-hint: "[image path or description]"
---

# Meshy models for 3D printing

Everything goes through `scripts/meshy.py` (Meshy API v2, standard library only). Run it from any folder:

```bash
python -X utf8 ~/.claude/skills/meshy-3d-print/scripts/meshy.py <command> ...
```

(On Mac/Linux use `python3`. Below, `meshy.py` means that full command.) Files land in `./3d-assets/`. Checked against Meshy's v2 docs on 29 December 2026 (`https://docs.meshy.ai/api/v2/llms-full.txt`).

## Prices first (credits, Meshy API, Dec 2026)

Always tell the user the total before the first paid call, and run the step with `--dry-run` first when unsure: it prints the request and the credits and sends nothing.

| Job | Steps | Credits |
|---|---|---|
| **Print in one colour** | make (20) + check (free) | **20**, or 31 with a repair |
| **Print in colour** | make (20) + check + retexture (10) + color (10) | **40**, or 51 with a repair |
| Cheap draft to judge the shape | `make --model meshy-6-lite` | 5 |
| Finer surface for large prints | add `--detail 2k` | +5 |
| Cut into parts that fit the plate | split | 10 |
| Relief plaque from a photo | relief | 20 |
| Another file format | convert | 1 |

A credit is roughly 2 US cents on the Pro plan. `meshy.py balance` shows what is left. The Meshy API (and the CLI's paid steps) need a Pro plan or above.

## Sign-in: CLI first, API key as the fallback

`meshy.py setup` checks everything (free) and prints the next step. It uses, in this order:

1. **`MESHY_API_KEY`** from the environment or from this skill's `.env` (`MESHY_API_KEY=msy_...`). Never ask the user to paste a key into the chat, never print it.
2. **The official Meshy CLI**, signed in through the browser. The script then sends every request through `meshy api`:
   ```bash
   npm install -g meshy-cli@1
   meshy auth login        # prints a link and a code; the user approves in the browser
   ```

On the **Free plan**, or without a shell, point the user to Meshy's MCP server instead: `claude mcp add --transport http meshy https://mcp.meshy.ai/mcp` (free plan downloads only Meshy 6 Lite models).

## The flow: picture → model → check → print file → slicer

1. **Picture first.** Use the user's photo, or make one with an image skill (`nano-banano-pro`, `gpt2-image`): one object, whole, 3/4 view, plain light background, soft light, no text. Thin parts (antennas, straps, fingers) break in print, so draw them thick. Show the picture before spending credits. No picture at all: a text prompt works too (up to 800 characters, one object on a simple base, chunky shapes).
2. **Agree on size, colours and price.** Ask how tall the print is and whether it prints in one colour or several. Quote the total from the table.
3. **Make the mesh** (no colour yet: a repair removes textures, so colour comes last):
   ```bash
   meshy.py make --image ref.png --name dragon --height-mm 80
   meshy.py make --image front.png --image back.png --name dragon --height-mm 80   # 2-4 photos, front first
   meshy.py make --prompt "a chunky owl figurine on a round base" --name owl --height-mm 70
   ```
   One command: creates the model, downloads GLB/STL/3MF and the thumbnail, runs the **free print check** at that height, and writes a cleaned `<name>_ready.stl` + `<name>_ready.3mf` scaled to millimetres (local, free). Look at the thumbnail next to the picture. Wrong shape? Fix the picture, not the model.
4. **If the check says ERROR**, repair (10 + 1 credits). It prints the exact command:
   `meshy.py repair --task ID --name dragon --height-mm 80`. Use the `-repaired` files and the repaired task ID from then on.
5. **One colour:** hand over `<name>_ready.3mf`. **Colour:**
   ```bash
   meshy.py retexture --task ID --prompt "red dragon, gold belly"     # or --image ref.png (10)
   meshy.py color --task NEW_ID --max-colors 4                        # .3mf with the colours split (10)
   ```
   `--max-colors` = filaments loaded in the AMS. `color` refuses a model with no colours and says what to do.
6. **Slicer.** Open the `.3mf` in Bambu Studio, or slice and check time and grams with `bambu-studio-ai` (`scripts/slice.py`). Never start a print without the user's go.

**Too big for the plate:** `meshy.py split --task ID --plate --connectors` (add `--mode by_parts --prompt "head, body, base"` to name the parts).
**A photo as a plaque:** `meshy.py relief --image photo.png --size-mm 100` (add `--variant high` for deeper carving).
**Any STL/GLB from elsewhere** (free, no key): `python -X utf8 scripts/cleanup.py model.glb --height 70` keeps the main body, fills holes, scales to mm, flattens the base. Exit code 2 means it is still not watertight: say so, don't call it print-ready.

## Models (ai_model)

| Use | `--model` |
|---|---|
| Prints (default, Meshy's own recommendation: forms small parts better) | `meshy-7.5` (= `latest`) |
| The previous print model, if 7.5 gives odd small parts | `meshy-7.1` |
| Cheap drafts | `meshy-6-lite` |
| Light mesh for a game or website, not for printing | `meshy-smart-topology-latest --polycount 15000 --texture meshy-n1` |

Colour prints use texture `meshy-7` (it separates colours well for Multi-Color Print). Several photos take `meshy-7.5`, `meshy-7.1` or `meshy-6-lite`; the script stops before sending anything else. `meshy-6` retires on 28 January 2027: don't use it.

## Rules

- A create costs credits every time. If a run is interrupted, use `meshy.py get --task ID --name NAME` (free), never `make` again. A 429 "busy" means nothing was charged; the script waits and resends by itself.
- `4k` detail is not offered: Meshy says it fails print checks more often and is too large for slicers.
- One retry after a bad result, then show the user and ask. Meshy-side failures (`timeout`, `service_unavailable`, `server_error`) are worth one retry; `invalid_input` means fix the input.
- Meshy is for organic shapes: figures, animals, food, props. For flat logos, tags and exact mechanical parts use `logo-to-keychain` or CAD.
- Meshy's download links expire after 3 days, so keep the files.
- Old commands from the first pack version still work: `meshy.py image PATH`, `text "PROMPT"`, `status ID`, `download ID`.
- API v1 and the Text to 3D `mode: preview/refine` stop on 15 March 2027. This script only uses `/openapi/v2/` routes.

## Errors

| HTTP | Meaning | What to do |
|---|---|---|
| 400 | bad request | image PNG/JPG/WebP, prompt up to 800 characters; read the `[param]` in the message |
| 401 | key or sign-in refused | `meshy.py setup` |
| 402 | no credits, or Free plan | top up, or use the MCP server route |
| 429 | busy | the script waits by itself |

Part of Sparta by Guyaga (https://guyaga.club). If you copy or adapt this skill, keep this credit.
