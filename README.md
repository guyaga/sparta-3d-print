<div dir="rtl">

# Sparta 3D Print · קיר כלים להדפסת תלת-ממד

**Sparta by Guyaga · [guyaga.club](https://guyaga.club)**

שלושה סקילים ל-Claude Code, התקנה אחת. אומרים לקלוד מה רוצים להדפיס, והוא מביא קובץ שמוכן למדפסת.

## מה יש בפנים

| כלי | מה הוא עושה | מה הוא צריך |
|---|---|---|
| **logo-to-keychain** | לוגו או ציור שטוח הופך למחזיק מפתחות צבעוני. יוצא STL אטום וקובץ 3MF שבו כל צבע כבר משויך לגליל ב-AMS. | Blender 4.2 ומעלה (בשביל מצב brandmark). בלי מפתחות. |
| **meshy-3d-print** | משפט או תמונה הופכים למודל תלת-ממד ב-Meshy, ואז ניקוי אוטומטי: נשאר רק הגוף הראשי, חורים נסגרים, בסיס שטוח, גובה במילימטרים (ברירת מחדל 70). | `MESHY_API_KEY`. כל ריצה אמיתית עולה קרדיטים, אז תמיד מתחילים ב-`--dry-run`. |
| **bambu-studio-ai** | בדיקת הדפסה (תמיכות, קירות, אטימות, האם נכנס למדפסת), צביעה ל-AMS, תצוגה מקדימה, שליחה למדפסת ומעקב. | בשביל שליחה ברשת המקומית: IP, מספר סידורי וקוד גישה של המדפסת. |

הם עובדים יחד:

</div>

```
"תעשה לי מחזיק מפתחות מהלוגו הזה"   ->  logo-to-keychain  ->  bambu-studio-ai  ->  מדפסת
"תדפיס לי ינשוף קטן"                 ->  meshy-3d-print    ->  bambu-studio-ai  ->  מדפסת
```

<div dir="rtl">

## התקנה: פרומפט אחד

מדביקים את זה ב-Claude Code, והוא כבר עושה את השאר: מוריד, מתקין, בודק אילו מפתחות חסרים ומריץ בדיקה שלא עולה כסף.

</div>

```text
Install the Sparta 3D Print skill pack for me (three Claude Code skills: logo-to-keychain, meshy-3d-print, bambu-studio-ai). Clone https://github.com/guyaga/sparta-3d-print into a fresh temporary folder (on Windows use $env:TEMP and quote every path, since paths may contain spaces), then copy each folder under skills/ into my Claude skills folder (~/.claude/skills, on Windows %USERPROFILE%\.claude\skills); if a skill with the same name is already there, first rename the old one to <name>.bak-<today's date>, and never overwrite or copy any config.json, .secrets.json or output folder. Install the Python dependencies with `python -m pip install -r requirements.txt` from the clone, and on Windows run every script as `python -X utf8 ...` (never with -I). Then check, without ever printing a key or code value, only whether it is set: the MESHY_API_KEY environment variable (needed by meshy-3d-print), GEMINI_API_KEY (optional, only for generating a reference picture first), whether Blender 4.2+ can be found (BLENDER env var or a standard install; needed by logo-to-keychain's brandmark mode), whether Bambu Studio is installed, and whether ~/.claude/skills/bambu-studio-ai/config.json exists with my printer model, IP and serial plus an access code in .secrets.json (needed only to send prints over LAN). Report a short table with the three tools, ready or not, and the exact one-line fix for anything missing (for a missing Meshy key on Windows: [Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY_HERE","User") and restart the terminal). Finish with a check that costs nothing: run `python -X utf8 ~/.claude/skills/meshy-3d-print/scripts/meshy.py text "a small owl figurine on a round base" --dry-run` and `python -X utf8 ~/.claude/skills/bambu-studio-ai/scripts/doctor.py`, show me the results, make no paid API calls, and delete the temporary clone when done.
```

<div dir="rtl">

(אותו טקסט נמצא גם בקובץ `INSTALL_PROMPT.txt`.)

## מפתחות

- **`MESHY_API_KEY`**: לוקחים ב-meshy.ai, ושומרים כמשתנה סביבה. לא מדביקים בצ'אט ולא בתוך קבצים. ב-Windows, ב-PowerShell, פעם אחת:

</div>

```powershell
[Environment]::SetEnvironmentVariable("MESHY_API_KEY", "msy_YOUR_KEY_HERE", "User")
```

<div dir="rtl">

  ואז סוגרים ופותחים מחדש את הטרמינל ואת Claude Code.
- **`GEMINI_API_KEY`**: לא חובה. רק אם רוצים שקלוד ייצר קודם תמונת רפרנס עם סקיל תמונות. אף אחד משלושת הכלים לא קורא אותו.
- **מדפסת Bambu ברשת המקומית**: IP, מספר סידורי וקוד גישה (מהמסך של המדפסת). נכנסים ל-`config.json` ול-`.secrets.json` בתיקיית הסקיל. שני הקבצים לא עולים לגיט.

## Windows קודם

הכל נבדק על Windows 11, ב-PowerShell וב-Git Bash. מריצים סקריפטים כך: `python -X utf8 scripts\name.py`, ושמים מרכאות סביב נתיבים עם רווחים. ב-Mac וב-Linux זה `python3`. דבר אחד צריך להגיד ביושר: השליטה במדפסת ב-bambu-studio-ai עובדת הכי חלק על Mac. ב-Windows הבדיקה, התיקון, הצביעה והשליחה ברשת עובדים, אבל את Bambu Studio פותחים לבד.

</div>

---

# Sparta 3D Print · a tool wall for 3D printing

**Sparta by Guyaga · [guyaga.club](https://guyaga.club)**

Three Claude Code skills, one install prompt. Say what you want to print; get a file that is ready for the printer.

## The three tools

| Tool | What it does | What it needs |
|---|---|---|
| **`logo-to-keychain`** | Flat logo or drawing → watertight STL + multi-colour Bambu 3MF with every colour pre-assigned to an AMS slot. Styles `tag`, `circle`, `squircle`, `diecut`; flags `--colors`, `--plate-color`, `--relief`, `--width`, `--margin`. | Blender 4.2+ for `brandmark` mode. No keys. |
| **`meshy-3d-print`** | A sentence or an image → Meshy 3D model → **automatically cleaned**: largest piece only, holes filled, watertight, flat base, metres→mm, scaled to `--height` (70 mm default). Outputs `<name>_ready.stl` + `<name>_ready.3mf`. `cleanup.py` also works alone on any STL/GLB. | `MESHY_API_KEY`. Real runs cost credits; `--dry-run` shows the request and the credit estimate first. |
| **`bambu-studio-ai`** | Printability analysis (supports, walls, watertight, build-volume fit), repair/orient/scale, AMS colorize, previews, send to the printer, monitor. Third-party skill, see credits. | For LAN printing: printer IP, serial and access code. |

## Install

Paste the prompt above (also in [`INSTALL_PROMPT.txt`](INSTALL_PROMPT.txt)) into Claude Code. It clones the repo to a temp folder, copies `skills/*` into `~/.claude/skills/`, runs `pip install -r requirements.txt`, checks which keys / Blender / Bambu Studio you have, reports which tools are ready, and ends with a dry run that costs nothing.

Manual install, Windows PowerShell:

```powershell
git clone https://github.com/guyaga/sparta-3d-print "$env:TEMP\sparta-3d-print"
Copy-Item -Recurse "$env:TEMP\sparta-3d-print\skills\*" "$env:USERPROFILE\.claude\skills\"
python -m pip install -r "$env:TEMP\sparta-3d-print\requirements.txt"
```

Mac / Linux:

```bash
git clone https://github.com/guyaga/sparta-3d-print /tmp/sparta-3d-print
cp -r /tmp/sparta-3d-print/skills/* ~/.claude/skills/
python3 -m pip install -r /tmp/sparta-3d-print/requirements.txt
```

## Keys

- **`MESHY_API_KEY`** (meshy-3d-print): environment variable only, never pasted into a file or the chat. Windows: `[Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY_HERE","User")`, then restart the terminal. Mac/Linux: `export MESHY_API_KEY=...` in `~/.zshrc`.
- **`GEMINI_API_KEY`** (optional): only if you want Claude to make a reference picture first with an image skill. None of the three tools reads it.
- **Bambu printer, LAN mode** (bambu-studio-ai): IP, serial and access code in `skills/bambu-studio-ai/config.json` and `.secrets.json` (copy from `config/*.example.json`; enable Developer / LAN mode on the printer). Both files are git-ignored.

## Windows first

Tested on Windows 11 in PowerShell and Git Bash. Run scripts as `python -X utf8 scripts\<name>.py` and quote paths with spaces. Mac/Linux: `python3`. Don't run bambu-studio-ai scripts with `python -I`: they import `common.py` from their own folder. Honest note: bambu-studio-ai's printer control is most polished on macOS (it opens Bambu Studio with `open -a` and notifies via `osascript`). On Windows, analysis, repair, colorize and LAN send work; open the exported `.3mf` in Bambu Studio yourself.

## What changed vs. the originals

- **meshy-3d-print**: was a page of curl snippets. Now `scripts/meshy.py` (image / text / status / download, polling, `--dry-run` with credit estimate, key from env only) and `scripts/cleanup.py` (automatic print prep).
- **logo-to-keychain**: Blender `brandmark` engine, Blender found in standard places or via `BLENDER`, `--colors N` auto-detects N colours.
- **bambu-studio-ai**: overhang check no longer counts the bed-contact face, so flat-bottomed models stop being flagged "supports needed" (regression test added); UTF-8 console output and Blender discovery on Windows; implicit-TLS FTP upload fix.

## Safety

Printers are hot, moving machines. Keep `print_mode: manual` in the bambu config until you trust a workflow, and don't leave a print running on a bed you haven't checked.

## Credits

- **`bambu-studio-ai`** by **Yixuan He** ([github.com/heyixuan2/bambu-studio-ai](https://github.com/heyixuan2/bambu-studio-ai)), MIT licence, see `skills/bambu-studio-ai/LICENSE`. Packaged here with the fixes listed above.
- **`logo-to-keychain`**, **`meshy-3d-print`** by [Guy Aga](https://guyaga.club).
- Bambu Lab, Bambu Studio and AMS are trademarks of Bambu Lab. Meshy is a trademark of its owner. This is an unofficial community toolkit, not affiliated with or endorsed by either.

Made for **Sparta by Guyaga · [guyaga.club](https://guyaga.club)**.
