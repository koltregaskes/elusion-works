"""Fetches the CC0 Poly Haven models and materials this film uses into the build cache
(demos/motion-set/out/cache/polyhaven, never committed). Each is listed in RIGHTS.md.
Usage: python fetch_assets.py            (skips anything already there)"""
import json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "out", "cache", "polyhaven")
API = "https://api.polyhaven.com/files/"
MODELS = {  # id: resolution
    "mid_century_lounge_chair": "2k", "modern_wooden_cabinet": "2k", "side_table_01": "2k",
    "book_encyclopedia_set_01": "2k", "ceramic_vase_03": "2k",
    "potted_plant_02": "2k", "office_notepads": "1k", "round_spectacles": "1k", "brass_vase_01": "2k",
}
TEXTURES = {"herringbone_parquet": "2k", "painted_plaster_wall": "2k", "rough_linen": "2k", "wool_boucle": "2k",
            "oak_veneer_01": "2k"}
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


if __name__ == "__main__":
    main()
