#!/usr/bin/env python3
"""Truth test. Fails on any difference between what the film shows and the data.

    python tests/test_truth.py

1. The fixture is rebuilt from the recorded source files and compared byte for byte (needs the
   source files in the cache or the network; skipped, loudly, only if neither is available).
2. The chart's values are recomputed from the fixture independently of the scene code and compared
   with the values the scene will draw, the bar lengths and the legend names.
3. The cumulative counts the clock shows are recomputed and compared.
"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (" " + str(detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


r = subprocess.run([sys.executable, os.path.join(HERE, "data", "build_fixture.py"), "--check"], capture_output=True, text=True)
if r.returncode == 0:
    check("fixture rebuilds identically from the recorded source files", True)
elif "FIXTURE DIFFERS" in r.stdout:
    check("fixture rebuilds identically from the recorded source files", False, r.stdout)
else:
    print("SKIPPED: could not reach or read the source files:", (r.stderr or r.stdout).strip().splitlines()[-1:])
    fails.append("fixture rebuild could not run")

fx = json.load(open(os.path.join(HERE, "data", "fixture.json")))
links = fx["links"]
check("eight story lines, sorted by count", len(links) == 8 and [l["n"] for l in links] == sorted((l["n"] for l in links), reverse=True))
check("each count is the sum of its quarter-hours", all(sum(l["by_step"]) == l["n"] for l in links))
check("meta totals agree", fx["meta"]["top_links_events"] == sum(l["n"] for l in links)
      and fx["meta"]["other_links_events"] == fx["meta"]["cross_border"] - sum(l["n"] for l in links)
      and fx["meta"]["events"] == sum(fx["steps"]) and fx["meta"]["located"] == sum(c[2] for c in fx["cells"])
      and all(sum(n for _, n in c[3]) == c[2] for c in fx["cells"]))
import scene, review_atlas
for i, l in enumerate(links):
    bar = scene.bar_px(i)
    check("bar %s is count x scale" % l["id"], abs((bar[-1, 0] - bar[0, 0]) - l["n"] * scene.CHART_PX) < 1e-6 and abs(bar[0, 0] - scene.CHART_X0) < 1e-9)
    check("line width %s is in proportion to its count" % l["id"], abs(scene.link_width(i) / scene.link_width(0) - l["n"] / links[0]["n"]) < 1e-9)
    a, b = sorted((fx["countries"][l["a"]]["name"], fx["countries"][l["b"]]["name"]))
    check("legend name %s" % l["id"], scene.NAMES[l["id"]] == "%s \u00b7 %s" % (a, b))
check("axis reaches past the largest value", max(scene.TICKS) * scene.CHART_PX <= 1920 and links[0]["n"] * scene.CHART_PX + scene.CHART_X0 < 1920 - 120)
cum = [0]
for s in range(96):
    cum.append(cum[-1] + sum(n for c in fx["cells"] for st, n in c[3] if st == s))
check("clock counts are the running total of located events", [int(v) for v in scene.LOCATED_CUM] == cum)
col = review_atlas.colour_checks()
check("hues: at most eight, one per link", col["hues"] == len(links) <= 8)
check("axis reaches the largest value", max(scene.TICKS) >= links[0]["n"])
# the end card's sentence, recounted here by a different route
f1, f2 = scene.finding()
import re
named = [c for c in fx["countries"] if re.search(r"\b%s\b" % re.escape(fx["countries"][c]["name"]), f2)]
hit = sum(1 for l in links if l["a"] in named or l["b"] in named)
check("finding names three countries", len(named) == 3)
check("finding count matches the links", f1.split()[0].lower() == scene.WORDS[hit] and scene.WORDS[len(links)] in f1)
check("the share in words matches the counts", scene.share_words() == ", about a quarter" and abs(fx["meta"]["top_links_events"] / fx["meta"]["cross_border"] - 0.25) < 0.025)
sys.exit(1 if fails else 0)
