#!/usr/bin/env python3
"""Build the film's data fixture from one day of the GDELT 2.0 Event Database.

    python build_fixture.py            # fetch what is missing into the cache, write fixture.json and sources.json
    python build_fixture.py --check    # rebuild in memory and fail if it differs from the committed fixture

Every mark and number in the film is computed from fixture.json. Nothing in it is typed by hand:
the day, the definitions and the reduction rules below are the whole recipe.

What the data is: GDELT codes events by machine from news reports published around the world.
It is not verified journalism; one real event can be coded several times, and coverage is uneven
between languages and countries. The film says so on screen.

Rules of the reduction
  day          one UTC day; the 96 fifteen-minute export files stamped with that day
  event        a row whose SQLDATE (the day the event is said to have happened) is that same day
  located      an event whose ActionGeo is a city or landmark (ActionGeo_Type 3 or 4), so that events
               GDELT could only place at the centre of a country or state do not pile up there
  cell         located events binned to one-degree cells; a cell is drawn at the mean position of its events
  link         an event with two actors from two different countries (CAMEO country codes that are also
               ISO 3166-1 alpha-3 codes in Natural Earth); the pair is unordered
  anchor       where a country's end of a link is drawn: its capital in Natural Earth (the most populous
               one where several are listed). A country with no capital in that list is placed at the
               city or landmark most often coded as the location of its actors on the day.
"""
import collections, datetime, hashlib, io, json, os, sys, urllib.request, zipfile

DAY = "20261222"
RETRIEVED = "2026-12-23"
BASE = "https://storage.googleapis.com/data.gdeltproject.org/gdeltv2/"
NE_TAG = "v5.1.2"
NE_BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/%s/geojson/" % NE_TAG
NE_FILES = ["ne_50m_coastline", "ne_50m_land", "ne_50m_lakes", "ne_110m_admin_0_countries", "ne_110m_populated_places", "ne_110m_admin_0_boundary_lines_land",
            # finer geometry, used only for the enlarged map of the eastern Mediterranean to Tehran
            "ne_10m_coastline", "ne_10m_land", "ne_10m_lakes", "ne_10m_admin_0_boundary_lines_land"]
TOP_LINKS = 8
CONTEXT_LINKS = 60          # the next busiest links, drawn as thin grey lines and counted in "other"
TOP_PLACES = 14

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CACHE = os.environ.get("ATLAS_CACHE", os.path.join(SET, "out", "cache"))

SHORT = {"United States of America": "United States"}


def fetch(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def file_names():
    return ["%s%02d%02d00.export.CSV.zip" % (DAY, s // 4, (s % 4) * 15) for s in range(96)]


def natural_earth():
    for n in NE_FILES:
        fetch(NE_BASE + n + ".geojson", os.path.join(CACHE, "ne", n + ".geojson"))
    names = {}
    for f in json.load(open(os.path.join(CACHE, "ne", "ne_110m_admin_0_countries.geojson")))["features"]:
        p = f["properties"]
        code = p["ISO_A3_EH"] if p.get("ISO_A3_EH", "-99") != "-99" else p["ADM0_A3"]
        names[code] = SHORT.get(p["NAME"], p["NAME"])
    caps = {}
    for f in json.load(open(os.path.join(CACHE, "ne", "ne_110m_populated_places.geojson")))["features"]:
        p = f["properties"]
        if p["FEATURECLA"] == "Admin-0 capital":
            cur = caps.get(p["ADM0_A3"])
            if cur is None or (p["POP_MAX"], p["NAME"]) > (cur[3], cur[0]):
                caps[p["ADM0_A3"]] = (p["NAME"].replace(",  D.C.", ""), round(p["LONGITUDE"], 4), round(p["LATITUDE"], 4), p["POP_MAX"])
    return names, caps


def build():
    names, caps = natural_earth()
    files = []
    steps = [0] * 96
    rows = events = located = cross = 0
    pair_n = collections.Counter()
    pair_steps = collections.defaultdict(lambda: [0] * 96)
    cell_n = collections.Counter(); cell_lon = collections.Counter(); cell_lat = collections.Counter()
    cell_steps = collections.defaultdict(collections.Counter)
    place_n = collections.Counter(); place_info = {}
    anchor_n = collections.defaultdict(collections.Counter); feat = {}
    for s, name in enumerate(file_names()):
        path = os.path.join(CACHE, "gdelt", name)
        fetch(BASE + name, path)
        raw = open(path, "rb").read()
        files.append(dict(file=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        z = zipfile.ZipFile(io.BytesIO(raw))
        for line in io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="replace"):
            r = line.rstrip("\n").split("\t")
            if len(r) != 61:
                raise SystemExit("unexpected row width %d in %s" % (len(r), name))
            rows += 1
            if r[1] != DAY:
                continue
            events += 1
            steps[s] += 1
            a, b = r[7], r[17]
            for code, typ, full, lat, lon, fid in ((a, r[35], r[36], r[40], r[41], r[42]), (b, r[43], r[44], r[48], r[49], r[50])):
                if code in names and typ in ("3", "4") and lat and lon and fid:
                    anchor_n[code][fid] += 1
                    feat[fid] = (full, float(lon), float(lat))
            if a in names and b in names and a != b:
                k = tuple(sorted((a, b)))
                cross += 1
                pair_n[k] += 1
                pair_steps[k][s] += 1
            if r[51] in ("3", "4") and r[56] and r[57]:
                lat, lon = float(r[56]), float(r[57])
                located += 1
                c = (int((lon + 180) // 1), int((lat + 90) // 1))
                cell_n[c] += 1; cell_lon[c] += lon; cell_lat[c] += lat
                cell_steps[c][s] += 1
                place_n[r[58]] += 1
                place_info[r[58]] = (r[52], lon, lat)

    ranked = sorted(pair_n.items(), key=lambda kv: (-kv[1], kv[0]))

    def anchor(code):
        if code in caps:
            return dict(code=code, name=names[code], place=caps[code][0], lon=caps[code][1], lat=caps[code][2], rule="capital")
        fid, n = sorted(anchor_n[code].items(), key=lambda kv: (-kv[1], kv[0]))[0]
        full, lon, lat = feat[fid]
        return dict(code=code, name=names[code], place=full.split(",")[0], lon=round(lon, 4), lat=round(lat, 4), rule="most coded place", place_mentions=n)

    drawn = [k for k, _ in ranked[:TOP_LINKS + CONTEXT_LINKS] if all(c in caps or anchor_n[c] for c in k)]
    countries = {c: anchor(c) for c in sorted({c for k in drawn for c in k})}
    links = []
    for k, n in ranked[:TOP_LINKS]:
        links.append(dict(id="%s-%s" % k, a=k[0], b=k[1], n=n, by_step=pair_steps[k]))
    top_total = sum(l["n"] for l in links)
    context = [[k[0], k[1], pair_n[k]] for k in drawn[TOP_LINKS:]]
    cells = []
    for c, n in sorted(cell_n.items()):
        cells.append([round(cell_lon[c] / n, 3), round(cell_lat[c] / n, 3), n, sorted(cell_steps[c].items())])
    places = []
    for fid, n in sorted(place_n.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_PLACES]:
        full, lon, lat = place_info[fid]
        places.append(dict(name=full.split(",")[0], full=full, lon=round(lon, 4), lat=round(lat, 4), n=n))
    d = datetime.date(int(DAY[:4]), int(DAY[4:6]), int(DAY[6:]))
    fixture = dict(
        meta=dict(
            source="The GDELT Project, GDELT 2.0 Event Database", source_where="address in RIGHTS.md",
            day=d.isoformat(), day_long="%s %d %s %d" % (d.strftime("%A"), d.day, d.strftime("%B"), d.year),
            retrieved=RETRIEVED, files=len(files), rows_in_files=rows, events=events, located=located,
            located_cells=len(cells), cross_border=cross, cross_border_pairs=len(pair_n),
            top_links=TOP_LINKS, top_links_events=top_total, other_links_events=cross - top_total,
            other_links_pairs=len(pair_n) - TOP_LINKS, natural_earth=NE_TAG,
            what="Events coded by machine from news reports. Not verified journalism.",
        ),
        steps=steps, links=links, context_links=context, countries=countries, places=places, cells=cells,
    )
    sources = dict(day=DAY, retrieved=RETRIEVED, where="download addresses: BASE and NE_BASE in build_fixture.py, and RIGHTS.md", files=files,
                   natural_earth=dict(tag=NE_TAG, files=[n + ".geojson" for n in NE_FILES]))
    return fixture, sources


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


if __name__ == "__main__":
    fx, src = build()
    if "--check" in sys.argv:
        ok = dump(fx) == open(os.path.join(HERE, "fixture.json")).read() and \
            [f["sha256"] for f in src["files"]] == [f["sha256"] for f in json.load(open(os.path.join(HERE, "sources.json")))["files"]]
        print("fixture matches the recorded source files" if ok else "FIXTURE DIFFERS from a rebuild")
        sys.exit(0 if ok else 1)
    open(os.path.join(HERE, "fixture.json"), "w").write(dump(fx))
    open(os.path.join(HERE, "sources.json"), "w").write(json.dumps(src, indent=1) + "\n")
    m = fx["meta"]
    print(json.dumps(m, indent=1))
    for l in fx["links"]:
        print(l["id"], l["n"], fx["countries"][l["a"]]["place"], "-", fx["countries"][l["b"]]["place"])
    print("places", [(p["name"], p["n"]) for p in fx["places"]])
    print("cells", len(fx["cells"]), "bytes", len(dump(fx)))
