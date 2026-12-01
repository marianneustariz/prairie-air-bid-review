"""The bid review workflow, one step per command. /review-bids calls these in order.

    python scripts/bidrun.py start data/raw/events/EV-2026-03     -> prints the new RUN_ID
    python scripts/bidrun.py intake    RUN_ID
    python scripts/bidrun.py benchmark RUN_ID
    python scripts/bidrun.py check     RUN_ID
    python scripts/bidrun.py score     RUN_ID
    python scripts/bidrun.py verify    RUN_ID     (the reviewer's figure check)
    python scripts/bidrun.py load      RUN_ID --yes   (saves to MySQL, after a person approves)
    python scripts/bidrun.py finish    RUN_ID
    python scripts/bidrun.py log RUN_ID --actor bid-reviewer --step review --message "..."
    python scripts/bidrun.py all data/raw/events/EV-2026-03       (every step, no agents: for testing)

Every step writes its output to work/runs/RUN_ID/ and a line to work/runs/RUN_ID/log.md.
"""
import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import text  # noqa: E402

from bidreview import checks, db, intake, scoring  # noqa: E402

RUNS = ROOT / "work" / "runs"
CFG = json.loads((ROOT / "config" / "settings.json").read_text())
FX = {k: v for k, v in CFG["fx_to_usd"].items() if not k.startswith("_")}


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def rdir(run_id):
    d = RUNS / run_id
    if not d.exists():
        raise SystemExit(f"No run called {run_id} in work/runs/. Start one with: python scripts/bidrun.py start <event folder>")
    return d


def state(run_id):
    return json.loads((rdir(run_id) / "run.json").read_text())


def save_state(run_id, st):
    (rdir(run_id) / "run.json").write_text(json.dumps(st, indent=2))


def log(run_id, actor, step, message, outputs=None):
    d = rdir(run_id)
    entry = {"time": now(), "actor": actor, "step": step, "message": message, "outputs": outputs or []}
    with open(d / "log.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")
    with open(d / "log.md", "a") as f:
        out = f"  \n  outputs: {', '.join(outputs)}" if outputs else ""
        f.write(f"- **{entry['time']}** · `{actor}` · **{step}**: {message}{out}\n")
    print(f"[{actor}] {step}: {message}")


def hash_raw(event_dir):
    out = {}
    for f in sorted(Path(event_dir).rglob("*")):
        if f.is_file():
            out[str(f.relative_to(ROOT))] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
    for f in sorted((ROOT / "data" / "raw" / "suppliers").glob("*")) + sorted((ROOT / "data" / "raw" / "benchmarks").glob("*")):
        out[str(f.relative_to(ROOT))] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
    return out


def history():
    with open(ROOT / "data" / "raw" / "suppliers" / "supplier_history.csv") as f:
        return {r["supplier_id"]: r for r in csv.DictReader(f)}


def write_csv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or (list(rows[0].keys()) if rows else ["empty"])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- steps
def cmd_start(a):
    ev = Path(a.event_dir).resolve()
    if not (ev / "rfq.json").exists() or not (ev / "bids").is_dir():
        raise SystemExit(f"{a.event_dir} is not an event folder: it needs rfq.json and a bids/ folder.")
    try:
        ev.relative_to(ROOT / "data" / "raw")
    except ValueError:
        raise SystemExit("Event folders must be inside data/raw/.")
    rfq = json.loads((ev / "rfq.json").read_text())
    run_id = f"{rfq['event_id']}_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    d = RUNS / run_id
    (d / "text").mkdir(parents=True)
    files = sorted(p.name for p in (ev / "bids").iterdir() if p.is_file())
    save_state(run_id, {"run_id": run_id, "event_dir": str(ev.relative_to(ROOT)), "event_id": rfq["event_id"],
                        "started_at": now(), "t0": time.time(), "round": 0, "raw_hashes": hash_raw(ev)})
    (d / "log.md").write_text(f"# Run {run_id}\n\nEvent: {rfq['event_id']} - {rfq['title']}  \nInput folder: `{ev.relative_to(ROOT)}`\n\n")
    log(run_id, "workflow", "start", f"New run for {rfq['event_id']} with {len(files)} bid files: {', '.join(files)}. "
                                     "Fingerprints of every raw file saved so the finish step can prove none changed.", ["run.json"])
    print(run_id)


def cmd_intake(a):
    st = state(a.run_id)
    d = rdir(a.run_id)
    ov_path = d / "intake_overrides.json"
    overrides = json.loads(ov_path.read_text()) if ov_path.exists() else []
    rfq, bids = intake.intake_event(ROOT / st["event_dir"], FX, overrides, d / "text")
    (d / "intake.json").write_text(json.dumps({"rfq": rfq, "bids": bids}, indent=2, default=str))
    rows = []
    for b in bids:
        for l in b["lines"] or [{}]:
            rows.append({"supplier_id": b["supplier_id"], "file": b["source_file"], "currency": b["currency"],
                         "lead_time_days": b["lead_time_days"], "certs": "; ".join(b["certs"]), "item_code": l.get("item_code"),
                         "qty": l.get("qty"), "quoted_unit": l.get("quoted_unit"), "quoted_price": l.get("quoted_price"),
                         "pack_size": l.get("pack_size"), "unit_price_usd": l.get("unit_price_usd"), "line_cost_usd": l.get("line_cost_usd"),
                         "problems": " | ".join(b["parse_problems"]), "source_ref": l.get("source_ref")})
    write_csv(d / "intake_table.csv", rows)
    ok = sum(1 for b in bids if not b["parse_problems"])
    applied = sum(len(b["overrides_applied"]) for b in bids)
    rejected = sum(len(b["overrides_rejected"]) for b in bids)
    msg = f"Read {len(bids)} bids ({ok} cleanly, {len(bids) - ok} with problems)."
    if overrides:
        msg += f" Applied {applied} corrections from intake_overrides.json, refused {rejected} whose quote was not in the file."
    for b in bids:
        if b["parse_problems"]:
            msg += f" {b['source_file']}: {'; '.join(b['parse_problems'])}."
    log(a.run_id, a.actor, "intake", msg, ["intake.json", "intake_table.csv", "text/"])


def cmd_benchmark(a):
    d = rdir(a.run_id)
    data = json.loads((d / "intake.json").read_text())
    bench, src, placeholder = checks.load_benchmarks(ROOT / "data" / "raw" / "benchmarks")
    rows = []
    for it in data["rfq"]["items"]:
        b = bench.get(it["item_code"])
        prices = [l["unit_price_usd"] for bd in data["bids"] for l in bd["lines"] if l["item_code"] == it["item_code"] and l.get("unit_price_usd")]
        prices = sorted(p for p in prices if p > 0)
        bid_median = statistics.median(prices) if prices else None  # true median (average of the two middle prices when even)
        rows.append({"item_code": it["item_code"], "description": it["description"],
                     "benchmark_low": b and b["low"], "benchmark_median": b and b["median"], "benchmark_high": b and b["high"],
                     "bids_median_unit_price": bid_median, "n_bids": len(prices),
                     "bids_vs_benchmark": round(bid_median / b["median"], 3) if b and bid_median else None, "source": src})
    write_csv(d / "benchmark.csv", rows)
    st = state(a.run_id)
    st["benchmark_source"] = src + (" (PLACEHOLDER)" if placeholder else "")
    save_state(a.run_id, st)
    warn = (" WARNING: these are placeholder ranges, not public data" +
            (" (USAspending had too few matching awards for every item)." if src == "usaspending_benchmarks.csv"
             else " yet. Run scripts/fetch_benchmarks.py.")) if placeholder else ""
    gaps = [r["item_code"] for r in rows if r["benchmark_median"] is None]
    log(a.run_id, a.actor, "benchmark", f"Compared {len(rows)} items with {src}." + (f" No benchmark for {', '.join(gaps)}." if gaps else "") + warn,
        ["benchmark.csv"])


def _agent_flags(d, data):
    """Flags the reviewer agent added. Each needs a quote that is really in the bid file."""
    p = d / "agent_flags.json"
    if not p.exists():
        return [], []
    texts = {b["bid_id"]: " ".join((b.get("full_text") or "").split()).lower() for b in data["bids"]}
    ok, refused = [], []
    for f in json.loads(p.read_text()):
        q = " ".join(str(f.get("evidence_quote", "")).split()).lower()
        if q and q in texts.get(f.get("bid_id"), ""):
            ok.append({"bid_id": f["bid_id"], "supplier_id": f["bid_id"].split(":")[-1], "code": f["code"],
                       "severity": f.get("severity", "warn"), "message": f["message"],
                       "evidence": f"\"{f['evidence_quote']}\"", "fix_by": "dana", "raised_by": f.get("raised_by", "bid-reviewer")})
            if f["code"] == "HIDDEN_FEE" and f.get("amount_usd"):
                for b in data["bids"]:
                    if b["bid_id"] == f["bid_id"]:
                        b.setdefault("agent_fees", []).append({"description": f["evidence_quote"], "amount_usd": float(f["amount_usd"])})
        else:
            refused.append(f)
    return ok, refused


def cmd_check(a):
    d = rdir(a.run_id)
    st = state(a.run_id)
    st["round"] = st.get("round", 0) + 1
    save_state(a.run_id, st)
    data = json.loads((d / "intake.json").read_text())
    bench, _, _ = checks.load_benchmarks(ROOT / "data" / "raw" / "benchmarks")
    hist = history()
    flags = []
    for b in data["bids"]:
        flags += checks.check_bid(b, data["rfq"], bench, hist, CFG)
    extra, refused = _agent_flags(d, data)
    for b in data["bids"]:
        b["fees"] = b.get("fees", []) + b.get("agent_fees", [])
    flags += extra
    for f in flags:
        f["review_round"] = st["round"]
    (d / "intake.json").write_text(json.dumps(data, indent=2, default=str))
    (d / f"flags_round{st['round']}.json").write_text(json.dumps(flags, indent=2))
    write_csv(d / "flags.csv", flags)
    by = {}
    for f in flags:
        by[f["severity"]] = by.get(f["severity"], 0) + 1
    send_back = [f for f in flags if f["fix_by"] == "intake"]
    msg = (f"Round {st['round']}: {len(flags)} flags ({by.get('block', 0)} blocking, {by.get('warn', 0)} warnings, {by.get('info', 0)} notes). "
           f"{len(send_back)} can go back to intake.")
    if extra or refused:
        msg += f" Reviewer flags accepted: {len(extra)}; refused (quote not found in the file): {len(refused)}."
    log(a.run_id, a.actor, "check", msg, [f"flags_round{st['round']}.json", "flags.csv"])


def cmd_score(a):
    d = rdir(a.run_id)
    data = json.loads((d / "intake.json").read_text())
    flags = json.loads((d / "flags.csv").exists() and json.dumps(list(csv.DictReader(open(d / "flags.csv")))) or "[]")
    rows = scoring.score_event(data["rfq"], data["bids"], flags, history(), CFG)
    write_csv(d / "scores.csv", rows)
    top = next((r for r in rows if r["ready_to_award"]), None)
    msg = (f"Top ready-to-award supplier: {top['supplier_name']} (score {top['total_score']}, landed cost ${top['landed_cost_usd']:,.2f})."
           if top else "No supplier is ready to award: every bid has at least one blocking flag.")
    log(a.run_id, a.actor, "score", f"Scored {len(rows)} bids. " + msg, ["scores.csv"])


def cmd_verify(a):
    """Independent recheck of the figures, used by the reviewer agent. Does not trust scores.csv."""
    d = rdir(a.run_id)
    st = state(a.run_id)
    data = json.loads((d / "intake.json").read_text())
    scores = list(csv.DictReader(open(d / "scores.csv")))
    flags = list(csv.DictReader(open(d / "flags.csv")))
    results = []

    def check(name, ok, detail=""):
        results.append({"check": name, "passed": bool(ok), "detail": detail})

    files = sorted(p.name for p in (ROOT / st["event_dir"] / "bids").iterdir() if p.is_file())
    check("Every bid file is in the results", sorted(s["source_file"] for s in scores) == files,
          f"{len(files)} files, {len(scores)} scored")
    req = {i["item_code"] for i in data["rfq"]["items"]}
    for b in data["bids"]:
        s = next(x for x in scores if x["bid_id"] == b["bid_id"])
        lines = [l for l in b["lines"] if l["item_code"] in req]
        if s["landed_cost_usd"] in ("", None):
            continue
        goods = sum(max(l["quoted_price"] * l["qty"], l.get("quoted_total") or 0) * FX[b["currency"]] for l in lines)
        fees = sum(f["amount_usd"] for f in b.get("fees", []))
        check(f"Landed cost recomputed for {b['source_file']}", abs(goods + fees - float(s["landed_cost_usd"])) < 0.05,
              f"recomputed {goods + fees:,.2f} vs scored {float(s['landed_cost_usd']):,.2f}")
    ranked = [s for s in scores if s["ready_to_award"] == "True"]
    check("Ready bids are ranked by score, highest first",
          all(float(ranked[i]["total_score"]) >= float(ranked[i + 1]["total_score"]) for i in range(len(ranked) - 1)))
    blocked = {f["bid_id"] for f in flags if f["severity"] == "block"}
    check("No bid with a blocking flag is marked ready to award", not any(s["bid_id"] in blocked for s in ranked))
    check("Every flag has evidence", all(f["evidence"] for f in flags))
    w = CFG["weights"]
    for s in scores:
        tot = (w["price"] * float(s["price_score"]) + w["delivery"] * float(s["delivery_score"]) + w["risk"] * float(s["risk_score"]) +
               w["compliance"] * float(s["compliance_score"])) / sum(w.values())
        if abs(tot - float(s["total_score"])) > 0.11:
            check(f"Total score adds up for {s['source_file']}", False, f"{tot:.1f} vs {s['total_score']}")
    check("Raw files unchanged since the start", hash_raw(ROOT / st["event_dir"]) == st["raw_hashes"])
    (d / f"verify_round{st['round']}.json").write_text(json.dumps(results, indent=2))
    failed = [r for r in results if not r["passed"]]
    log(a.run_id, a.actor, "verify", f"{len(results) - len(failed)} of {len(results)} figure checks passed." +
        ("".join(f" FAILED: {r['check']} ({r['detail']})." for r in failed)), [f"verify_round{st['round']}.json"])
    if failed:
        sys.exit(2)


def cmd_load(a):
    d = rdir(a.run_id)
    st = state(a.run_id)
    data = json.loads((d / "intake.json").read_text())
    rfq = data["rfq"]
    scores = list(csv.DictReader(open(d / "scores.csv")))
    flags = list(csv.DictReader(open(d / "flags.csv")))
    bench = list(csv.DictReader(open(d / "benchmark.csv")))
    top = next((s for s in scores if s["ready_to_award"] == "True"), None)
    plan = (f"Ready to save {len(data['bids'])} bids, {len(scores)} scores and {len(flags)} flags for {rfq['event_id']}. "
            f"Recommended: {top['supplier_name'] + ' at $' + format(float(top['landed_cost_usd']), ',.2f') if top else 'none ready'}.")
    if not a.yes:
        print(plan + "\nNothing written. A person must approve: re-run with --yes --approved-by <name> to save to the MySQL database.")
        return
    if not a.approved_by.strip():
        raise SystemExit("--yes needs --approved-by <name of the person who approved>.")
    try:
        eng = db.get_engine()
    except db.NotConfigured as e:
        raise SystemExit(str(e))
    db.init_schema(eng)
    rid = a.run_id
    num = lambda v: None if v in ("", None, "None") else float(v)
    with eng.begin() as c:
        for t in ["bids", "bid_lines", "fees", "benchmarks", "scores", "flags", "runs"]:
            c.execute(text(f"DELETE FROM {t} WHERE run_id = :r"), {"r": rid})
        c.execute(text("DELETE FROM events WHERE event_id = :e"), {"e": rfq["event_id"]})
        c.execute(text("INSERT INTO events VALUES (:a,:b,:c,:d,:e,:f,:g,:h,:i)"),
                  dict(a=rfq["event_id"], b=rfq["title"], c=rfq["category"], d=rfq["issued"], e=rfq["bids_due"], f=rfq["required_by"],
                       g=rfq["lead_time_limit_days"], h=json.dumps(rfq["required_certifications"]), i=json.dumps(rfq["items"])))
        for sid, h in history().items():
            c.execute(text("DELETE FROM suppliers WHERE supplier_id = :s"), {"s": sid})
            c.execute(text("INSERT INTO suppliers VALUES (:a,:b,:c,:d,:e)"),
                      dict(a=sid, b=h["supplier_name"], c=int(h["orders_last_3_years"]), d=float(h["on_time_rate"]), e=h["last_late_delivery"]))
        for b in data["bids"]:
            c.execute(text("INSERT INTO bids VALUES (:r,:a,:b,:c,:d,:e,:f,:g,:h,:i,NULL)"),
                      dict(r=rid, a=b["bid_id"], b=b["event_id"], c=b["supplier_id"], d=b["source_file"], e=b["format"], f=b["currency"],
                           g=b["lead_time_days"], h=b["valid_until"], i="; ".join(b["certs"])))
            for l in b["lines"]:
                c.execute(text("INSERT INTO bid_lines VALUES (:r,:a,:b,:c,:d,:e,:f,:g,:h,:i,NULL)"),
                          dict(r=rid, a=b["bid_id"], b=l["item_code"], c=l.get("qty"), d=l.get("quoted_unit"), e=l.get("pack_size"),
                               f=l.get("quoted_price"), g=l.get("unit_price_usd"), h=l.get("line_cost_usd"), i=l.get("source_ref")))
            for fe in b.get("fees", []):
                c.execute(text("INSERT INTO fees VALUES (:r,:a,:b,:c,NULL)"), dict(r=rid, a=b["bid_id"], b=fe["description"], c=fe["amount_usd"]))
        for r in bench:
            c.execute(text("INSERT INTO benchmarks VALUES (:r,:a,:b,:c,:d,:e,NULL)"),
                      dict(r=rid, a=r["item_code"], b=num(r["benchmark_low"]), c=num(r["benchmark_median"]), d=num(r["benchmark_high"]), e=r["source"]))
        for s in scores:
            c.execute(text("INSERT INTO scores VALUES (:r,:a,:b,:c,:d,:e,:f,:g,:h,:i,:j,:k,:l,:m,:n,:o,:p,:q,:s,:t,:u,NULL)"),
                      dict(r=rid, a=s["bid_id"], b=s["supplier_id"], c=s["supplier_name"], d=s["source_file"], e=num(s["goods_usd"]),
                           f=num(s["fees_usd"]), g=num(s["landed_cost_usd"]), h=num(s["lead_time_days"]), i=num(s["on_time_rate"]),
                           j=int(s["certs_provided"]), k=int(s["certs_required"]), l=int(s["blocking_flags"]), m=int(s["warning_flags"]),
                           n=num(s["price_score"]), o=num(s["delivery_score"]), p=num(s["risk_score"]), q=num(s["compliance_score"]),
                           s=num(s["total_score"]), t=1 if s["ready_to_award"] == "True" else 0, u=int(s["rank"])))
        for f in flags:
            c.execute(text("INSERT INTO flags VALUES (:r,:a,:b,:c,:d,:e,:f,:g,:h,:i,NULL)"),
                      dict(r=rid, a=f["bid_id"], b=f["supplier_id"], c=f["code"], d=f["severity"], e=f["message"], f=f["evidence"],
                           g=f["fix_by"], h=f["raised_by"], i=int(f["review_round"])))
        open_flags = sum(1 for f in flags if f["severity"] in ("block", "warn"))
        c.execute(text("INSERT INTO runs VALUES (:r,:a,:b,:c,:d,:e,:f,:g,:h,:i,:j)"),
                  dict(r=rid, a=st["event_id"], b=st["started_at"], c=now(), d="loaded", e=st["round"], f=open_flags,
                       g=st.get("benchmark_source", ""), h=rfq["bids_due"], i=f"work/runs/{rid}/log.md", j=round((time.time() - st["t0"]) / 60, 1)))
    log(a.run_id, a.actor, "load", f"Approved by {a.approved_by}. Wrote {len(data['bids'])} bids, {len(scores)} scores and {len(flags)} flags "
        f"to the {db.describe(eng)}.", [db.describe(eng)])
    eng.dispose()


def cmd_finish(a):
    st = state(a.run_id)
    same = hash_raw(ROOT / st["event_dir"]) == st["raw_hashes"]
    mins = (time.time() - st["t0"]) / 60
    st["finished_at"] = now()
    save_state(a.run_id, st)
    log(a.run_id, a.actor, "finish", f"Run finished in {mins:.1f} minutes after {st['round']} review round(s). "
                                     f"Raw files unchanged: {'yes' if same else 'NO - investigate'}.")
    if not same:
        sys.exit(3)


def cmd_log(a):
    log(a.run_id, a.actor, a.step, a.message, a.outputs)


def cmd_all(a):
    """Every script step in order, with no agents. Useful for tests; the real workflow is /review-bids."""
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cmd_start(a)
    run_id = buf.getvalue().strip().splitlines()[-1]
    print(buf.getvalue(), end="")
    ns = argparse.Namespace(run_id=run_id, actor="workflow", yes=False, approved_by="")  # load only shows its plan
    for f in (cmd_intake, cmd_benchmark, cmd_check, cmd_score, cmd_verify, cmd_load, cmd_finish):
        f(ns)
    print(run_id)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start"); p.add_argument("event_dir"); p.set_defaults(f=cmd_start)
    p = sub.add_parser("all"); p.add_argument("event_dir"); p.set_defaults(f=cmd_all)
    for name, f in [("intake", cmd_intake), ("benchmark", cmd_benchmark), ("check", cmd_check), ("score", cmd_score),
                    ("verify", cmd_verify), ("load", cmd_load), ("finish", cmd_finish)]:
        p = sub.add_parser(name); p.add_argument("run_id"); p.add_argument("--actor", default="workflow"); p.set_defaults(f=f)
        if name == "load":
            p.add_argument("--yes", action="store_true", help="write to the MySQL database (only after a person approves)")
            p.add_argument("--approved-by", default="", help="who approved the save, for the log (required with --yes)")
    p = sub.add_parser("log"); p.add_argument("run_id"); p.add_argument("--actor", required=True); p.add_argument("--step", required=True)
    p.add_argument("--message", required=True); p.add_argument("--outputs", nargs="*"); p.set_defaults(f=cmd_log)
    a = ap.parse_args()
    for k, v in (("yes", False), ("approved_by", "")):
        if not hasattr(a, k):
            setattr(a, k, v)
    a.f(a)


if __name__ == "__main__":
    main()
