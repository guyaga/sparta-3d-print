#!/usr/bin/env python3
"""
meshy.py - a sentence or an image -> Meshy 3D model -> cleaned, print-ready STL + 3MF.

    python -X utf8 meshy.py image photo.png --name owl                 # image -> 3D -> cleanup
    python -X utf8 meshy.py text "a small owl figurine" --name owl     # text -> 3D (preview mesh) -> cleanup
    python -X utf8 meshy.py text "a small owl figurine" --refine       # + texture pass (extra credits)
    python -X utf8 meshy.py image photo.png --dry-run                  # show the request + credit cost, send nothing
    python -X utf8 meshy.py status <task_id> [--kind image|text]
    python -X utf8 meshy.py download <task_id> [--kind image|text] --name owl

The API key is read ONLY from the MESHY_API_KEY environment variable and is never printed.
Pure standard library (urllib); the cleanup step needs trimesh (see requirements.txt).
"""

import argparse
import base64
import json
import mimetypes
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

API = "https://api.meshy.ai/openapi"
ENDPOINTS = {
    "image": f"{API}/v1/image-to-3d",
    "text": f"{API}/v2/text-to-3d",
}
HERE = os.path.dirname(os.path.abspath(__file__))
MAX_IMAGE_MB = 20

# Credit prices from https://docs.meshy.ai/en/api/pricing (checked Nov 2026).
# They change - the dry run says so.
CREDITS = {
    ("image", "meshy-6-lite", False): 5,
    ("image", "meshy-6-lite", True): 15,
    ("image", "full", False): 20,
    ("image", "full", True): 30,
    ("text-preview", "meshy-6-lite"): 5,
    ("text-preview", "full"): 20,
    ("text-refine",): 10,
}

MISSING_KEY = """
MESHY_API_KEY is not set.  /  חסר מפתח MESHY_API_KEY.

עברית:
  1. קחו מפתח ב- https://www.meshy.ai/api  (Settings > API keys).
  2. ב-PowerShell הריצו פעם אחת (שומר את המפתח למשתמש שלכם ב-Windows):
       [Environment]::SetEnvironmentVariable("MESHY_API_KEY", "msy_YOUR_KEY_HERE", "User")
  3. סגרו ופתחו מחדש את הטרמינל ואת Claude Code, כדי שיראו את המשתנה החדש.
  אל תדביקו את המפתח בתוך קבצי הסקיל או בצ'אט.

English:
  1. Get a key at https://www.meshy.ai/api  (Settings > API keys).
  2. Windows, PowerShell, once (stores it as a User environment variable):
       [Environment]::SetEnvironmentVariable("MESHY_API_KEY", "msy_YOUR_KEY_HERE", "User")
     or: Start > "Edit environment variables for your account" > New.
     Mac/Linux: add  export MESHY_API_KEY=msy_YOUR_KEY_HERE  to ~/.zshrc or ~/.bashrc
  3. Close and reopen the terminal and Claude Code so they pick it up.
  Never paste the key into skill files or the chat.
"""


# ---------------------------------------------------------------- helpers
def api_key(required=True):
    key = os.environ.get("MESHY_API_KEY", "").strip()
    if not key and required:
        print(MISSING_KEY, file=sys.stderr)
        sys.exit(3)
    return key


def model_tier(ai_model):
    return "meshy-6-lite" if ai_model == "meshy-6-lite" else "full"


def image_to_data_uri(path):
    if not os.path.isfile(path):
        sys.exit(f"ERROR: image not found: {path}")
    size_mb = os.path.getsize(path) / 1e6
    if size_mb > MAX_IMAGE_MB:
        sys.exit(f"ERROR: image is {size_mb:.1f} MB; Meshy accepts up to {MAX_IMAGE_MB} MB")
    mime = mimetypes.guess_type(path)[0] or "image/png"
    if mime not in ("image/png", "image/jpeg", "image/webp"):
        sys.exit(f"ERROR: {mime} not supported - use PNG, JPG or WebP")
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode('ascii')}"


def short(payload):
    """Copy of a payload safe to print (data URIs truncated)."""
    out = {}
    for k, v in payload.items():
        if isinstance(v, str) and v.startswith("data:"):
            out[k] = f"{v[:40]}... ({len(v) * 3 // 4 // 1024} KB base64)"
        else:
            out[k] = v
    return out


def request(method, url, payload=None, retries=4):
    key = api_key()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"Bearer {key}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:500]
            if e.code == 429 and attempt < retries:
                print("   rate limited (429) - waiting 30 s ...")
                time.sleep(30)
                continue
            hint = {
                400: "bad request - check the image/prompt and parameters",
                401: "auth failed - MESHY_API_KEY is wrong or revoked",
                402: "no credits left - top up at https://www.meshy.ai",
                404: "task not found - wrong id, or wrong --kind (image/text)",
            }.get(e.code, "")
            sys.exit(f"ERROR: Meshy HTTP {e.code} {hint}\n{body}")
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(5)
                continue
            sys.exit(f"ERROR: network: {e}")


def poll(kind, task_id, interval=10, timeout=1800):
    url = f"{ENDPOINTS[kind]}/{task_id}"
    t0 = time.time()
    while True:
        t = request("GET", url)
        st, pr = t.get("status"), t.get("progress", "?")
        print(f"   {kind} {task_id[:8]}...  {st}  {pr}%")
        if st == "SUCCEEDED":
            return t
        if st in ("FAILED", "CANCELED"):
            err = (t.get("task_error") or {}).get("message", "")
            sys.exit(f"ERROR: task {st} {err}")
        if time.time() - t0 > timeout:
            sys.exit(f"ERROR: still {st} after {timeout // 60} min. Resume later with:  meshy.py download {task_id} --kind {kind}")
        time.sleep(interval)


def find_kind(task_id):
    """Try image-to-3d first, then text-to-3d."""
    for kind in ("image", "text"):
        req = urllib.request.Request(f"{ENDPOINTS[kind]}/{task_id}")
        req.add_header("Authorization", f"Bearer {api_key()}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                json.loads(r.read())
                return kind
        except urllib.error.HTTPError:
            continue
    sys.exit("ERROR: task not found as image-to-3d or text-to-3d")


def download(task, out_dir, name, formats):
    os.makedirs(out_dir, exist_ok=True)
    urls = task.get("model_urls") or {}
    got = {}
    for fmt in formats:
        u = urls.get(fmt)
        if not u:
            continue
        dst = os.path.join(out_dir, f"{name}.{fmt}")
        urllib.request.urlretrieve(u, dst)
        got[fmt] = dst
        print(f"   saved {dst}")
    thumb = task.get("thumbnail_url")
    if thumb:
        dst = os.path.join(out_dir, f"{name}_thumb.png")
        try:
            urllib.request.urlretrieve(thumb, dst)
            print(f"   saved {dst}")
        except Exception:
            pass
    with open(os.path.join(out_dir, f"{name}.task.json"), "w", encoding="utf-8") as f:
        # model_urls are signed, short-lived links; nothing secret in here.
        json.dump({"id": task.get("id"), "status": task.get("status"),
                   "consumed_credits": task.get("consumed_credits")}, f, indent=2)
    if not got:
        sys.exit(f"ERROR: none of {formats} in model_urls: {list(urls)}")
    return got


def run_cleanup(files, out_dir, name, height, orient):
    src = files.get("glb") or files.get("stl") or files.get("obj") or files.get("3mf")
    cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, "cleanup.py"), src,
           "--out", out_dir, "--name", name, "--height", str(height), "--orient", orient]
    print("\n-> cleanup:", os.path.basename(src))
    return subprocess.call(cmd)


# ---------------------------------------------------------------- commands
def cmd_image(a):
    payload = {
        "image_url": None,
        "ai_model": a.model,
        "should_texture": not a.no_texture,
        "should_remesh": True,
        "topology": "triangle",
        "target_polycount": a.polycount,
        "enable_pbr": False,
        "target_formats": a.formats.split(","),
    }
    credits = CREDITS[("image", model_tier(a.model), not a.no_texture)]
    if a.dry_run:
        if not os.path.isfile(a.image):
            sys.exit(f"ERROR: image not found: {a.image}")
        size_kb = os.path.getsize(a.image) // 1024
        payload["image_url"] = (f"<base64 data URI of {os.path.basename(a.image)}, "
                                f"{mimetypes.guess_type(a.image)[0] or 'image/png'}, {size_kb} KB>")
        _dry("POST", ENDPOINTS["image"], payload, credits, a)
        return
    api_key()
    payload["image_url"] = image_to_data_uri(a.image)
    print(f"-> image-to-3d  ({a.model}, ~{credits} credits)")
    task_id = request("POST", ENDPOINTS["image"], payload)["result"]
    print(f"   task id: {task_id}")
    task = poll("image", task_id)
    _finish(task, a)


def cmd_text(a):
    preview = {
        "mode": "preview",
        "prompt": a.prompt,
        "ai_model": a.model,
        "should_remesh": True,
        "topology": "triangle",
        "target_polycount": a.polycount,
        "target_formats": a.formats.split(","),
    }
    credits = CREDITS[("text-preview", model_tier(a.model))] + (CREDITS[("text-refine",)] if a.refine else 0)
    if len(a.prompt) > 800:
        sys.exit("ERROR: prompt is longer than 800 characters")
    if a.dry_run:
        _dry("POST", ENDPOINTS["text"], preview, credits, a,
             extra="then refine: {mode: refine, preview_task_id: <id>, enable_pbr: false}" if a.refine else None)
        return
    api_key()
    print(f"-> text-to-3d preview  ({a.model}, ~{credits} credits total)")
    pid = request("POST", ENDPOINTS["text"], preview)["result"]
    print(f"   preview task id: {pid}")
    task = poll("text", pid)
    if a.refine:
        refine = {"mode": "refine", "preview_task_id": pid, "enable_pbr": False,
                  "target_formats": a.formats.split(",")}
        rid = request("POST", ENDPOINTS["text"], refine)["result"]
        print(f"   refine task id: {rid}")
        task = poll("text", rid)
    _finish(task, a)


def cmd_status(a):
    kind = a.kind or find_kind(a.task_id)
    t = request("GET", f"{ENDPOINTS[kind]}/{a.task_id}")
    print(json.dumps({k: t.get(k) for k in ("id", "status", "progress", "consumed_credits", "created_at")}
                     | {"kind": kind, "formats": list((t.get("model_urls") or {}).keys())}, indent=2))


def cmd_download(a):
    kind = a.kind or find_kind(a.task_id)
    task = poll(kind, a.task_id)
    _finish(task, a)


def _finish(task, a):
    out = a.out
    files = download(task, out, a.name, a.formats.split(","))
    if a.no_cleanup:
        return
    rc = run_cleanup(files, out, a.name, a.height, a.orient)
    if rc == 0:
        print(f"\nReady to print: {os.path.join(out, a.name + '_ready.3mf')}")
    else:
        print("\nCleanup could not make the mesh watertight - check the report above.")


def _dry(method, url, payload, credits, a, extra=None):
    print("DRY RUN - nothing sent, no credits used.\n")
    print(f"{method} {url}")
    print("Authorization: Bearer <MESHY_API_KEY from environment>  "
          f"(set: {'yes' if api_key(required=False) else 'NO - real runs will fail, see --help'})")
    print(json.dumps(short(payload), indent=2, ensure_ascii=False))
    if extra:
        print(extra)
    print(f"\nEstimated cost: ~{credits} Meshy credits "
          f"(prices from docs.meshy.ai/en/api/pricing, Nov 2026 - check before big batches)")
    print(f"After download: cleanup.py -> {os.path.join(a.out, a.name)}_ready.stl/.3mf at {a.height:g} mm tall")


def main():
    ap = argparse.ArgumentParser(description="Meshy text/image -> print-ready 3D (Windows-first)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, gen=True):
        p.add_argument("--out", default="./3d-assets", help="output folder (default ./3d-assets)")
        p.add_argument("--name", default="model", help="base file name")
        p.add_argument("--formats", default="glb,stl,3mf", help="model formats to request/download")
        p.add_argument("--height", type=float, default=70.0, help="cleanup: final height in mm")
        p.add_argument("--orient", default="upright", choices=["upright", "auto", "none"])
        p.add_argument("--no-cleanup", action="store_true", help="download only, skip cleanup.py")
        if gen:
            p.add_argument("--model", default="latest",
                           help="latest | meshy-6 | meshy-6-lite (cheapest) ...")
            p.add_argument("--polycount", type=int, default=30000)
            p.add_argument("--dry-run", action="store_true", help="print the request + credit estimate, send nothing")

    p = sub.add_parser("image", help="local image -> 3D")
    p.add_argument("image")
    p.add_argument("--no-texture", action="store_true", help="mesh only (cheaper; fine for single-colour prints)")
    common(p)
    p.set_defaults(func=cmd_image)

    p = sub.add_parser("text", help="text prompt -> 3D")
    p.add_argument("prompt")
    p.add_argument("--refine", action="store_true", help="also run the texture (refine) pass")
    common(p)
    p.set_defaults(func=cmd_text)

    p = sub.add_parser("status", help="show a task's status")
    p.add_argument("task_id")
    p.add_argument("--kind", choices=["image", "text"])
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("download", help="wait for a task, download, clean up")
    p.add_argument("task_id")
    p.add_argument("--kind", choices=["image", "text"])
    common(p, gen=False)
    p.set_defaults(func=cmd_download)

    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
