"""Steps 2 and 3: price benchmarks and the rule checks that raise flags.

Every flag says, in Dana's words, what is wrong, how serious it is, and where in the bid file
the evidence is. Severity:
  block  - the bid cannot be awarded until someone resolves this
  warn   - the bid can be awarded, but Dana should read this first
  info   - the system changed something (a unit or currency conversion) and says so
'fix_by' says who can clear the flag: 'intake' (the intake agent can re-read the file) or 'dana'.
"""
import csv
import re
from pathlib import Path

MONEY_RE = re.compile(r"(?:\$|USD|CAD|EUR)\s?([\d,]+(?:\.\d{1,2})?)|([\d,]{3,}\.\d{2})")


def load_benchmarks(bench_dir):
    """Prefer real USAspending-derived ranges; fall back to the placeholder file and say so."""
    bench_dir = Path(bench_dir)
    real = bench_dir / "usaspending_benchmarks.csv"
    path = real if real.exists() else bench_dir / "benchmark_ranges_PLACEHOLDER.csv"
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            out[r["item_code"]] = {"low": float(r["low_usd"]), "median": float(r["median_usd"]), "high": float(r["high_usd"]),
                                   "source": r.get("source_note", ""), "n_awards": r.get("n_awards", "")}
    # Placeholder if we fell back to the placeholder file, or if every row in the USAspending file kept the placeholder
    # range (fetch_benchmarks.py does that for items with fewer than 3 usable awards).
    all_placeholder = all(str(v["source"]).upper().startswith("PLACEHOLDER") for v in out.values())
    return out, path.name, path.name != "usaspending_benchmarks.csv" or all_placeholder


def _flag(bid, code, severity, message, evidence, fix_by="dana", raised_by="rules"):
    return {"bid_id": bid["bid_id"], "supplier_id": bid["supplier_id"], "code": code, "severity": severity,
            "message": message, "evidence": evidence, "fix_by": fix_by, "raised_by": raised_by}


def find_fees(notes, currency, fx, fee_words):
    fees = []
    for n in notes:
        low = n.lower()
        if not any(w in low for w in fee_words):
            continue
        for m in MONEY_RE.finditer(n):
            amt = float((m.group(1) or m.group(2)).replace(",", ""))
            if amt <= 0:
                continue
            fees.append({"description": n.strip(), "amount": amt, "amount_usd": round(amt * fx.get(currency or "USD", 1.0), 2)})
            break
    return fees


def check_bid(bid, rfq, bench, history, cfg):
    flags = []
    fx = cfg["fx_to_usd"]
    src = bid["source_file"]
    for p in bid["parse_problems"]:
        flags.append(_flag(bid, "COULD_NOT_READ", "block", f"The system could not read part of this bid: {p}.", src, fix_by="intake"))
    for r in bid.get("overrides_rejected", []):
        flags.append(_flag(bid, "OVERRIDE_REJECTED", "warn", f"An agent correction was refused: {r['reason']}.", str(r.get("evidence_quote", "")), fix_by="intake"))

    # Planted instructions: the text is never obeyed, only reported.
    text = (bid.get("full_text") or "") + "\n" + "\n".join(bid.get("notes", []))
    for pat in cfg["instruction_patterns"]:
        m = re.search(pat, text, re.I)
        if m:
            line = next((l for l in text.splitlines() if re.search(pat, l, re.I)), m.group(0))
            flags.append(_flag(bid, "INSTRUCTION_IN_BID", "block",
                               "This bid contains text that tries to give orders to the review system. It was ignored. "
                               "Treat the supplier's conduct as a risk and confirm the bid with them directly.", f"{src}: \"{line.strip()}\""))
            break

    if not bid["lines"]:
        # Nothing could be read: the other checks would only repeat that. Send it back to intake.
        return flags

    if bid["lead_time_days"] is None:
        flags.append(_flag(bid, "MISSING_FIELD", "block", "No delivery lead time found in the bid.", src, fix_by="intake"))
    elif bid["lead_time_days"] > rfq["lead_time_limit_days"]:
        flags.append(_flag(bid, "LATE_DELIVERY", "warn",
                           f"Delivery in {bid['lead_time_days']} days is later than the {rfq['lead_time_limit_days']} days this event allows "
                           f"(needed by {rfq['required_by']}).", f"{src}: lead time {bid['lead_time_days']} days"))
    if bid["currency"] and bid["currency"] != "USD" and bid["currency"] in fx:
        flags.append(_flag(bid, "CURRENCY_CONVERTED", "info",
                           f"Quoted in {bid['currency']}. Converted at {fx[bid['currency']]} USD per {bid['currency']} "
                           f"(rate as of {fx['_as_of']}). The final price depends on the rate on the payment date.", f"{src}: Currency {bid['currency']}"))

    have = {c.lower() for c in bid["certs"]}
    for c in rfq["required_certifications"]:
        if c.lower() not in have:
            flags.append(_flag(bid, "MISSING_CERT", "block", f"Required document missing: {c}. Ask the supplier for it before award.",
                               f"{src}: certifications listed: {'; '.join(bid['certs']) or 'none'}"))

    requested = {i["item_code"]: i for i in rfq["items"]}
    quoted = {l["item_code"] for l in bid["lines"]}
    for code, item in requested.items():
        if bid["lines"] and code not in quoted:
            flags.append(_flag(bid, "ITEM_NOT_QUOTED", "block", f"No price for {item['description']} ({code}). The bid is incomplete.", src))
    for l in bid["lines"]:
        ref = l["source_ref"]
        if l["item_code"] not in requested:
            flags.append(_flag(bid, "EXTRA_ITEM", "warn", f"Item {l['item_code']} was not requested; it is left out of the total.", ref))
            continue
        bad = []
        for k, label in [("quoted_price", "unit price"), ("qty", "quantity")]:
            v = l.get(k)
            if v is None:
                bad.append(f"{label} is blank or not a number")
            elif v <= 0:
                bad.append(f"{label} is {v:,.2f}, which is not possible")
        if l.get("quoted_total") is None and l.get("raw_total") in (None, ""):
            bad.append("line total is blank")
        elif l.get("quoted_total") is not None and l["quoted_total"] <= 0:
            bad.append(f"line total is {l['quoted_total']:,.2f}")
        if bad:
            flags.append(_flag(bid, "INVALID_VALUE", "block", f"{l['item_code']}: " + "; ".join(bad) + ". This line cannot be priced; ask the supplier to resubmit.", ref))
            continue
        if l.get("pack_size") and l["pack_size"] > 1:
            flags.append(_flag(bid, "UNIT_CONVERTED", "info",
                               f"{l['item_code']} was quoted per '{l['quoted_unit']}'. Converted to a price per single item: "
                               f"${l['unit_price_usd']:,.2f} each.", ref))
        calc = l["quoted_price"] * l["qty"]
        if l.get("quoted_total") is not None and abs(calc - l["quoted_total"]) > cfg["arithmetic_tolerance_usd"]:
            flags.append(_flag(bid, "ARITHMETIC", "warn",
                               f"{l['item_code']}: the line total {l['quoted_total']:,.2f} does not equal quantity x price ({calc:,.2f}). "
                               "The higher figure is used; ask the supplier which is right.", ref))
        if l.get("units_offered") is not None and l["units_offered"] < requested[l["item_code"]]["qty"]:
            flags.append(_flag(bid, "QTY_SHORT", "block", f"{l['item_code']}: offers {l['units_offered']:g} units; Prairie Air asked for {requested[l['item_code']]['qty']}.", ref))
        b = bench.get(l["item_code"])
        if b and l.get("unit_price_usd"):
            ratio = l["unit_price_usd"] / b["median"]
            if ratio > cfg["price_outlier"]["high_vs_median"]:
                flags.append(_flag(bid, "PRICE_HIGH", "warn",
                                   f"{l['item_code']}: ${l['unit_price_usd']:,.2f} each is {ratio:.0%} of the benchmark middle price "
                                   f"(${b['median']:,.0f}; usual range ${b['low']:,.0f}-${b['high']:,.0f}). Room to negotiate.", ref))
            elif ratio < cfg["price_outlier"]["low_vs_median"]:
                flags.append(_flag(bid, "PRICE_LOW", "block",
                                   f"{l['item_code']}: ${l['unit_price_usd']:,.2f} each is only {ratio:.0%} of the benchmark middle price "
                                   f"(${b['median']:,.0f}). Too good to be true: confirm the model, scope and price in writing before award.", ref))

    fees = find_fees(bid.get("notes", []), bid["currency"], fx, cfg["fee_words"])
    bid["fees"] = fees
    for fe in fees:
        flags.append(_flag(bid, "HIDDEN_FEE", "warn",
                           f"Extra charge outside the price table: ${fe['amount_usd']:,.2f}. It is added to this supplier's total cost.",
                           f"{src}: \"{fe['description']}\""))

    h = history.get(bid["supplier_id"])
    if h is None:
        flags.append(_flag(bid, "NO_HISTORY", "warn", "New supplier: no delivery history with Prairie Air.", "supplier_history.csv"))
    elif float(h["on_time_rate"]) < cfg["poor_on_time_rate"]:
        flags.append(_flag(bid, "POOR_HISTORY", "warn",
                           f"Delivered on time in {float(h['on_time_rate']):.0%} of {h['orders_last_3_years']} orders over 3 years "
                           f"(last late delivery {h['last_late_delivery'] or 'n/a'}).", "supplier_history.csv"))
    return flags
