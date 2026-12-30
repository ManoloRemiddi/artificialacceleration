#!/usr/bin/env python3
"""
Buy-now graphics-card prices in eight countries, read once a day from one shop per country.

Replaces GPUPrix, which closed to automated readers in November 2026. Every shop here allows
this: its robots.txt permits the pages, and there is no bot check. We read one listing page per
card (32 pages a day in all, one at a time per shop) and link each price to its shop.

  Germany    Caseking         schema.org product data in the page (price + availability)
  UK         Overclockers UK  same
  FR BE IT ES  LDLC           same
  Japan      Dospara          page text: "1,374,000円 24時間以内に出荷" (ships within 24 hours)
  Australia  PLE Computers    page text: "$11999 ... In stock"

A price counts only when the shop marks that card in stock: sold-out cards often keep an old,
low price. What we get is the cheapest at ONE shop, not of a whole country, and the page says so.

Writes data/gpu_world.json (format 3): countries, shops, latest[product][country], and
history[product][country] = [[date, cheapest in stock or None, how many in stock], ...], with a
point a week, or sooner when the price moves by more than 3% or stock appears or vanishes.
A shop that fails or refuses keeps its previous, dated value; it never fails the job.
"""
import json, pathlib, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from price_agent import allowed, http, page_text  # noqa: E402  (robots.txt check, our user agent)

OUT = ROOT / "data" / "gpu_world.json"
# key -> ISO 3166 numeric (for the map), name, currency, VAT included in shelf prices
COUNTRIES = {
    "germany": ("276", "Germany", "EUR", 0.19), "uk": ("826", "United Kingdom", "GBP", 0.20),
    "france": ("250", "France", "EUR", 0.20), "belgium": ("056", "Belgium", "EUR", 0.21),
    "italy": ("380", "Italy", "EUR", 0.22), "spain": ("724", "Spain", "EUR", 0.21),
    "japan": ("392", "Japan", "JPY", 0.10), "australia": ("036", "Australia", "AUD", 0.10),
}
SHOP = {"germany": "Caseking", "uk": "Overclockers UK", "france": "LDLC", "belgium": "LDLC", "italy": "LDLC",
        "spain": "LDLC", "japan": "Dospara", "australia": "PLE Computers"}
# product id -> how its name must read ("5070 Ti" is not "5070"), and what disqualifies a listing
CARD = {"rtx-5090": r"RTX\s*5090(?!\s*(?:D|Laptop))", "rtx-5080": r"RTX\s*5080(?!\s*(?:Super|Laptop))",
        "rtx-5070-ti": r"RTX\s*5070\s*Ti(?!\s*Super)", "amd-rx-9070-xt": r"RX\s*9070\s*XT"}
NOT_A_CARD = re.compile(r"refurb|b-ware|b-stock|open box|reconditionn|ricondizion|reacondicion|used|gebraucht|bundle|"
                        r"\bPC\b(?!I)|laptop|notebook|water\s?block|k[üu]hler|backplate|holder|cable", re.I)
CK = "https://www.caseking.de/pc-komponenten/grafikkarten/"
OC = "https://www.overclockers.co.uk/pc-components/graphics-cards/"
LD = {"france": "https://www.ldlc.com/informatique/pieces-informatique/carte-graphique-interne/c4684/",
      "belgium": "https://www.ldlc.com/fr-be/informatique/pieces-informatique/carte-graphique-interne/c4684/",
      "italy": "https://www.ldlc.com/it-it/informatica/componenti/scheda-video/c4684/",
      "spain": "https://www.ldlc.com/es-es/informatica/piezas-de-informatica/tarjeta-grafica/c4684/"}
LD_ID = {"rtx-5090": "126520", "rtx-5080": "126519", "rtx-5070-ti": "126567", "amd-rx-9070-xt": "126518"}
PLE_ID = {"rtx-5090": "1411/RTX-5090", "rtx-5080": "1410/RTX-5080", "rtx-5070-ti": "1417/RTX-5070-Ti", "amd-rx-9070-xt": "1416/RX-9070-XT"}
DOSPARA = {"rtx-5090": "GeForce RTX 5090", "rtx-5080": "GeForce RTX 5080", "rtx-5070-ti": "GeForce RTX 5070 Ti", "amd-rx-9070-xt": "Radeon RX 9070 XT"}


def url_for(country, pid):
    amd = pid.startswith("amd")
    if country == "germany":
        return CK + ("amd" if amd else f"nvidia/rtx-5000/geforce-{pid}")
    if country == "uk":
        return OC + ("amd-graphics-cards" if amd else f"nvidia-graphics-cards/nvidia-geforce-{pid}-graphics-cards")
    if country in LD:
        return f"{LD[country]}+fv121-{LD_ID[pid]}.html"
    if country == "japan":
        return ("https://www.dospara.co.jp/BR31?prefn1=txChipFilter&prefv1=" + urllib.parse.quote(DOSPARA[pid])
                + "&srule=06&includeNotInventory=false")
    return "https://www.ple.com.au/Categories/" + PLE_ID[pid]


def products(node):
    """Every schema.org Product in a JSON-LD tree."""
    if isinstance(node, list):
        for x in node:
            yield from products(x)
    elif isinstance(node, dict):
        t = node.get("@type")
        if t == "Product" or (isinstance(t, list) and "Product" in t):
            yield node
        for v in node.values():
            yield from products(v)


def from_jsonld(html):
    """[(name, price, in stock)] from the structured data shops publish for search engines."""
    out = []
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        try:
            tree = json.loads(m.group(1))
        except ValueError:
            continue
        for p in products(tree):
            offers = p.get("offers") or {}
            for o in offers if isinstance(offers, list) else [offers]:
                price = o.get("price") or o.get("lowPrice")
                if price:
                    out.append((p.get("name") or "", float(price), str(o.get("availability") or "").endswith("InStock")))
    return out


def from_dospara(text):
    """'... (GeForce RTX 5090 32GB) 1,374,000円 24時間以内に出荷': the last words are the stock."""
    return [(m.group(1), float(m.group(2).replace(",", "")), bool(re.search(r"以内に出荷|当日出荷|即納", m.group(3))))
            for m in re.finditer(r"([^()]{5,120}\([^()]*(?:RTX|RX)[^()]*\)) ?([\d,]{5,})円 ?(\S{0,14})", text)]


def from_ple(text):
    """'<name> $11999Compare ... In stock Add to Cart <next name> $...': stock follows its own price."""
    parts = re.split(r"\$([\d,]+(?:\.\d\d)?)\s?Compare", text)
    return [(parts[i - 1][-130:], float(parts[i].replace(",", "")), "In stock" in parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def read(country, pid):
    url = url_for(country, pid)
    if not allowed(url):
        raise PermissionError("robots.txt")
    if country in ("japan", "australia"):
        text = re.sub(r"\s+", " ", page_text(url))
        rows = (from_dospara if country == "japan" else from_ple)(text)
    else:
        rows = from_jsonld(http(url))
    seen, cards = set(), []
    for name, price, stock in rows:
        if re.search(CARD[pid], name, re.I) and not NOT_A_CARD.search(name) and (name, price) not in seen:
            seen.add((name, price))
            # plain-text shops: the name follows the previous card's buttons
            name = re.split(r"Add to Cart|追加済|特長を見る", name)[-1]
            cards.append((price, re.sub(r"\s+", " ", name).strip(), stock))
    if not cards:
        return None                                   # page changed or empty: keep the previous value
    stocked = sorted(c for c in cards if c[2])
    if len(stocked) >= 4:                              # one stray accessory or typing error at half price
        mid = stocked[len(stocked) // 2][0]
        stocked = [c for c in stocked if c[0] >= 0.6 * mid]
    return {"buy": stocked[0][0] if stocked else None, "buy_board": stocked[0][1][:90] if stocked else None,
            "buy_median": stocked[len(stocked) // 2][0] if stocked else None, "in_stock": len(stocked),
            "offers": len(cards), "stock_reported": True, "listed_low": min(c[0] for c in cards), "src": url}


def main(force=False):
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    today = date.today().isoformat()
    if old.get("format") == 3 and old.get("fetched") == today and not force:
        print("retail prices: already fetched today")
        return 0
    same = old.get("format") == 3
    latest, history = (old.get("latest", {}), old.get("history", {})) if same else ({}, {})
    log = []

    def shop(countries):
        for c in countries:                            # one page at a time per shop
            for pid in CARD:
                try:
                    obs = read(c, pid)
                except Exception as e:
                    obs = None
                    log.append(f"{c} {pid}: {type(e).__name__} {getattr(e, 'code', '')}")
                if obs:
                    obs["date"] = today
                    latest.setdefault(pid, {})[c] = obs
                    h = history.setdefault(pid, {}).setdefault(c, [])
                    prev = h[-1] if h else None
                    moved = prev and ((prev[1] is None) != (obs["buy"] is None) or
                                      (prev[1] and obs["buy"] and abs(obs["buy"] - prev[1]) / prev[1] > 0.03))
                    if not prev or moved or (date.fromisoformat(today) - date.fromisoformat(prev[0])).days >= 7:
                        h.append([today, obs["buy"], obs["in_stock"]])
                time.sleep(1)

    for pid in CARD:                                   # create the keys first: the threads only fill them
        latest.setdefault(pid, {}); history.setdefault(pid, {})
    by_shop = {}
    for c in COUNTRIES:
        by_shop.setdefault(SHOP[c], []).append(c)
    with ThreadPoolExecutor(len(by_shop)) as pool:
        list(pool.map(shop, by_shop.values()))
    fresh = sum(o["date"] == today for v in latest.values() for o in v.values())
    for line in log:
        print("retail prices:", line)
    if fresh < 6:
        print(f"retail prices: only {fresh} read; keeping {OUT.name}")
        return 0
    OUT.write_text(json.dumps({
        "format": 3, "fetched": today, "shops": SHOP,
        "countries": {k: {"iso": v[0], "name": v[1], "currency": v[2], "vat": v[3]} for k, v in COUNTRIES.items()},
        "latest": latest, "history": history}, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"retail prices: {fresh} of {len(CARD) * len(COUNTRIES)} read")
    return 0


if __name__ == "__main__":
    sys.exit(main(force="--force" in sys.argv))
