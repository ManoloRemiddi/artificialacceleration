#!/usr/bin/env python3
"""
Turn the raw API snapshot into the page dataset.

  data/snapshots/raw.json  (or data/baseline.json)  ->  data/releases.json

- collapses effort variants to the strongest scoring one per release
- computes the gap (days) since that lab's previous release
- flags releases that count as "notable" for the timeline lanes
"""
import json, pathlib, re, sys
from datetime import date

R = pathlib.Path(__file__).resolve().parent.parent
LABS = json.loads((R / "build" / "labs.json").read_text())

def pick_source():
    p = R / "data" / "baseline.json"
    if not p.exists():
        sys.exit("no baseline found — run pipeline/fetch.py first")
    return p

EFFORT = re.compile(r"\s*\((?=[^()]*(?:effort|fallback|reasoning|default|preview|thinking|low|medium|high|xhigh|max|minimal|persistent))[^()]*\)\s*$", re.I)
def base(n):
    n = (n or "").strip()
    for _ in range(3):
        n2 = EFFORT.sub("", n).strip()
        if n2 == n or not n2: break
        n = n2
    return n

# The hand-written "notable" lists in labs.json were compiled on this date. Releases
# after it are judged by rule instead, so a new flagship reaches the timeline without
# anyone editing JSON: it must score within AUTO_MARGIN index points of that lab's best
# release so far, and not be named like a variant (Codex, mini, Flash-Lite, 27B, ...).
# A lab's optional "not_notable" list vetoes the rule for a specific release.
CURATED_THROUGH = "2026-09-24"
AUTO_MARGIN = 3.0
VARIANT = re.compile(r"\b(?:codex|mini|nano|lite|fast|turbo|preview|vision|code|omni|instruct|"
                     r"\d+(?:\.\d+)?[bt]|a\d+b)\b", re.I)

def norm(name):
    """'Qwen3.8 Max (0902)' and 'Qwen3.8 Max 0902' are the same release."""
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())

def is_open(L, name):
    """Open weights or not. The API does not say, so this is our call, by rule per lab
    (labs.json "weights"): a default, then name patterns that flip it."""
    w = L.get("weights", {})
    if w.get("open_if") and re.search(w["open_if"], name or ""):
        return True
    if w.get("closed_if") and re.search(w["closed_if"], name or ""):
        return False
    return bool(w.get("default"))

def blended(r):
    """Price per 1M tokens at a 3:1 input:output mix. The API reports 0 for unpriced
    models (not yet on an API, or free previews), which must not read as 'free'."""
    pi, po = r.get("price_in") or 0, r.get("price_out") or 0
    return round((3 * pi + po) / 4, 4) if (pi > 0 or po > 0) else None

ARCHIVE = R / "data" / "score_archive.json"

def akey(r):
    return f'{r["lab"]}|{norm(r["release"])}|{r.get("date")}'

def score_versions(out, version):
    """Attach every measured score to its row, by index version, and archive today's.

    Artificial Analysis re-bases the Intelligence Index now and then (v4.3 to v5.0 on 27 Oct 2026)
    and stops publishing scores for superseded models. Versions are not comparable: the same
    model moved by anything from 3 to 26 points. So scores are kept per version and never
    converted: r["ii"] is the current version, r["ii_old"] the long v4.3 history."""
    arc = json.loads(ARCHIVE.read_text()) if ARCHIVE.exists() else {"history_version": None, "versions": {}}
    ver = f"{version:g}" if version else None
    if ver:
        v = arc["versions"].setdefault(ver, {"label": f"v{ver}", "scores": {}})
        for r in out:
            if r.get("ii") is not None:
                v["scores"][f'{r["lab"]}|{r["release"]}|{r.get("date")}'] = r["ii"]
                v["last"] = date.today().isoformat()
        ARCHIVE.write_text(json.dumps(arc, indent=0, ensure_ascii=False, sort_keys=True))
    look = {}
    for name, v in arc["versions"].items():
        look[name] = {}
        for k, s in v["scores"].items():
            lab, rel, d = k.rsplit("|", 2) if k.count("|") > 2 else k.split("|")
            look[name][f"{lab}|{norm(rel)}|{d}"] = s
    for r in out:
        r["scores"] = {name: tab[akey(r)] for name, tab in look.items() if akey(r) in tab}
        if r.get("ii") is None and ver in r["scores"]:
            r["ii"] = r["scores"][ver]              # superseded since, but scored on this version
        r["ii_old"] = r["scores"].get(arc.get("history_version"))
    hist = arc["versions"].get(arc.get("history_version") or "", {})
    return {"version": ver, "label": f"v{ver}" if ver else None,
            "old_version": arc.get("history_version"), "old_label": hist.get("label"), "old_last": hist.get("last")}

def mark_notable(out):
    """Set r["notable"] on rows sorted by date: curated names first, then the rule.
    The rule compares a release with the lab's best so far on the newest index version
    that scored it, never across versions."""
    listed = {L["id"]: {norm(n) for n in L.get("notable", [])} for L in LABS}
    vetoed = {L["id"]: {norm(n) for n in L.get("not_notable", [])} for L in LABS}
    best = {}
    for r in out:
        lab, key = r["lab"], norm(r["release"])
        vs = r.get("scores") or {}
        ver = max(vs, key=lambda v: [int(x) for x in v.split(".")]) if vs else None
        ii = vs.get(ver)
        top = best.setdefault(lab, {})
        if key in listed[lab]:
            r["notable"] = True
        elif (r.get("date") or "") > CURATED_THROUGH and key not in vetoed[lab]:
            r["notable"] = (ii is not None and ii >= top.get(ver, ii) - AUTO_MARGIN
                            and not VARIANT.search(r["release"]))
        else:
            r["notable"] = False
        for v, s in vs.items():
            top[v] = max(top.get(v, s), s)

def main():
    src = pick_source()
    raw = json.loads(src.read_text())
    rows = raw.get("rows", raw if isinstance(raw, list) else [])

    by_lab = {L["aa_names"][0]: L for L in LABS}
    alias = {}
    for L in LABS:
        for n in L["aa_names"]:
            alias[n.lower()] = L

    best = {}
    for r in rows:
        L = alias.get(str(r.get("creator", "")).lower())
        if not L:
            continue
        r = dict(r)
        r["variant"] = r.get("release")
        r["release"] = base(r.get("release"))
        r["lab"] = L["id"]
        r["region"] = L.get("region")
        r["open"] = is_open(L, r["release"])
        r["price"] = blended(r)
        if not r.get("tps"):
            r["tps"] = None
        k = (L["id"], r["release"], r.get("date"))
        cur = best.get(k)
        if cur is None or (r.get("ii") or -1) > (cur.get("ii") or -1):
            best[k] = r

    out = sorted(best.values(), key=lambda r: (r.get("date") or "", r["lab"]))
    # a lab that disappears is a renamed creator, not a lab that closed ("Z AI" became "Z.ai")
    dest = R / "data" / "releases.json"
    had = {r["lab"] for r in json.loads(dest.read_text())["rows"]} if dest.exists() else set()
    lost = had - {r["lab"] for r in out}
    if lost:
        sys.exit(f"no releases left for {', '.join(sorted(lost))}: check aa_names in labs.json against the API's creator names")
    index = score_versions(out, raw.get("index_version"))
    mark_notable(out)
    # gap since the same lab's previous release
    prev = {}
    for r in out:
        lab = r["lab"]
        d = r.get("date")
        if d and lab in prev:
            r["gap"] = (date.fromisoformat(d) - date.fromisoformat(prev[lab])).days
        else:
            r["gap"] = None
        if d:
            prev[lab] = d

    payload = {
        "generated_utc": raw.get("fetched_utc"),
        "source": raw.get("source", "api"),
        "index": index,
        "row_count": len(out),
        "rows": out,
    }
    (R / "data" / "releases.json").write_text(json.dumps(payload, indent=1))
    notab = [r for r in out if r["notable"]]
    scored = [r for r in out if r.get("ii") is not None]
    print(f"releases={len(out)} notable={len(notab)} scored={len(scored)}")
    labs = sorted({r['lab'] for r in out})
    print("labs:", ", ".join(labs))

if __name__ == "__main__":
    main()
