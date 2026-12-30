#!/usr/bin/env python3
"""
Copy buy-now graphics-card prices from data/gpu_world.json into build/hardware.json, daily.

data/gpu_world.json holds, per card and country, the cheapest board IN STOCK at one shop per
country (pipeline/fetch_retail.py). For Germany (the euro area), the UK and Japan that goes
straight into the price history:
  - a new dated point when there is none yet, when the price moved by more than 3%, or when
    the last point is a week old;
  - when boards are listed but none is in stock, the market is marked "unavailable" with the
    date, so the page says "nothing in stock" instead of showing an old price as current.
The US has no large shop that allows automated reading; its prices come from the research pass.
Points carry stock="in": the page draws them as verified, and older points without it as
"availability not verified".
"""
import json, pathlib, sys
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
HW = ROOT / "build" / "hardware.json"
WORLD = ROOT / "data" / "gpu_world.json"
MARKETS = {"germany": "EU", "uk": "UK", "japan": "JP"}


def main():
    if not WORLD.exists():
        return 0
    g = json.loads(WORLD.read_text())
    if g.get("format") != 3:
        print("card prices: gpu_world.json has no stock data; nothing synced")
        return 0
    hw = json.loads(HW.read_text())
    products = {p["id"]: p for p in hw["products"]}
    added = marked = 0
    for pid, by_c in g.get("latest", {}).items():
        p = products.get(pid)
        if not p:
            continue
        for c, region in MARKETS.items():
            o = by_c.get(c)
            if not o or not o.get("stock_reported") or not o.get("date"):
                continue
            cur = hw["regions"][region]["currency"]
            if g["countries"][c]["currency"] != cur:
                continue
            src, shop = o.get("src"), g["shops"][c]
            un = p.setdefault("unavailable", {})
            if not o.get("buy"):
                if un.get(region, {}).get("date") != o["date"]:
                    un[region] = {"date": o["date"], "src": src,
                                  "note": f"none of the {o.get('offers', 0)} boards at {shop} is in stock", "kind": "out"}
                    marked += 1
                continue
            un.pop(region, None)
            pts = sorted((x for x in p["prices"] if x["region"] == region and x.get("stock") == "in"), key=lambda x: x["date"])
            last = pts[-1] if pts else None
            if last and last["date"] == o["date"]:
                continue
            # this is one shop a day; the research pass compares several. Its cheaper find stands for a
            # week, after which nobody has checked that offer is still there and the daily price takes over
            if (last and last["amount"] < o["buy"] and last.get("src") != src
                    and (date.fromisoformat(o["date"]) - date.fromisoformat(last["date"])).days < 7):
                continue
            moved = not last or abs(o["buy"] - last["amount"]) / last["amount"] > 0.03
            stale = not last or (date.fromisoformat(o["date"]) - date.fromisoformat(last["date"])).days >= 7
            if moved or stale:
                p["prices"].append({"date": o["date"], "region": region, "currency": cur, "amount": o["buy"],
                                    "tax": "excl" if region == "US" else "incl",
                                    "basis": f"cheapest new in stock ({shop})", "stock": "in", "src": src,
                                    "quote": f"{o.get('buy_board') or 'board'}: {o['buy']:,.0f} {cur}, In stock "
                                             f"({o.get('in_stock')} of {o.get('offers')} boards in stock)"})
                added += 1
        if not p.get("unavailable"):
            p.pop("unavailable", None)
    HW.write_text(json.dumps(hw, indent=1, ensure_ascii=False) + "\n")
    print(f"card prices: {added} buy-now points added, {marked} markets marked nothing-in-stock")
    return 0


if __name__ == "__main__":
    sys.exit(main())
