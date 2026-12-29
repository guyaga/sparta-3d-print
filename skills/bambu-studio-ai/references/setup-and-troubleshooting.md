# Bambu Studio AI: setup, colorize and troubleshooting

## Colorize (other providers' textured GLB)

1. `python3 scripts/colorize model.glb --height <mm> --max_colors 8 --bambu-map` → vertex-color OBJ + _color_map.txt
2. `preview.py model.obj --views turntable --height <mm> -o preview.gif`
3. Send one report: preview + table (#, colour, hex, %, suggested Bambu filament, ΔE), "N colours, AMS compatible. Fewer colours / adjust / looks good?" and WAIT.

| Parameter | Default | Effect |
|-----------|---------|--------|
| `--max_colors N` | 8 | Maximum colors (hard limit ≤8 for AMS) |
| `--min-pct X` | 0.1 | Min family % threshold (0=keep all, 5=aggressive filter) |
| `--no-merge` | off | Disable family group exclusion (all 12 families independent) |
| `--island-size N` | 1000 | Remove isolated patches < N pixels (0=disabled) |
| `--smooth N` | 5 | Majority vote boundary passes (0=raw, higher=smoother) |
| `--bambu-map` | on | Output _color_map.txt with suggested Bambu filaments (CIELAB match) |

---

## First-Time Setup

Triggered when `config.json` doesn't exist. Conversational:

1. **Printer model** — A1 Mini, A1, P1S, P2S, X1C, X1E, H2C, H2S, H2D, X2D
2. **Connection** — LAN (recommended: IP + serial + access code) or Cloud (email + password, limited)
3. **Print mode** — MUST explain clearly to user:
   - **Option A: Recommended (safe)** — Agent generates model → opens in Bambu Studio → user slices, reviews, and prints manually. No special printer settings needed.
   - **Option B: Full auto-print** — Agent controls printer directly (start/stop/monitor via MQTT). Requires:
     - ⚠️ **Developer Mode ON** (printer touchscreen → Settings → LAN Only Mode → ON → Developer Mode → ON)
     - ⚠️ Bambu Studio and Bambu Handy will **completely disconnect** (no cloud, no remote monitoring)
     - ⚠️ Only LAN access (same network only)
     - Agent still ALWAYS shows preview before printing (never auto-prints without user confirmation)
   - Save choice as `print_mode: "manual"` or `print_mode: "auto"` in config.json
4. **3D generation** (optional) — Meshy, Tripo, Printpal, 3D AI Studio + API key
5. **Notifications** — macOS system notifications (automatic). Agent handles chat notifications via its own messaging tools.
6. **Save** — `config.json` + `.secrets.json` (chmod 600, git-ignored)
7. **Verify** (ask permission) — test connection, camera, AMS
8. **Summary**

---

## Environment & Dependencies

**Required:** `python3`, `pip3` (macOS recommended; core scripts work cross-platform)
```bash
pip3 install bambulabs-api bambu-lab-cloud-api requests trimesh numpy Pillow ddgs pygltflib cryptography paho-mqtt scipy
```
**Optional (macOS):** `ffmpeg` (camera), Bambu Studio (model preview + slicing), Blender 4.0+ (multi-color + HQ preview), Bambu Studio or OrcaSlicer (CLI slicing)

**Env vars** (override config.json): `BAMBU_MODE`, `BAMBU_MODEL`, `BAMBU_EMAIL`, `BAMBU_IP`, `BAMBU_SERIAL`, `BAMBU_3D_PROVIDER`

**Secrets** (`.secrets.json`, chmod 600): `password`, `access_code`, `3d_api_key`. All user-provided, never shipped.

---

## Common Agent Mistakes (self-check)

| Mistake | Correct behavior |
|---------|------------------|
| Skipping "search vs generate" question | MUST ask user first. Default: search. |
| Generating without dimensions | MUST ask "How big? e.g., 80mm tall" |
| Running generate.py then immediately opening BS | MUST run analyze.py and preview.py in between |
| Saying "I've prepared the model" without sending image | MUST attach preview GIF/image to the message |
| Opening Bambu Studio without user seeing preview | User must see preview in chat BEFORE you open BS |
| Proceeding to print without "looks good" | MUST wait for explicit user confirmation |
| Skipping analyze "because it's from search" | ALL models need analyze — search results can have issues too |
| Re-generating when model has 68 fragments | First check preview — AI meshes often report many "bodies" but look fine. Only use `--keep-main` if model is visually fragmented |

---

## Common Issues

| Problem | Fix |
|---|---|
| SSL handshake error (LAN) | Normal (self-signed certs). Handled automatically. |
| API method not found | `pip3 install --upgrade bambulabs-api` (v2.6.6+) |
| Can't connect (LAN) | LAN Mode ON + correct IP + same network |
| Cloud verification code | Wait for email, enter once. Token cached 90 days. |
| Camera timeout | Wake printer (tap screen), check IP. |
| AI model has holes/floating parts | Expected. Always run `analyze.py --repair`. |
| Tripo/ Meshy reports 68+ "bodies" | Usually harmless (non-manifold topology, not actual fragments). Check preview first — only use `--keep-main` if model is visually broken |
| BS imports multi-color OBJ as single color | Close BS → reopen → **File > New Project > Import OBJ** (not "Import to plate"). If still single-color after retry, this is a BS-side compatibility issue — do NOT re-run colorize |

---

## Known Limitations

| Feature | Status |
|---|---|
| Single-color pipeline | ✅ Stable |
| Multi-color (colorize) | ⚠️ Colorize pipeline stable; BS vertex-color OBJ import occasionally fails to detect colors — use File → New Project → Import, NOT "Import to plate" |
| CLI slicing | ✅ Bambu Studio CLI first (tested 2.0 on Windows, Dec 2026), OrcaSlicer as fallback. The original author saw a Bambu Studio CLI crash in v2.5.0; if that happens set ORCASLICER. |
| End-to-end auto-print | ✅ Works with Developer Mode ON (X.509 signed MQTT + FTP upload) |
| Parametric modeling | ✅ manifold3d — geometric/functional parts only, no organic forms. Single-color STL output. |

---



## Security and network notes (from the original skill metadata)

```yaml
security:
  no_credentials_shipped: true
  secrets_storage: ".secrets.json (chmod 600, git-ignored)"
  config_storage: "config.json (non-sensitive printer settings, git-ignored)"
  token_cache: ".token_cache.json (cloud auth token, 90d TTL, git-ignored). User can delete to force re-auth."
  verify_code_file: ".verify_code (one-time cloud login code, git-ignored)"
  files_gitignored: [".secrets.json", "config.json", ".token_cache.json", ".verify_code"]
  persistence: "Reads config.json at startup, .secrets.json on demand (lazy, not at import). Writes .token_cache.json, .verify_code locally. No remote data exfiltration."
  shipped_credentials: "NONE — no credentials, certificates, or keys are shipped or auto-downloaded."
  x509_setup: "User provides authentication certificate during setup if they enable Developer Mode auto-print. Stored locally in references/*.pem (git-ignored, key chmod 600). Not shipped, not downloaded by code."
  x509_scope: "Signs MQTT commands for LAN auto-print only. Requires user's own access code + same network."
  notifications: "Notifications use ONLY local macOS osascript (display notification) and a local JSONL log file. No external notification services (Discord/Telegram/Slack/etc.) are implemented in code — those are handled by the agent's own messaging tools if available. The skill itself makes NO outbound calls for notifications."
  network_access:
    - "Bambu Lab Cloud API (bambulab.com) — printer control, cloud mode only, requires user credentials"
    - "Bambu Lab MQTT (LAN, local network only) — printer control, local mode only"
    - "Meshy API (api.meshy.ai) — 3D generation, optional, requires user-provided API key"
    - "Tripo3D API (api.tripo3d.ai) — 3D generation, optional, requires user-provided API key"
    - "Hyper3D Rodin API (hyperhuman.deemos.com) — 3D generation, optional, requires user-provided API key"
    - "Printpal API — 3D generation, optional, requires user-provided API key"
    - "3D AI Studio API — 3D generation, optional, requires user-provided API key"
    - "DuckDuckGo (via ddgs library) — model search, no API key needed"
  consent: "All network calls, file writes, printer operations, and monitoring require explicit user consent. No credentials are auto-fetched or auto-stored without user confirmation."
```
