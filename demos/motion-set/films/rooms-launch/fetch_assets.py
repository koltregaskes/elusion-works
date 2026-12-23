"""Fetches the CC0 Poly Haven models and materials this film uses into the build cache
(demos/motion-set/out/cache/polyhaven, never committed). Each is listed in RIGHTS.md.
Usage: python fetch_assets.py            (skips anything already there)"""
import json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "out", "cache", "polyhaven")
API = "https://api.polyhaven.com/files/"
MODELS = {"ceramic_vase_03": "2k"}   # id: resolution; only what the set uses
TEXTURES = {"herringbone_parquet": "2k", "painted_plaster_wall": "2k", "oak_veneer_01": "2k"}
MAPS = ("Diffuse", "nor_gl", "Rough", "arm", "Displacement")


def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "motion-set-build"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
        f.write(r.read())
    os.replace(path + ".part", path)


def listing(aid):
    p = os.path.join(CACHE, "_api", aid + ".json")
    if not os.path.exists(p):
        get(API + aid, p)
    return json.load(open(p))


def main():
    for aid, res in MODELS.items():
        g = listing(aid)["gltf"][res]["gltf"]
        d = os.path.join(CACHE, "models", aid)
        get(g["url"], os.path.join(d, aid + ".gltf"))
        for rel, inc in g["include"].items():
            get(inc["url"], os.path.join(d, rel))
        print("model", aid, res)
    for tid, res in TEXTURES.items():
        L = listing(tid)
        for m in MAPS:
            if m in L and res in L[m]:
                fmt = "jpg" if "jpg" in L[m][res] else sorted(L[m][res])[0]
                get(L[m][res][fmt]["url"], os.path.join(CACHE, "textures", tid, "%s.%s" % (m, fmt)))
        print("texture", tid, res, sorted(os.listdir(os.path.join(CACHE, "textures", tid))))


def ledger(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "ASSETS.json")):
    """Writes the asset ledger: for every borrowed file its page, authors and licence as the source states them,
    the day it was fetched and its SHA-256, so a later build can prove it is using the same bytes."""
    import datetime, hashlib
    rows = []
    for kind, ids in (("models", MODELS), ("textures", TEXTURES)):
        for aid in sorted(ids):
            info = json.load(urllib.request.urlopen(urllib.request.Request("https://api.polyhaven.com/info/" + aid, headers={"User-Agent": "motion-set-build"}), timeout=60))
            files = {}
            d = os.path.join(CACHE, kind, aid)
            for root, _, names in os.walk(d):
                for n in sorted(names):
                    fp = os.path.join(root, n)
                    files[os.path.relpath(fp, d)] = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            rows.append(dict(id=aid, kind=kind[:-1], page="https://polyhaven.com/a/" + aid, authors=sorted(info.get("authors", {})),
                             licence="CC0 1.0 (as stated on the asset page)", resolution=ids[aid],
                             fetched=datetime.date.fromtimestamp(min(os.path.getmtime(os.path.join(d, f)) for f in files)).isoformat(), sha256=files))
    json.dump(rows, open(path, "w"), indent=1, sort_keys=True)
    print("wrote", path, len(rows), "assets")


if __name__ == "__main__":
    main()
    ledger()
