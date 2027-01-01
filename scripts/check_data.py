#!/usr/bin/env python3
"""
The gate before publishing a weekly update, and the list of what is due. No network, no keys.

  python3 scripts/check_data.py --worklist   what this week's research should cover
  python3 scripts/check_data.py              check the edited files; exit 1 means DO NOT PUBLISH

The check compares the working files with the last commit (HEAD): entries that were already
there are taken as they are, anything added or changed must meet the rules in
ops/WEEKLY-UPDATE.md. ERROR = must be fixed. WARN = look again, and explain it in the report.
"""
import json, locale, pathlib, re, subprocess, sys
from datetime import date, timedelta

if not sys.flags.utf8_mode and locale.getpreferredencoding(False).lower().replace("-", "") != "utf8":
    # Windows: without this, Python reads and writes the euro and pound signs wrongly
    sys.exit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv]))

R = pathlib.Path(__file__).resolve().parent.parent
TODAY = date.today()
LABS = {"openai", "anthropic", "google", "xai", "meta", "deepseek", "qwen", "kimi", "glm"}
VOCAB = {
    "category": {"cli-agent", "ide-extension", "ide", "general-agent", "local-ai-app", "editor-host", "cloud-agent", "not-a-harness"},
    "source": {"open-source", "source-available", "open-core", "proprietary"},
    "models": {"any", "own", "own-plus", "curated", None},
    "telemetry": {"none", "opt-in", "on, opt-out", "on, cannot disable", None},
    "local_models": {True, False, None},
}
INTERFACES = {"cli", "tui", "ide-extension", "ide", "desktop", "web", "api", "chat-apps", "mobile"}
errors, warns = [], []
err, warn = errors.append, warns.append


def now(path):
    try:
        return json.loads((R / path).read_text())
    except ValueError as e:
        err(f"{path} is not valid JSON: {e}")


def head(path):
    r = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=R, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def is_date(s, month_ok=False):
    try:
        date.fromisoformat(s if len(s) > 7 or not month_ok else s + "-01")
        return True
    except (ValueError, TypeError):
        return False


def is_url(s):
    return isinstance(s, str) and s.startswith("https://") and " " not in s


def age(iso):
    return (TODAY - date.fromisoformat(iso)).days


def last_verified(p, region):
    ok = [x for x in p["prices"] if x["region"] == region and x.get("stock") == "in"]
    return max(ok, key=lambda x: x["date"]) if ok else None


# ------------------------------------------------------------------ hardware

def hardware():
    h, old = now("build/hardware.json"), head("build/hardware.json")
    if not h or not old:
        return
    was = {p["id"]: p for p in old["products"]}
    ids = [p["id"] for p in h["products"]]
    if len(ids) != len(set(ids)):
        err("hardware: duplicate product ids")
    for gone in set(was) - set(ids):
        err(f"hardware: product {gone} was removed; mark it status \"discontinued\" instead")
    for p in h["products"]:
        o = was.get(p["id"])
        for k in ("id", "name", "vendor", "segment", "mem_gb", "launch", "prices"):
            if p.get(k) in (None, "", []):
                err(f"hardware {p['id']}: missing {k}")
        before = [json.dumps(x, sort_keys=True) for x in (o or {}).get("prices", [])]
        after = [json.dumps(x, sort_keys=True) for x in p["prices"]]
        for x in (json.loads(b) for b in before if b not in after):
            if age(x["date"] if len(x["date"]) > 7 else x["date"] + "-01") > 1:
                err(f"hardware {p['id']} {x['region']}: the {x['date']} price was changed or deleted; history is append-only")
        for x in (json.loads(a) for a in after if a not in before):
            w = f"hardware {p['id']} {x.get('region')} {x.get('amount')}"
            reg = h["regions"].get(x.get("region"))
            if not reg:
                err(f"{w}: unknown region")
                continue
            if x.get("currency") != reg["currency"]:
                err(f"{w}: currency must be {reg['currency']}")
            if x.get("tax") != ("excl" if x["region"] == "US" else "incl"):
                err(f"{w}: tax must be {'excl' if x['region'] == 'US' else 'incl'}")
            if not isinstance(x.get("amount"), (int, float)) or x["amount"] <= 0:
                err(f"{w}: amount must be a positive number")
            if not is_date(x.get("date"), True) or (is_date(x["date"]) and age(x["date"]) < 0):
                err(f"{w}: bad or future date {x.get('date')}")
            if not is_url(x.get("src")):
                err(f"{w}: needs an https source")
            if x.get("stock") == "in":
                if not x.get("quote"):
                    err(f"{w}: a buy-now price needs the quote from the page (let verify_offers.py write it)")
                prev = [q for q in (o or {}).get("prices", []) if q["region"] == x["region"] and q.get("stock") == "in"]
                if prev:
                    q = max(prev, key=lambda q: q["date"])
                    move = x["amount"] / q["amount"] - 1
                    if abs(move) > 0.30:
                        warn(f"{w}: {move:+.0%} against {q['date']}; make sure it is the same product and edition")
            elif not (o is None and "launch" in (x.get("basis") or "")):
                err(f"{w}: no stock=\"in\". Only verified buy-now prices may be added (a NEW product may also have its launch price)")
        for r, u in p.get("unavailable", {}).items():
            if (o or {}).get("unavailable", {}).get(r) == u:
                continue
            if r not in h["regions"] or not is_date(u.get("date")) or u.get("kind") not in ("out", "unverifiable") or not u.get("note"):
                err(f"hardware {p['id']} {r}: an unavailable entry needs date, kind (out|unverifiable) and note")
            elif len(u["note"]) > 140 or re.search(r"not verified|403|https?://|:.*:.*:", u["note"], re.I):
                warn(f"hardware {p['id']} {r}: the note is shown to readers; make it one short plain sentence: {u['note'][:80]!r}")
    olda = {a["id"]: a for a in old["accelerators"]}
    for gone in set(olda) - {a["id"] for a in h["accelerators"]}:
        err(f"hardware: accelerator {gone} was removed")
    for a in h["accelerators"]:
        if olda.get(a["id"]) == a:
            continue
        for k in ("id", "name", "vendor", "country", "segment", "notes"):
            if not a.get(k):
                err(f"accelerator {a.get('id')}: missing {k}")
        for b in a.get("buy", []):
            if b not in olda.get(a["id"], {}).get("buy", []) and not (b.get("low") and b.get("currency") and is_url(b.get("src")) and is_date(b.get("date"), True)):
                err(f"accelerator {a['id']}: a purchase estimate needs date, low, currency and an https src")
        for b in olda.get(a["id"], {}).get("buy", []):
            if b not in a.get("buy", []):
                err(f"accelerator {a['id']}: a past estimate was changed or deleted; history is append-only")


# ------------------------------------------------------------------ harnesses

def harnesses():
    d, old = now("build/harnesses.json"), head("build/harnesses.json")
    if not d or not old:
        return
    was = {h["id"]: h for h in old["harnesses"]}
    ids = [h["id"] for h in d["harnesses"]]
    if len(ids) != len(set(ids)):
        err("harnesses: duplicate ids")
    for gone in set(was) - set(ids):
        err(f"harness {gone} was removed; set status \"discontinued\" (or \"archived\") instead")
    for h in d["harnesses"]:
        o = was.get(h["id"])
        if o == h:
            continue
        w, f, of = f"harness {h['id']}", h.get("facts") or {}, (o or {}).get("facts") or {}
        for k in ("id", "name", "vendor", "launch", "pricing", "kind", "notes", "status"):
            if not h.get(k):
                err(f"{w}: missing {k}")
        if h.get("kind") not in ("coding", "general"):
            err(f"{w}: kind must be coding or general")
        if h.get("status") not in ("active", "archived", "discontinued"):
            err(f"{w}: status must be active, archived or discontinued (put renamed:/acquired: in facts.status)")
        if not is_date(h.get("launch"), True):
            err(f"{w}: launch must be YYYY-MM-DD or YYYY-MM")
        for k, ok in VOCAB.items():
            if f.get(k) not in ok:
                err(f"{w}: facts.{k} = {f.get(k)!r} is not one of {sorted(map(str, ok))}")
        if set(f.get("interfaces") or []) - INTERFACES or not f.get("interfaces"):
            err(f"{w}: facts.interfaces must be a list from {sorted(INTERFACES)}")
        for k in ("license", "source", "models", "telemetry", "local_models", "pricing", "category"):
            changed = f.get(k) != of.get(k)
            if changed and f.get(k) is not None and not is_url((f.get("sources") or {}).get(k)) and k != "category":
                err(f"{w}: facts.{k} was set without a source link in facts.sources.{k}")
        if h.get("pricing") != f.get("pricing"):
            err(f"{w}: pricing and facts.pricing must be the same text")
        if not is_date(f.get("checked")) or age(f["checked"]) < 0:
            err(f"{w}: facts.checked must be a past date")
        if len(h.get("notes", "")) > 420:
            warn(f"{w}: notes are long ({len(h['notes'])} characters); one or two sentences")


# ------------------------------------------------------------------ statements, models

def rest():
    s, old = now("build/statements.json"), head("build/statements.json") or []
    if s is not None:
        for x in s:
            if set(x) != {"d", "lab", "short", "text", "src"} or not all(x.values()):
                err(f"statement {x.get('d')}: needs exactly d, lab, short, text, src")
            elif x["lab"] not in LABS or not is_date(x["d"]) or age(x["d"]) < 0:
                err(f"statement {x['d']}: bad lab or date")
        if [x["d"] for x in s] != sorted(x["d"] for x in s):
            err("statements must be in date order")
        for x in old:
            if x not in s:
                warn(f"statement of {x['d']} ({x['lab']}) was changed or removed: say why in the report")
    for p in ("build/price_sources.json", "build/harness_watch_ignore.json", "build/labs.json", "build/notes.json"):
        now(p)
    rel = now("data/releases.json")
    if rel:
        labs = {r["lab"] for r in rel["rows"]}
        if labs != LABS:
            err(f"releases: labs missing from the model data: {sorted(LABS - labs)}")
        if age(rel["generated_utc"][:10]) > 1:
            warn(f"model data is {age(rel['generated_utc'][:10])} days old: the daily job is not refreshing it")
    st, gw = now("data/harness_stats.json"), now("data/gpu_world.json")
    if st and age(st["fetched"]) > 2:
        warn(f"harness statistics are {age(st['fetched'])} days old")
    if gw:
        for c in gw["countries"]:
            d = max((o[c]["date"] for o in gw["latest"].values() if c in o), default=None)
            if not d or age(d) > 2:
                warn(f"card prices for {c} ({gw['shops'][c]}) were last read {d}: the shop may refuse the daily job")
    touched = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "data"], cwd=R, capture_output=True, text=True).stdout.split()
    if touched:
        warn(f"files under data/ differ from HEAD ({', '.join(touched)}): only the fetch scripts may write there, never by hand")


def worklist():
    h = now("build/hardware.json")
    daily = {("rtx-5090", r) for r in ("EU", "UK", "JP")} | {("rtx-5080", r) for r in ("EU", "UK", "JP")} | \
            {("rtx-5070-ti", r) for r in ("EU", "UK", "JP")} | {("amd-rx-9070-xt", r) for r in ("EU", "UK", "JP")}
    print(f"WORK LIST, {TODAY}\n\n0. FIRST, is the automatic part healthy? This script cannot see it. Run both, and read the answers:\n")
    print("   gh run list --workflow update-tracker --limit 8      the latest runs must be 'success'")
    print("   gh issue list --state open                           there must be no 'Refresh job failing'")
    print("   If not: section 11 of the guide comes before everything below.\n")
    print(f"1. Buy-now prices to research (last verified more than 6 days ago; China is not on the list, see the guide):\n")
    for p in h["products"]:
        if p.get("status") == "discontinued" or p["vendor"] == "Apple" or p["id"] in ("lisuan-7g100", "mtt-s80"):
            continue
        need = []
        for r in ("US", "EU", "UK", "JP"):
            v, u = last_verified(p, r), p.get("unavailable", {}).get(r)
            if p["id"].startswith("framework") and r == "JP":
                continue                                   # Framework has no Japan store
            if (p["id"], r) in daily or (v and age(v["date"]) <= 6) or (u and age(u["date"]) <= 6):
                continue
            need.append(f"{r} ({v['amount']:g} {v['currency']} on {v['date']}" + ")" if v else f"{r} (never verified)")
        if need:
            print(f"   {p['id']:28} {p['name'][:58]:58} {', '.join(need)}")
    d = now("build/harnesses.json")["harnesses"]
    live = sorted((x for x in d if x.get("status") == "active"), key=lambda x: (x.get("facts") or {}).get("checked", ""))
    print("\n2. Harness facts to re-check this week (the ten checked longest ago):\n")
    for x in live[:10]:
        print(f"   {x['id']:18} checked {x['facts'].get('checked')}  {x['facts'].get('website') or ''}")
    s = now("build/statements.json")
    print(f"\n3. Statements: the last one recorded is {s[-1]['d']} ({s[-1]['short']}). Look for newer ones.")
    print("\n4. Candidates: run  python3 pipeline/harness_watch.py  or read the open GitHub issue \"Harness watch\".")


if __name__ == "__main__":
    if "--worklist" in sys.argv:
        worklist()
        sys.exit(0)
    hardware(); harnesses(); rest()
    for e in errors:
        print("ERROR", e)
    for w in warns:
        print("WARN ", w)
    print(f"\n{len(errors)} errors, {len(warns)} warnings: " + ("DO NOT PUBLISH" if errors else "safe to publish"))
    sys.exit(1 if errors else 0)
