#!/usr/bin/env python3
"""Meshy API v2 runner for 3D printing (standard library only).

  python meshy.py setup                                   what is installed and connected, next step
  python meshy.py balance
  python meshy.py make --prompt "a small owl figurine" --name owl --height-mm 70 --dry-run    price first
  python meshy.py make --image a.png [--image side.png] --name dragon --height-mm 80   mesh (20) + free check
  python meshy.py check  --task ID --height-mm 80        is it printable? (free)
  python meshy.py repair --task ID --height-mm 80        fixed mesh + STL/3MF (10 + 1)
  python meshy.py retexture --task ID (--prompt "..." | --image ref.png)  colour it (10)
  python meshy.py color  --task ID --max-colors 4        .3mf split into filament colours (10)
  python meshy.py split  --task ID [--mode by_parts --prompt "head, body"] [--plate] [--connectors]  (10)
  python meshy.py relief --image photo.png --size-mm 100 [--variant high]  bas-relief from a photo (20)
  python meshy.py convert --task ID --formats stl,3mf    another file format (1)
  python meshy.py get --task ID --name dragon            fetch a task you already paid for (free)

Every paid command takes --dry-run: it prints the request and the credits, and sends nothing.

Sign-in, in this order:
  1. MESHY_API_KEY in the environment, or in this skill's .env file (MESHY_API_KEY=msy_...)
  2. the official Meshy CLI, signed in with `meshy auth login` (npm install -g meshy-cli@1)
Older commands still work: `image PATH`, `text "PROMPT"`, `status ID`, `download ID`.
Spec: https://docs.meshy.ai/api/v2/llms-full.txt (checked 29 December 2026).
"""
import argparse, base64, json, mimetypes, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

API = "https://api.meshy.ai/openapi/v2"
HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
MODEL_FILES = (".glb", ".stl", ".3mf", ".obj", ".fbx", ".usdz", ".blend")
GEOMETRY = ("meshy-7.5", "latest", "meshy-7.1", "meshy-6-lite", "meshy-smart-topology-latest", "meshy-t3-preview", "meshy-t2.5")

NO_AUTH = """No Meshy sign-in found. Pick one:

  A. Meshy CLI (recommended, signs in through your browser):
       npm install -g meshy-cli@1
       meshy auth login
     The Meshy API needs a Pro plan or above to create models.

  B. An API key (meshy.ai/developers/keys, Pro plan or above):
       Windows (PowerShell, once):  [Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY","User")
       Mac / Linux:                 echo 'export MESHY_API_KEY=msy_YOUR_KEY' >> ~/.zshrc
     or put the line MESHY_API_KEY=msy_YOUR_KEY in this skill's .env file.
     Then restart the terminal and Claude Code. Never paste the key into the chat.

  On the Free plan, connect the Meshy MCP server instead (https://mcp.meshy.ai/mcp)."""


# ---------------------------------------------------------------- sign-in
def api_key():
    k = os.environ.get("MESHY_API_KEY", "").strip()
    env = SKILL / ".env"
    if not k and env.exists():
        m = re.search(r"^\s*MESHY_API_KEY\s*=\s*['\"]?([^\s'\"]+)", env.read_text(encoding="utf-8"), re.M)
        k = m.group(1) if m else ""
    return k


def meshy_cli():
    """Path of the official Meshy CLI, or None."""
    for name in ("meshy", "meshy.cmd"):
        p = shutil.which(name)
        if p:
            return p
    return None


def cli_json(args, data=None):
    """Run the Meshy CLI with JSON output. Returns (exit code, parsed envelope or None)."""
    cmd = [meshy_cli(), *args, "--format", "json", "--no-update-check"]
    tmp = None
    if data is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(data, tmp); tmp.close()
        cmd += ["--data", "@" + tmp.name]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=200)
    finally:
        if tmp:
            os.unlink(tmp.name)
    try:
        return r.returncode, json.loads(r.stdout)
    except ValueError:
        return r.returncode, None


_ROUTE = None


def route():
    """'key' when an API key is set, 'cli' when the Meshy CLI is signed in."""
    global _ROUTE
    if _ROUTE:
        return _ROUTE
    if api_key():
        _ROUTE = "key"
    elif meshy_cli() and cli_json(["auth", "status"])[0] == 0:
        _ROUTE = "cli"
    else:
        sys.exit(NO_AUTH)
    return _ROUTE


# ---------------------------------------------------------------- requests
def call(method, path, body=None):
    """One request. A 429 on a create means nothing was created or charged, so it is safe to wait and resend."""
    for attempt in range(6):
        if route() == "cli":
            code, env = cli_json(["api", method, "/v2" + path], body)
            res = (env or {}).get("result") or {}
            status = res.get("http_status") or ((env or {}).get("error") or {}).get("http_status")
            if env and env.get("ok") and status and status < 300:
                return res.get("body"), 5
            err = (env or {}).get("error") or {}
            j = res.get("body") if isinstance(res.get("body"), dict) else {"message": err.get("message"), "code": err.get("code")}
            if code == 10:
                sys.exit("Meshy CLI: the request was sent but its outcome is unknown. Do not create again: "
                         "check `meshy tasks list` for the task.")
        else:
            req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Authorization": "Bearer " + api_key(), "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=150) as r:
                    return json.load(r), int(r.headers.get("Retry-After") or 5)
            except urllib.error.HTTPError as e:
                status = e.code
                text = e.read().decode("utf-8", "replace")
                try:
                    j = json.loads(text)
                except ValueError:
                    j = {"message": text}
        code = (j or {}).get("code")
        if status == 429:
            if method == "GET":
                return None, 15
            wait_s = 30 if code == "pending_task_limit_reached" else 10
            print(f"  Meshy busy ({code}), nothing charged. Waiting {wait_s} s", flush=True)
            time.sleep(wait_s)
            continue
        hint = {401: " (the key or sign-in was refused)", 402: " (no credits, or the plan does not allow this: the API needs Pro or above)"}.get(status, "")
        param = f" [{j['param']}]" if (j or {}).get("param") else ""
        sys.exit(f"Meshy {status} {code}{param}: {str((j or {}).get('message'))[:500]}{hint}")
    sys.exit("Meshy stayed busy. Nothing was created; try again in a few minutes.")


def wait(task, retry=5, limit=1500):
    tid, end, shown, errs = task["id"], time.time() + limit, None, 0
    while task["status"] not in ("SUCCEEDED", "FAILED", "CANCELED"):
        if time.time() > end:
            sys.exit(f"Still running. Fetch it later (free): get --task {tid}")
        time.sleep(max(3, retry))
        try:
            new, retry = call("GET", f"/tasks/{tid}")
            errs = 0
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            errs += 1
            if errs > 5:
                sys.exit(f"Connection lost ({e}). The task is safe: get --task {tid}")
            continue
        task = new or task
        if task.get("progress") != shown:
            shown = task.get("progress"); print(f"  {task['status']} {shown}%", flush=True)
    if task["status"] != "SUCCEEDED":
        err = task.get("task_error") or {}
        hint = " (Meshy's side: one retry is reasonable)" if err.get("type") in ("timeout", "service_unavailable", "server_error") else ""
        sys.exit(f"{task['status']}: {err.get('type')} {err.get('code') or ''} {err.get('message')}{hint}")
    return task


# ---------------------------------------------------------------- prices
def credits(path, b):
    """Credit estimate from docs.meshy.ai/api/pricing (29 Dec 2026). Prices can change."""
    if path in ("/text-to-3d", "/image-to-3d", "/multi-image-to-3d"):
        m = b.get("ai_model", "latest")
        mesh = {"meshy-6-lite": 5, "meshy-t2.5": 5, "meshy-t2": 5, "meshy-t3-preview": 10,
                "meshy-smart-topology-latest": 10}.get(m, 20)
        tex = 0
        if b.get("should_texture"):
            tex = 15 if b.get("texture_resolution") == "8k" else 10
        return mesh + tex + (5 if b.get("geometry_resolution") in ("2k", "4k") else 0)
    return {"/print/analyze": 0, "/print/repair": 10, "/print/multi-color": 10, "/print/split": 10,
            "/relief": 20, "/retexture": 10, "/convert": 1}.get(path, 0)


def short(b):
    """The request without the base64 picture data, for printing."""
    def cut(v):
        if isinstance(v, str) and v.startswith("data:"):
            return v[:30] + f"...({len(v) // 1024} kB)"
        if isinstance(v, list):
            return [cut(x) for x in v]
        return v
    return {k: cut(v) for k, v in b.items()}


def create(path, body, dry=False):
    c = credits(path, body)
    if dry:
        print(json.dumps({"dry_run": True, "route": f"POST {API}{path}", "estimated_credits": c,
                          "request": short(body)}, indent=1, ensure_ascii=False))
        print(f"Nothing sent. This step costs about {c} credits.")
        return None
    print(f"Sending POST {path} (about {c} credits)", flush=True)
    try:
        task, retry = call("POST", path, body)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        sys.exit(f"No answer from Meshy ({e}). The task may exist: list it (GET /tasks), never resend the create.")
    print("task", task["id"], flush=True)
    return wait(task, retry)


# ---------------------------------------------------------------- files
def uri(p):
    if re.match(r"https?://|data:", p):
        return p
    if not os.path.isfile(p):
        sys.exit(f"No such file: {p}")
    return f"data:{mimetypes.guess_type(p)[0] or 'image/png'};base64,{base64.b64encode(Path(p).read_bytes()).decode()}"


def save(task, name, out):
    """Download every model file and picture in the task's output (links expire after 3 days)."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    found, saved = {}, []
    def walk(v, k=""):
        if isinstance(v, dict):
            for a, b in v.items(): walk(b, a)
        elif isinstance(v, list):
            for i, b in enumerate(v): walk(b, f"{k}{i}")
        elif isinstance(v, str) and v.startswith("http"):
            found.setdefault(v, k)
    walk(task.get("output") or {})
    for url, k in found.items():
        ext = os.path.splitext(url.split("?")[0])[1] or ".bin"
        f = out / (f"{name}{ext}" if ext in MODEL_FILES else f"{name}-{k.replace('_url', '')}{ext}")
        if f.exists() and ext not in (".png", ".jpg", ".webp"):
            f = out / f"{name}-{task['id'][-6:]}{ext}"
        with urllib.request.urlopen(url, timeout=300) as r:
            f.write_bytes(r.read())
        print(f"saved {f} ({f.stat().st_size // 1024} kB)")
        saved.append(f)
    return saved


def ready_file(saved, name, out, height):
    """Free local pass: scale to mm, keep the main body, flat base -> <name>_ready.stl/.3mf."""
    src = next((f for f in saved if f.suffix == ".glb"), None) or next((f for f in saved if f.suffix == ".stl"), None)
    if not src:
        return
    cmd = [sys.executable, "-X", "utf8", str(HERE / "cleanup.py"), str(src), "--height", str(height or 70),
           "--out", str(out), "--name", name]
    print(f"\nLocal clean-up (free): {name}_ready.stl/.3mf at {height or 70:g} mm tall", flush=True)
    r = subprocess.run(cmd)
    if r.returncode == 1:
        print("Clean-up skipped (python -m pip install trimesh numpy scipy networkx lxml). The Meshy files above still work.")


def textured(task):
    o = task.get("output") or {}
    return any((t or {}).get("base_color") for t in o.get("texture_urls") or [])


def size(a):
    if a.height_mm and a.longest_mm:
        sys.exit("Give --height-mm or --longest-mm, not both")
    if a.height_mm: return {"intended_print_height_mm": a.height_mm}
    if a.longest_mm: return {"intended_print_longest_side_mm": a.longest_mm}
    return {}


def verdict(t):
    p = (t.get("output") or {}).get("printability") or {}
    m, tw = p.get("metrics") or {}, p.get("thin_walls") or {}
    ip = p.get("intended_print") or {}
    print(f"\nPrint check: {str(p.get('status')).upper()}  (errors {p.get('error_count')}, warnings {p.get('warning_count')})")
    print(f"  watertight {m.get('is_watertight')}, holes {m.get('holes')}, non-manifold edges {m.get('non_manifold_edges')}, "
          f"degenerate faces {m.get('degenerate_faces')}, thin walls {tw.get('status')} at {ip.get('height_mm') or ip.get('longest_side_mm')} mm")
    if p.get("status") == "warning":
        print("  A warning alone is fine to print; check the preview in the slicer.")
    return p.get("status")


def done(t):
    c = t.get("consumed_credits")
    print("done", t["id"], f"{c} credits" if c is not None else "")


# ---------------------------------------------------------------- setup check
def setup():
    def line(ok, what, nxt=""):
        print(f"  [{'ok' if ok else '--'}] {what}" + (f"\n        next: {nxt}" if nxt and not ok else ""))
    print("Sparta 3D Print - setup check (nothing here costs credits)\n")
    print("Meshy (makes the models):")
    cli = meshy_cli()
    signed = bool(cli) and cli_json(["auth", "status"])[0] == 0
    line(bool(cli), "Meshy CLI installed", "npm install -g meshy-cli@1   (needs Node.js 22+)")
    if cli:
        line(signed, "Meshy CLI signed in", "meshy auth login   (opens the browser, approve the code)")
    line(bool(api_key()), "MESHY_API_KEY set (fallback for the CLI)",
         "not needed if the CLI is signed in. Otherwise create a key at meshy.ai/developers/keys and run (Windows) "
         '[Environment]::SetEnvironmentVariable("MESHY_API_KEY","msy_YOUR_KEY","User") or (Mac) add '
         "export MESHY_API_KEY=msy_YOUR_KEY to ~/.zshrc, then restart the terminal")
    if api_key() or signed:
        b, _ = call("GET", "/balance")
        line(True, f"Meshy answers: {b.get('balance')} credits left (via {'API key' if route() == 'key' else 'Meshy CLI'})")
    else:
        print("  -> Without a sign-in nothing can be generated. Free plan? Use the Meshy MCP server: "
              "claude mcp add --transport http meshy https://mcp.meshy.ai/mcp")
    print("\nLocal tools:")
    try:
        import trimesh  # noqa: F401
        line(True, "Python geometry packages (trimesh)")
    except ImportError:
        line(False, "Python geometry packages", "python -m pip install -r requirements.txt   (from the pack)")
    skills = SKILL.parent
    for s, why in (("logo-to-keychain", "keychains from a logo"), ("bambu-studio-ai", "slicing and printer control")):
        line((skills / s / "SKILL.md").exists(), f"skill {s} ({why})", "install the whole Sparta 3D Print pack")
    blender = os.environ.get("BLENDER") or shutil.which("blender")
    if not blender:
        import glob
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        hits = sorted(glob.glob(os.path.join(pf, "Blender Foundation", "Blender*", "blender.exe"))) + \
            [p for p in ["/Applications/Blender.app/Contents/MacOS/Blender"] if os.path.exists(p)]
        blender = hits[-1] if hits else None
    line(bool(blender), "Blender 4.2+ (keychain brandmark mode)", "install from blender.org, or set BLENDER to blender.exe")
    slicer = os.environ.get("BAMBU_STUDIO") or next((p for p in [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Bambu Studio", "bambu-studio.exe"),
        "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "OrcaSlicer", "orca-slicer.exe"),
        "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer"] if os.path.exists(p)), None) or shutil.which("bambu-studio")
    line(bool(slicer), "Bambu Studio (or OrcaSlicer) to slice", "install Bambu Studio from bambulab.com/download")
    print("\nPrinter control is optional and lives in bambu-studio-ai: python -X utf8 ~/.claude/skills/bambu-studio-ai/scripts/doctor.py")


# ---------------------------------------------------------------- old command names
def legacy(argv):
    """Map the 2026-11 commands (image/text/status/download) onto the new ones."""
    if len(argv) > 1 and argv[1] in ("image", "text", "status", "download"):
        cmd, rest = argv[1], argv[2:]
        pos = rest[0] if rest and not rest[0].startswith("--") else None
        rest = rest[1:] if pos else rest
        rest = ["--height-mm" if r == "--height" else r for r in rest]
        if "--refine" in rest:
            rest = [r for r in rest if r != "--refine"] + ["--texture", "meshy-7"]
        rest = [r for r in rest if r not in ("--no-texture", "--no-cleanup")]
        if "--kind" in rest:
            i = rest.index("--kind"); del rest[i:i + 2]
        if cmd in ("image", "text"):
            return [argv[0], "make", "--image" if cmd == "image" else "--prompt", pos or "", *rest]
        return [argv[0], "get", "--task", pos or "", *rest]
    return argv


def main():
    sys.argv = legacy(sys.argv)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices="setup balance make check repair retexture color split relief convert get".split())
    p.add_argument("--image", action="append", default=[]); p.add_argument("--prompt"); p.add_argument("--task")
    p.add_argument("--name", default="model"); p.add_argument("--out", default="3d-assets")
    p.add_argument("--model", default="meshy-7.5", choices=GEOMETRY,
                   help="meshy-7.5 (= latest) for prints; meshy-7.1 older print model; meshy-6-lite cheap draft; "
                        "meshy-smart-topology-latest light mesh")
    p.add_argument("--texture", default="none", choices="none meshy-7 meshy-n1 meshy-6-lite".split(),
                   help="none for prints; colour comes later with retexture")
    p.add_argument("--detail", default="standard", choices=["standard", "2k"], help="4k is left out: it fails print checks and slicers")
    p.add_argument("--polycount", type=int); p.add_argument("--formats", default="glb,stl,3mf")
    p.add_argument("--height-mm", type=float); p.add_argument("--longest-mm", type=float)
    p.add_argument("--printer", default="fdm", choices="fdm sla full_color".split())
    p.add_argument("--max-colors", type=int, default=4); p.add_argument("--style", default="cartoon", choices="cartoon realistic".split())
    p.add_argument("--mode", default="auto", choices="auto by_parts by_color".split())
    p.add_argument("--plate", action="store_true", help="split: lay the parts out on the plate")
    p.add_argument("--connectors", action="store_true", help="split: add pegs so the parts fit together")
    p.add_argument("--variant", default="low", choices=["low", "high"]); p.add_argument("--size-mm", type=float)
    p.add_argument("--dry-run", action="store_true", help="print the request and the credits, send nothing")
    p.add_argument("--no-check", action="store_true", help="make: skip the free print check and the local clean-up")
    p.add_argument("--orient", default="upright", choices=["upright", "auto", "none"], help=argparse.SUPPRESS)
    a = p.parse_args()
    fmts = [f for f in a.formats.split(",") if f]
    if a.cmd == "setup":
        return setup()
    if a.cmd == "balance":
        return print(json.dumps(call("GET", "/balance")[0]))
    if a.cmd not in ("make", "relief") and not a.task:
        sys.exit("--task is required")

    if a.cmd == "make":
        if bool(a.image) == bool(a.prompt):
            sys.exit("Give --image (1 to 4) or --prompt, not both")
        if len(a.image) > 4:
            sys.exit("At most 4 images")
        if len(a.image) > 1:
            if a.model not in ("meshy-7.5", "meshy-7.1", "meshy-6-lite", "latest"):
                sys.exit("Several photos take meshy-7.5, meshy-7.1 or meshy-6-lite")
            if a.texture == "meshy-6-lite":
                sys.exit("Several photos take --texture meshy-7 or meshy-n1")
        if a.detail != "standard" and a.model not in ("meshy-7.5", "meshy-7.1", "latest"):
            sys.exit("--detail 2k needs meshy-7.5 or meshy-7.1")
        b = {"ai_model": a.model, "should_texture": a.texture != "none", "target_formats": fmts}
        if a.texture != "none": b["texture_model"] = a.texture
        if a.detail != "standard": b["geometry_resolution"] = a.detail
        if a.polycount or a.model in ("meshy-smart-topology-latest", "meshy-t3-preview"):
            if a.polycount: b["target_polycount"] = a.polycount
            if a.model in ("meshy-smart-topology-latest", "meshy-t3-preview"): b["topology"] = "triangle"
        if a.prompt: path = "/text-to-3d"; b["prompt"] = a.prompt[:800]
        elif len(a.image) == 1: path = "/image-to-3d"; b["image_url"] = uri(a.image[0])
        else: path = "/multi-image-to-3d"; b["image_urls"] = [uri(i) for i in a.image]
        if a.dry_run:
            create(path, b, dry=True)
            if not a.no_check:
                print("Then a print check (free) and a local clean-up to mm (free).")
            return
        t = create(path, b)
        saved = save(t, a.name, a.out); done(t)
        if a.no_check:
            return
        print("\nChecking printability (free)", flush=True)
        c = create("/print/analyze", {"input_task_id": t["id"], "printer_type": a.printer, **size(a)})
        st = verdict(c)
        if st == "error":
            print(f"\nThe check found errors. Repair costs 10 + 1 credits:\n  meshy.py repair --task {t['id']} --name {a.name}"
                  + (f" --height-mm {a.height_mm:g}" if a.height_mm else ""))
        if a.texture == "none":
            ready_file(saved, a.name, a.out, a.height_mm)
        return
    elif a.cmd == "check":
        t = create("/print/analyze", {"input_task_id": a.task, "printer_type": a.printer, **size(a)}, a.dry_run)
        if t:
            verdict(t); print(json.dumps(t["output"], indent=1, ensure_ascii=False))
        return
    elif a.cmd == "repair":
        # Repair returns a GLB only, so the STL/3MF made earlier is the model *before* the repair.
        t = create("/print/repair", {"input_task_id": a.task, "printer_type": a.printer, **size(a)}, a.dry_run)
        if not t:
            return print("Plus 1 credit to convert the repaired model to STL and 3MF.")
        saved = save(t, a.name + "-repaired", a.out); done(t)
        print("Converting the repaired model to STL and 3MF (1 credit)")
        c = create("/convert", {"input_task_id": t["id"], "target_formats": [f for f in fmts if f != "glb"] or ["stl", "3mf"]})
        saved += save(c, a.name + "-repaired", a.out); done(c)
        print(f"Repaired task: {t['id']} (use it for check, retexture, split)")
        ready_file(saved, a.name + "-repaired", a.out, a.height_mm)
        return
    elif a.cmd == "retexture":
        if bool(a.image) == bool(a.prompt): sys.exit("Give --image or --prompt, not both")
        b = {"input_task_id": a.task, "texture_model": a.texture if a.texture != "none" else "meshy-7", "target_formats": ["glb"]}
        b.update({"texture_prompt": a.prompt} if a.prompt else {"texture_image_url": uri(a.image[0])})
        t = create("/retexture", b, a.dry_run)
    elif a.cmd == "color":
        if not a.dry_run:
            src = wait(call("GET", f"/tasks/{a.task}")[0])
            if not textured(src):
                sys.exit("That model has no colours (it was made without a texture, or a repair removed it). "
                         f"Colour it first: retexture --task {a.task} --prompt \"...\" (10 credits), then color the new task.")
        t = create("/print/multi-color", {"input_task_id": a.task, "max_colors": a.max_colors, "style": a.style,
                                          "printer_brand": "bambu"}, a.dry_run)
    elif a.cmd == "split":
        b = {"input_task_id": a.task, "mode": a.mode, "target_formats": [f for f in fmts if f != "3mf"] + ["3mf"],
             "layout": "on_plate" if a.plate else "assembled", "connectors": a.connectors}
        if a.prompt: b["prompt"] = a.prompt
        t = create("/print/split", b, a.dry_run)
    elif a.cmd == "relief":
        if len(a.image) != 1: sys.exit("relief takes one --image")
        b = {"image_url": uri(a.image[0]), "variant": a.variant, "target_formats": [f for f in fmts if f in ("glb", "stl", "3mf", "obj")] or ["stl"]}
        if a.size_mm: b["size_mm"] = a.size_mm
        t = create("/relief", b, a.dry_run)
    elif a.cmd == "convert":
        t = create("/convert", {"input_task_id": a.task, "target_formats": fmts}, a.dry_run)
    else:
        t = wait(call("GET", f"/tasks/{a.task}")[0])
    if t:
        save(t, a.name, a.out)
        done(t)


if __name__ == "__main__":
    main()
