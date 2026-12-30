# Sparta 3D Print

**Sparta by Guyaga · [guyaga.club](https://guyaga.club)**

Three Claude Code skills, one install. Say what you want to print, and Claude brings back a file that is ready for the slicer:

- **A photo, 2-4 photos, or a sentence** → a 3D model made with Meshy → a free printability check → an STL/3MF in one colour, or a 3MF already split into filament colours.
- **A logo, a flat drawing or a name** → a multi-colour keychain, tag or magnet → a 3MF with every colour on its own AMS slot.
- **Any model** → printability analysis, CLI slicing for time and grams, and (optional) sending to a Bambu Lab printer.

```
photo / sentence ─► meshy-3d-print ─► check (free) ─► [repair] ─► one colour or multi-colour 3MF ─┐
logo / name      ─► logo-to-keychain ─────────────────────────────► multi-colour 3MF ──────────────┼─► Bambu Studio
any STL/3MF      ─► bambu-studio-ai (analyze, slice, send) ─────────────────────────────────────────┘
```

## At a glance

- **What it makes:** files ready for the slicer: a 3D model from a photo or a sentence (STL/3MF, one colour or split into filament colours), a multi-colour keychain or tag from a logo or name, and a print-time and grams report for any model.
- **Good for:** a figurine or product model from one to four photos; a branded keychain or name tag; checking whether an STL is printable and how long it takes; sending a print to a Bambu Lab printer.
- **Models and tools:** Meshy 7.5 through Meshy API v2 (with its free printability check, repair and Multi-Color Print) for `meshy-3d-print`; Python and Blender 4.2+ (optional, for `brandmark` keychains) for `logo-to-keychain`; Bambu Studio CLI (OrcaSlicer as the fallback) for `bambu-studio-ai`. Optional: a Bambu Lab printer on your network.
- **What you need:** Python 3.10+ (`python -m pip install -r requirements.txt`), Bambu Studio (free). For models from photos or text: a Meshy Pro plan or above, signed in with the Meshy CLI, `npm install -g meshy-cli@1` then `meshy auth login`, or a `MESHY_API_KEY` as the fallback. Keychains, analysis and slicing run with no key.
- **Cost:** keychains, analysis and slicing are free. Meshy models are paid in Meshy credits from your plan: 20 credits for a one-colour print, 40 for a colour print, 5 for a draft. Shown before anything is paid.
- **Time:** a keychain builds in about 1-2 minutes; a Meshy model takes a few minutes (estimate).
- **Works with:** nano-banano-pro or gpt2-image (a picture to turn into a model), brand-kit (logos for keychains).
- **Install:** Members: copy the install prompt from the skill's page at guyaga.club. Or by hand: `git clone https://github.com/guyaga/sparta-3d-print`, then copy each folder under `skills/` into `~/.claude/skills/`

## What you need

| | Needed for | Cost |
|---|---|---|
| **Meshy account, Pro plan or above** | making models from photos or text (`meshy-3d-print`) | Pro plan from meshy.ai/pricing; a print model is 20 credits, a colour print 40 (table below) |
| **Meshy CLI** (recommended) or a `MESHY_API_KEY` | signing in to Meshy | free |
| **Python 3.10+** | all three skills | free |
| **Blender 4.2+** | keychains in `brandmark` mode (the best one) | free, blender.org |
| **Bambu Studio** | opening and slicing the files | free, bambulab.com |
| Bambu Lab printer IP, serial and access code | only to send prints over your network | - |

No Meshy plan? Keychains, analysis and slicing still work. On Meshy's Free plan you can connect Meshy's own MCP server instead (`claude mcp add --transport http meshy https://mcp.meshy.ai/mcp`).

## Install: paste this into Claude Code

```text
Install the Sparta 3D Print skill pack for me (three Claude Code skills: meshy-3d-print, logo-to-keychain, bambu-studio-ai). Clone https://github.com/guyaga/sparta-3d-print into a fresh temporary folder (on Windows use $env:TEMP and quote every path, since paths may contain spaces), then copy each folder under skills/ into my Claude skills folder (~/.claude/skills, on Windows %USERPROFILE%\.claude\skills); if a skill with the same name is already there, first rename the old one to <name>.bak-<today's date>, then copy back from the .bak folder any config.json, .secrets.json or .env it had (never print their contents). Install the Python packages with `python -m pip install -r requirements.txt` from the clone (on Mac/Linux `python3`), and on Windows run every script as `python -X utf8 ...` (never with -I). Meshy makes the models and needs a Meshy Pro plan or above: if `meshy --version` fails and the MESHY_API_KEY environment variable is not set, offer to install the official Meshy CLI with `npm install -g meshy-cli@1` and then run `meshy auth login`, which prints a link and a code for me to approve in my browser (keep it running until it finishes); if I prefer an API key instead, tell me to create one at meshy.ai/developers/keys and set it myself with [Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY","User") on Windows or an export line in ~/.zshrc on Mac, then restart the terminal. Never ask me to paste a key into the chat and never print one. Then run the free setup check `python -X utf8 ~/.claude/skills/meshy-3d-print/scripts/meshy.py setup` and show me its result as a short table (ready or not, and the one next step for anything missing). Finish with two checks that cost nothing: `python -X utf8 ~/.claude/skills/meshy-3d-print/scripts/meshy.py make --prompt "a small owl figurine on a round base" --name owl --height-mm 70 --dry-run` and `python -X utf8 ~/.claude/skills/bambu-studio-ai/scripts/doctor.py`. Make no paid calls, send nothing to a printer, and delete the temporary clone when done.
```

(The same text is in [`INSTALL_PROMPT.txt`](INSTALL_PROMPT.txt).)

## First requests to try

- "Turn this photo into a 3D print, 80 mm tall, one colour. Show me the price first." (attach a photo)
- "Make a small owl figurine to print in 4 colours."
- "Make a keychain from this logo, 45 mm, round." (attach a PNG)
- "Make a name keychain that says MAYA, die-cut."
- "Is this STL printable? Does it need supports? How long will it take on an A1?"

## Prices (Meshy credits, December 2026)

Claude quotes the total before it spends anything, and every paid step has a `--dry-run`.

| Job | Credits |
|---|---|
| Print in one colour (model + free check) | 20, or 31 with a repair |
| Print in colour (model + texture + colour split) | 40, or 51 with a repair |
| Cheap draft to judge the shape | 5 |
| Cut a big model into parts | 10 |
| Relief plaque from a photo | 20 |
| Keychains, analysis, slicing | free (local) |

## Signing in to Meshy

1. **Meshy CLI (recommended):** `npm install -g meshy-cli@1`, then `meshy auth login` (browser). The skill sends its requests through the CLI.
2. **API key (fallback):** create one at meshy.ai/developers/keys and keep it in the `MESHY_API_KEY` environment variable (or a `.env` file in the skill folder). Windows: `[Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY","User")`, then restart the terminal. Mac/Linux: `export MESHY_API_KEY=...` in `~/.zshrc`.

`python -X utf8 ~/.claude/skills/meshy-3d-print/scripts/meshy.py setup` shows what is installed and connected, and what to do next. It costs nothing.

## The three skills

| Skill | What it does |
|---|---|
| **`meshy-3d-print`** | Meshy API v2: text, one photo or 2-4 photos → model (Meshy 7.5) → free print check → repair → `_ready.stl/.3mf` scaled to mm, or a colour `.3mf` from Meshy's Multi-Color Print. Also split into plate-sized parts and relief plaques. |
| **`logo-to-keychain`** | Flat logo, drawing or text → watertight STL + Bambu `.3mf` with each colour on an AMS slot. Styles `tag`, `circle`, `squircle`, `diecut` and more. Local, no keys. |
| **`bambu-studio-ai`** | Printability analysis (supports, walls, watertight, fit), repair, orient, scale, CLI slicing with Bambu Studio or OrcaSlicer, AMS colour mapping, sending to the printer and monitoring. Third-party skill, see credits. |

## Windows notes

Tested on Windows 11 in PowerShell and Git Bash. Run scripts as `python -X utf8 scripts\<name>.py` and quote paths with spaces. Mac/Linux: `python3`. Don't run bambu-studio-ai scripts with `python -I`: they import `common.py` from their own folder. Opening Bambu Studio automatically is smoothest on a Mac; on Windows Claude opens the `.3mf` with `Start-Process`.

## Safety

Printers are hot, moving machines. Keep `print_mode: manual` in the bambu-studio-ai config until you trust a workflow. The skills never start a print without your explicit go.

## What changed (December 2026)

- **meshy-3d-print** moved to Meshy API v2 (v1 stops on 15 March 2027): Meshy 7.5 for prints, 2-4 photo input, a free printability check after every model, repair, multi-colour split, plate split, relief. Signs in with the Meshy CLI or an API key. Prices are shown first, and old commands (`image`, `text`, `status`, `download`) still work.
- **bambu-studio-ai**: its Meshy generator moved to API v2; CLI slicing now uses Bambu Studio's own command line (OrcaSlicer as fallback) and reports print time and grams.
- **logo-to-keychain**: examples replaced, docs cleaned up.

## Credits

- **`bambu-studio-ai`** by **Yixuan He** ([github.com/heyixuan2/bambu-studio-ai](https://github.com/heyixuan2/bambu-studio-ai)), MIT licence, see `skills/bambu-studio-ai/LICENSE`. Packaged here with fixes.
- **`logo-to-keychain`** and **`meshy-3d-print`** by Guy Aga ([guyaga.club](https://guyaga.club)).
- Bambu Lab, Bambu Studio and AMS are trademarks of Bambu Lab. Meshy is a trademark of its owner. This is an unofficial community toolkit, not affiliated with or endorsed by either.

---

Made by Guy Aga for **Sparta by Guyaga**, the Hebrew-first AI club at https://guyaga.club. Members get the step-by-step video for this skill, the courses, hourly AI news and the community.
