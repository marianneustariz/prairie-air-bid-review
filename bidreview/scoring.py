"""Step 4, scoring: total landed cost, four sub-scores, and the ranked shortlist.

Landed cost = every requested line (in USD) + every extra charge found in the notes.
Scores run 0-100 and are weighted with config/settings.json (price 40, delivery 25, risk 20,
compliance 15 by default). A bid with any open 'block' flag is ranked but marked
"Not ready to award", and can't be the recommendation.
"""

RISK_PENALTY = {"warn": 15, "block": 35}
RISK_CODES = {"HIDDEN_FEE", "ARITHMETIC", "PRICE_LOW", "PRICE_HIGH", "POOR_HISTORY", "NO_HISTORY",
              "INSTRUCTION_IN_BID", "QTY_SHORT", "INVALID_VALUE", "LATE_DELIVERY"}


def score_event(rfq, bids, flags, history, cfg):
    w = cfg["weights"]
    limit = rfq["lead_time_limit_days"]
    requested = {i["item_code"] for i in rfq["items"]}
    rows = []
    for b in bids:
        bflags = [f for f in flags if f["bid_id"] == b["bid_id"]]
        lines = [l for l in b["lines"] if l["item_code"] in requested]
        priced = len(lines) == len(requested) and all(l.get("line_cost_usd") is not None and l["line_cost_usd"] > 0 for l in lines)
        goods = round(sum(l["line_cost_usd"] for l in lines), 2) if priced else None
        fees = round(sum(f["amount_usd"] for f in b.get("fees", [])), 2)
        landed = round(goods + fees, 2) if priced else None
        h = history.get(b["supplier_id"])
        on_time = float(h["on_time_rate"]) if h else None
        rows.append({"bid_id": b["bid_id"], "supplier_id": b["supplier_id"],
                     "supplier_name": b["supplier_name"] or (h["supplier_name"] if h else b["supplier_id"]),
                     "source_file": b["source_file"], "goods_usd": goods, "fees_usd": fees, "landed_cost_usd": landed,
                     "lead_time_days": b["lead_time_days"], "on_time_rate": on_time,
                     "certs_provided": sum(1 for c in rfq["required_certifications"] if c.lower() in {x.lower() for x in b["certs"]}),
                     "certs_required": len(rfq["required_certifications"]),
                     "blocking_flags": sum(1 for f in bflags if f["severity"] == "block"),
                     "warning_flags": sum(1 for f in bflags if f["severity"] == "warn"), "_flags": bflags})
    # The cheapest bid sets 100 points, but a price the checks call too low doesn't set the bar for everyone else.
    costs = [r["landed_cost_usd"] for r in rows if r["landed_cost_usd"] and not any(f["code"] == "PRICE_LOW" for f in r["_flags"])]
    best = min(costs) if costs else None
    for r in rows:
        r["price_score"] = round(min(100.0, 100 * best / r["landed_cost_usd"]), 1) if best and r["landed_cost_usd"] else 0.0
        if r["lead_time_days"] is None:
            lead_part = 0.0
        else:  # 100 at half the allowed time or sooner, 0 at 1.5x the allowed time
            lead_part = max(0.0, min(100.0, 100 * (1.5 * limit - r["lead_time_days"]) / limit))
        hist_part = 50.0 if r["on_time_rate"] is None else max(0.0, min(100.0, (r["on_time_rate"] - 0.70) / 0.30 * 100))
        r["delivery_score"] = round(0.5 * lead_part + 0.5 * hist_part, 1)
        pen = sum(RISK_PENALTY.get(f["severity"], 0) for f in r["_flags"] if f["code"] in RISK_CODES)
        r["risk_score"] = float(max(0, 100 - pen))
        r["compliance_score"] = round(100 * r["certs_provided"] / r["certs_required"], 1) if r["certs_required"] else 100.0
        r["total_score"] = round((w["price"] * r["price_score"] + w["delivery"] * r["delivery_score"] +
                                  w["risk"] * r["risk_score"] + w["compliance"] * r["compliance_score"]) / sum(w.values()), 1)
        r["ready_to_award"] = r["blocking_flags"] == 0 and r["landed_cost_usd"] is not None
        del r["_flags"]
    rows.sort(key=lambda r: (not r["ready_to_award"], -r["total_score"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows
