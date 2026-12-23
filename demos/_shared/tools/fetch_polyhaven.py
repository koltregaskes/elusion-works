#!/usr/bin/env python3
"""Fetch scanned PBR materials from Poly Haven (CC0) and convert them for the demos.

Usage: python3 demos/_shared/tools/fetch_polyhaven.py demos/<demo>/tools/materials.json [--only set,set]

The manifest lists texture sets by the name the demo loads them under:

    {
      "out": "../assets/tex",
      "sets": {
        "cobbles": {"asset": "cobblestone_floor_04", "res": "1k", "tile": 2.0}
      }
    }

For each set this writes <set>_color.webp, <set>_normal.webp (OpenGL convention)
and <set>_orm.webp (R ambient occlusion, G roughness, B metalness), and records
the scan in <out>/scans.json:

    {"cobbles": {"asset": "cobblestone_floor_04", "metres": 1.5, "uvScale": 1.3333}}

`metres` is the real-world width the scan covers. `tile` is how many metres one
UV unit spans on the kit meshes, so `uvScale` (tile / metres) makes the scan
appear at its true size. Sets without a `tile` are sampled in world space by the
demo, which reads `metres` instead.

Needs ffmpeg with libwebp. Downloads are cached in $POLYHAVEN_CACHE (default
~/.cache/polyhaven) so a rebuild does not fetch again.
"""
import json
import os
import subprocess
import sys
import urllib.request

API = "https://api.polyhaven.com"
UA = {"User-Agent": "elusion-works-demos/1.0"}
CACHE = os.environ.get("POLYHAVEN_CACHE", os.path.expanduser("~/.cache/polyhaven"))


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def download(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dest)
    return dest


def ffmpeg(args):
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args], check=True)


def pick(files, key, res):
    """URL of map `key` at `res` as a JPEG, or None when the asset has no such map."""
    entry = files.get(key, {}).get(res, {}).get("jpg")
    return entry["url"] if entry else None


def build_set(name, spec, out_dir):
    asset, res = spec["asset"], spec.get("res", "1k")
    info = get_json(f"{API}/info/{asset}")
    files = get_json(f"{API}/files/{asset}")
    metres = round(float(info["dimensions"][0]) / 1000.0, 4)
    cache = os.path.join(CACHE, asset, res)

    def fetch(key):
        url = pick(files, key, res)
        return download(url, os.path.join(cache, os.path.basename(url))) if url else None

    colour = fetch("Diffuse") or fetch("diff")
    normal = fetch("nor_gl")
    arm = fetch("arm")
    if not colour or not normal:
        raise SystemExit(f"{asset}: no colour or OpenGL normal map at {res}")
    q = str(spec.get("quality", 82))
    ffmpeg(["-i", colour, "-c:v", "libwebp", "-quality", q, os.path.join(out_dir, f"{name}_color.webp")])
    ffmpeg(["-i", normal, "-c:v", "libwebp", "-quality", "90", os.path.join(out_dir, f"{name}_normal.webp")])
    orm = os.path.join(out_dir, f"{name}_orm.webp")
    if arm:
        ffmpeg(["-i", arm, "-c:v", "libwebp", "-quality", "86", orm])
    else:
        # no packed map: build one from the separate maps (white AO and black metal where missing)
        rough, ao, metal = fetch("Rough"), fetch("AO"), fetch("Metal")
        if not rough:
            raise SystemExit(f"{asset}: no roughness map at {res}")
        inputs = ["-i", ao or rough, "-i", rough, "-i", metal or rough]
        r = "[0:v]format=gray[r]" if ao else "[0:v]format=gray,lutyuv=y=255[r]"
        b = "[2:v]format=gray[b]" if metal else "[2:v]format=gray,lutyuv=y=0[b]"
        ffmpeg([*inputs, "-filter_complex", f"{r};[1:v]format=gray[g];{b};[g][b][r]mergeplanes=0x001020:gbrp", "-c:v", "libwebp", "-quality", "86", orm])
    entry = {"asset": asset, "metres": metres}
    if "tile" in spec:
        entry["uvScale"] = round(float(spec["tile"]) / metres, 4)
    size = sum(os.path.getsize(os.path.join(out_dir, f"{name}_{k}.webp")) for k in ("color", "normal", "orm"))
    print(f"{name:12} {asset:28} {metres:5.2f} m  {size / 1024:7.0f} KB")
    return entry


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    manifest_path = os.path.abspath(sys.argv[1])
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    manifest = json.load(open(manifest_path))
    out_dir = os.path.normpath(os.path.join(os.path.dirname(manifest_path), manifest["out"]))
    os.makedirs(out_dir, exist_ok=True)
    scans_path = os.path.join(out_dir, "scans.json")
    scans = json.load(open(scans_path)) if os.path.exists(scans_path) else {}
    for name, spec in manifest["sets"].items():
        if only and name not in only:
            continue
        scans[name] = build_set(name, spec, out_dir)
    scans = {k: scans[k] for k in manifest["sets"] if k in scans}
    with open(scans_path, "w") as f:
        json.dump(scans, f, indent=1)
        f.write("\n")
    total = sum(os.path.getsize(os.path.join(out_dir, n)) for n in os.listdir(out_dir))
    print(f"{out_dir}: {total / 1048576:.1f} MB")


if __name__ == "__main__":
    main()
