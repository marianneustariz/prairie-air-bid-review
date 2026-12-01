"""Download public federal contract awards from USAspending.gov and turn them into price ranges.

Run this on your laptop (it needs internet access to api.usaspending.gov):
    python scripts/fetch_benchmarks.py

It writes two NEW files in data/raw/benchmarks/ (it never edits existing ones):
  usaspending_awards_<date>.csv    every award it downloaded, as returned (the evidence)
  usaspending_benchmarks.csv       low / middle / high unit price per item, used by the benchmark step

How a unit price is estimated: an award's amount is divided by a quantity found in its description
("QTY 4", "4 EA", "4 EACH", "4 UNITS"). Awards with no readable quantity, or whose unit price is
outside 0.3x-3x of the placeholder middle price (bundled contracts, services, typos), are dropped.
Items with fewer than 3 usable awards keep the placeholder range, marked as such.
USAspending data is a U.S. government work (public domain, 17 USC 105).
"""
import csv
import re
import statistics
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "data" / "raw" / "benchmarks"
URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
KEYWORDS = {
    "GSE-TUG-E": ["electric baggage tractor", "electric tug", "baggage tractor"],
    "GSE-BELT-D": ["belt loader"], "GSE-BELT-E": ["electric belt loader"],
    "GSE-GPU-90": ["ground power unit", "90 kva"], "GSE-CART-B": ["baggage cart"],
    "GSE-TOWBAR": ["aircraft tow bar", "towbar"], "GSE-LAV": ["lavatory service cart", "lavatory service"],
    "GSE-PCA": ["pre-conditioned air", "preconditioned air"], "GSE-STAIR": ["passenger stairs", "boarding stairs"],
    "GSE-CHOCK": ["wheel chock"], "GSE-CONE": ["traffic cone", "safety cone"], "GSE-TIRE-T": ["tug tire", "tractor tire"],
}
QTY_RE = re.compile(r"(?:QTY[:\s]*)(\d+)|(\d+)\s*(?:EA|EACH|UNITS?)\b", re.I)


def fetch(keyword):
    body = {"filters": {"keywords": [keyword], "award_type_codes": ["A", "B", "C", "D"],
                        "time_period": [{"start_date": "2021-10-01", "end_date": str(date.today())}]},
            "fields": ["Award ID", "Recipient Name", "Award Amount", "Description", "Start Date", "Awarding Agency"],
            "limit": 100, "page": 1, "sort": "Award Amount", "order": "desc"}
    r = requests.post(URL, json=body, timeout=60, headers={"User-Agent": "course-project-bid-benchmark"})
    r.raise_for_status()
    return r.json().get("results", [])


def main():
    placeholder = {r["item_code"]: r for r in csv.DictReader(open(BENCH / "benchmark_ranges_PLACEHOLDER.csv"))}
    stamp = date.today().isoformat()
    raw_out = BENCH / f"usaspending_awards_{stamp}.csv"
    if raw_out.exists():
        raise SystemExit(f"{raw_out.name} already exists; raw files are never overwritten.")
    awards, out = [], []
    for code, words in KEYWORDS.items():
        mid = float(placeholder[code]["median_usd"])
        prices = []
        for w in words:
            for a in fetch(w):
                desc = a.get("Description") or ""
                m = QTY_RE.search(desc)
                qty = int(m.group(1) or m.group(2)) if m else None
                unit = (a["Award Amount"] / qty) if qty and a.get("Award Amount") else None
                keep = unit is not None and 0.3 * mid <= unit <= 3 * mid
                awards.append({"item_code": code, "keyword": w, "award_id": a.get("Award ID"), "recipient": a.get("Recipient Name"),
                               "agency": a.get("Awarding Agency"), "start_date": a.get("Start Date"), "amount": a.get("Award Amount"),
                               "qty_parsed": qty, "unit_price_est": unit, "used": keep, "description": desc[:300]})
                if keep:
                    prices.append(unit)
        if len(prices) >= 3:
            q = statistics.quantiles(prices, n=4)
            out.append({"item_code": code, "unit": "each", "low_usd": round(q[0], 2), "median_usd": round(statistics.median(prices), 2),
                        "high_usd": round(q[2], 2), "n_awards": len(prices), "source_note": f"USAspending.gov awards, fetched {stamp}"})
        else:
            p = placeholder[code]
            out.append({**p, "n_awards": len(prices), "source_note": f"PLACEHOLDER kept: only {len(prices)} usable USAspending awards"})
        print(f"{code}: {len(prices)} usable awards")
    with open(raw_out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(awards[0].keys()) if awards else ["empty"])
        w.writeheader(); w.writerows(awards)
    with open(BENCH / "usaspending_benchmarks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["item_code", "unit", "low_usd", "median_usd", "high_usd", "n_awards", "source_note"])
        w.writeheader(); w.writerows(out)
    print(f"Wrote {raw_out.name} and usaspending_benchmarks.csv. Check the 'used' awards by hand before relying on them.")


if __name__ == "__main__":
    main()
