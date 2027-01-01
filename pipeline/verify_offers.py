#!/usr/bin/env python3
"""Verify researched buy-now offers against the live pages and write the verified ones into
build/hardware.json (and their pages into build/price_sources.json for the monthly check).

Usage: python3 pipeline/verify_offers.py offers1.json [offers2.json ...]
Each file: {"offers": [...], "unavailable": [...], "monitor_pages": [...]} as described in
ops/WEEKLY-UPDATE.md, section 6. Run by the weekly agent; safe to re-run on the same day
(only the cheapest verified offer per product, market and day is kept).

An offer is accepted only if a fresh fetch shows: the price text (with that number and the
currency), the stock text, an in-stock marker, and no out-of-stock / pre-order / used marker.
Pages that need JavaScript are rendered in headless Chromium for the check."""
import html, json, locale, pathlib, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

if not sys.flags.utf8_mode and locale.getpreferredencoding(False).lower().replace("-", "") != "utf8":
    # Windows: without this, Python reads and writes the euro and pound signs wrongly
    sys.exit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv]))

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "pipeline"))
import price_agent as pa  # noqa: E402

RENDER = REPO / "scripts" / "render_page.js"     # optional: reads shops that need JavaScript


def page(url, js):
    texts = []
    try:
        texts.append(pa.page_text(url))
    except Exception as e:
        texts.append("")
    if (js or not texts[0]) and shutil.which("node"):
        try:
            r = subprocess.run(["node", str(RENDER), url], capture_output=True, text=True, timeout=90)
            texts.append(r.stdout)
            if r.returncode:
                print(f"note: could not open {url} in a browser: {r.stderr.strip()[:200]}", file=sys.stderr)
        except Exception:
            pass
    return texts


def squash(t):
    """Text without any whitespace: a price is the same whether or not a tag sat between its digits and its sign."""
    return re.sub(r"\s+", "", pa.norm(t))


def whole_text(url):
    """All visible text, order forms included: page_text() skips forms, where many shops keep price and stock."""
    h = re.sub(r"<(script|style|template|noscript)\b.*?</\1>", " ", pa.http(url), flags=re.S | re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", h))


# a shop that says so prices before tax, while the site lists UK, EU and Japanese prices with tax
BEFORE_TAX = re.compile(r"prices? (shown |listed )?(exclude|excludes|do not include|are exclusive of|are shown without) vat|preise (zzgl\.?|ohne|exkl\.?) (mwst|mehrwertsteuer)", re.I)


def check(o):
    url = o["url"]
    if not pa.allowed(url):
        return "robots.txt or the blocklist forbids this site"
    pt, st = o.get("price_text") or "", o.get("stock_text") or ""
    texts = page(url, not o.get("verifiable_without_js", True))
    try:
        texts.insert(1, whole_text(url))
    except Exception:
        pass
    if o.get("region") != "US" and any(BEFORE_TAX.search(re.sub(r"\s+", " ", t or "")) for t in texts):
        return "the page says its prices exclude VAT, and the site lists prices with tax: record it as unavailable"
    for text in texts:
        if not text:
            continue
        n = squash(text)
        if squash(pt) not in n:
            continue
        if not any(abs(v - float(o["amount"])) <= max(1, 0.005 * float(o["amount"])) for v in pa.numbers(pt)):
            return "price text does not contain the amount"
        if not any(m in pa.norm(pt) for m in pa.CURRENCY_MARKS.get(o["currency"], ())) and o["currency"] not in ("CNY",):
            return "price text does not show the currency"
        if squash(st) not in n:
            if text is not texts[-1]:
                continue                       # maybe only in the fuller text or the rendered page
            return "stock text not on the page"
        if pa.NOT_BUYABLE.search(st):
            return "stock text says not buyable"
        if "cdw.com" in url and "in stock" not in st.lower():
            return "CDW shows Add to Cart on backorders too: its stock line must say In Stock"
        if not pa.IN_STOCK.search(st):
            return "stock text is not an in-stock marker"
        return None
    return "price text not found on the page (fetched and rendered)"


def main():
    hw = json.loads((REPO / "build" / "hardware.json").read_text())
    reg = json.loads((REPO / "build" / "price_sources.json").read_text())
    prods = {p["id"]: p for p in hw["products"]}
    today = date.today().isoformat()
    report = []
    best = {}
    files = [pathlib.Path(a) for a in sys.argv[1:]]
    if not files:
        sys.exit(__doc__)
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        # check the pages side by side: a few at a time, they are mostly different shops
        with ThreadPoolExecutor(max_workers=6) as pool:
            todo = [o for o in d.get("offers", []) if o.get("url")]
            verdict = {id(o): w for o, w in zip(todo, pool.map(check, todo))}
        for o in d.get("offers", []):
            if o.get("product_id") not in prods or o.get("region") not in hw["regions"]:
                report.append((o.get("product_id"), o.get("region"), "skipped: unknown product or market"))
                continue
            if o.get("condition", "new") != "new":
                continue
            why = verdict[id(o)]
            report.append((o["product_id"], o["region"], f"{o['amount']:,} {o['currency']} {o.get('seller')}: " + ("VERIFIED" if not why else "rejected: " + why)))
            if not why and o["currency"] == hw["regions"][o["region"]]["currency"]:
                k = (o["product_id"], o["region"])
                if k not in best or o["amount"] < best[k]["amount"]:
                    best[k] = o
        for u in d.get("unavailable", []):
            report.append((u.get("product_id"), u.get("region"), "unavailable: " + (u.get("evidence") or "")[:120]))
        for m in d.get("monitor_pages", []):
            if m.get("product_id") in prods and pa.allowed(m.get("url", "")):
                lst = reg.setdefault("products", {}).setdefault(m["product_id"], {}).setdefault(m["region"], [])
                if m["url"] not in lst:
                    lst.append(m["url"])
    added = 0
    for (pid, region), o in best.items():
        p = prods[pid]
        # one verified price per market and day: the cheapest found, whichever run found it
        same = [x for x in p["prices"] if x["region"] == region and x["date"] == today and x.get("stock") == "in"]
        if any(x["amount"] <= float(o["amount"]) for x in same):
            continue
        p["prices"] = [x for x in p["prices"] if x not in same]
        p["prices"].append({"date": today, "region": region, "currency": o["currency"], "amount": float(o["amount"]),
                            "tax": "excl" if region == "US" else "incl", "basis": f"cheapest new in stock ({o.get('seller')})",
                            "stock": "in", "src": o["url"], "quote": (o.get("price_text") or "")[:200]})
        p.get("unavailable", {}).pop(region, None)
        added += 1
        lst = reg.setdefault("products", {}).setdefault(pid, {}).setdefault(region, [])
        if o["url"] not in lst and pa.allowed(o["url"]):
            lst.append(o["url"])
    # unavailable markets: only where nothing verified was found
    for f in files:
        for u in json.loads(f.read_text(encoding="utf-8-sig")).get("unavailable", []):
            pid, region = u.get("product_id"), u.get("region")
            if pid in prods and region in hw["regions"] and (pid, region) not in best:
                mb = [o for f2 in files for o in json.loads(f2.read_text(encoding="utf-8-sig")).get("offers", [])
                      if o.get("product_id") == pid + "-mainboard-only" and o.get("region") == region]
                if mb:
                    u = dict(u, evidence=(u.get("evidence") or "") + f" (the bare mainboard alone is in stock at {mb[0]['amount']:,} {mb[0]['currency']})")
                ev = u.get("evidence") or ""
                short = u.get("note") or ""           # one plain line for the page
                # "out": sellers checked, all out of stock. "unverifiable": the shops cannot be
                # checked (login walls, robots.txt), which is not the same as out of stock
                unver = region == "CN" or re.search(r"not verified|login|log in|sign in|robots|captcha|verification|验证|cannot be (checked|verified)|blocked|403", ev, re.I)
                prods[pid].setdefault("unavailable", {})[region] = {
                    "date": today, "src": (u.get("urls") or [None])[0], "kind": "unverifiable" if unver else "out",
                    "note": ("China's main shops can't be checked automatically: JD.com requires a login and Tmall forbids automated access"
                             if region == "CN" else short or ("the main shops could not be checked automatically" if unver
                                                              else "none of the shops checked has it in stock"))[:200]}
    if files:
        hw["checked"] = today                                  # shown on the page as "last checked"
    (REPO / "build" / "hardware.json").write_text(json.dumps(hw, indent=1, ensure_ascii=False) + "\n")
    (REPO / "build" / "price_sources.json").write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    for r in sorted(report, key=lambda x: (str(x[0]), str(x[1]))):
        print(*r, sep=" | ")
    print(f"\n{added} verified buy-now prices written")


if __name__ == "__main__":
    main()
