"""Measure the proposal's success targets against the latest run of each event.

  Target 2: the system catches at least 90% of the errors planted in the generated bids.
  Target 3: the top-ranked supplier matches Marianne's own manual ranking in at least 4 of 5 events.
  Target 1 (review time) is read from the run logs: minutes per run vs about two days by hand.

    python scripts/evaluate.py            -> prints a table and writes work/evaluation.md

Only this script reads data/answer_key/. The agents never do.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATCH = {"UNIT_PER_CASE": {"UNIT_CONVERTED"}, "HIDDEN_FEE": {"HIDDEN_FEE"}, "MISSING_CERT": {"MISSING_CERT"},
         "ARITHMETIC": {"ARITHMETIC"}, "PRICE_OUTLIER": {"PRICE_HIGH", "PRICE_LOW"}, "LATE_DELIVERY": {"LATE_DELIVERY"},
         "INSTRUCTION_IN_BID": {"INSTRUCTION_IN_BID"}, "CURRENCY": {"CURRENCY_CONVERTED"}, "POOR_HISTORY": {"POOR_HISTORY"},
         "INVALID_VALUE": {"INVALID_VALUE"}}


def latest_runs():
    runs = {}
    for d in sorted((ROOT / "work" / "runs").iterdir()):
        if (d / "scores.csv").exists() and (d / "run.json").exists():
            st = json.loads((d / "run.json").read_text())
            runs[st["event_id"]] = d  # sorted by name, so the last one wins
    return runs


def main():
    runs = latest_runs()
    manual_path = ROOT / "data" / "manual_ranking.csv"
    manual = {}
    if manual_path.exists():
        for r in csv.DictReader(open(manual_path)):
            if r.get("my_top_supplier_id", "").strip():
                manual[r["event_id"]] = r["my_top_supplier_id"].strip()
    rows, planted_total, caught_total, fp_total = [], 0, 0, 0
    by_code = {}
    for ev, d in sorted(runs.items()):
        key_path = ROOT / "data" / "answer_key" / f"{ev}.json"
        if not key_path.exists():
            continue
        key = json.loads(key_path.read_text())
        flags = list(csv.DictReader(open(d / "flags.csv")))
        scores = list(csv.DictReader(open(d / "scores.csv")))
        planted = caught = 0
        missed = []
        for k in key:
            bid_flags = {f["code"] for f in flags if f["supplier_id"] == k["supplier_id"]}
            for p in k["planted"]:
                planted += 1
                hit = bool(MATCH[p["code"]] & bid_flags)
                caught += hit
                c = by_code.setdefault(p["code"], [0, 0])
                c[0] += 1
                c[1] += hit
                if not hit:
                    missed.append(f"{k['file']}: {p['code']} ({p['detail']})")
            expected = set().union(*[MATCH[p["code"]] for p in k["planted"]]) if k["planted"] else set()
            fps = [f for f in flags if f["supplier_id"] == k["supplier_id"] and f["severity"] != "info"
                   and f["code"] not in expected and f["code"] not in {"COULD_NOT_READ", "MISSING_FIELD"}]
            fp_total += len(fps)
        top = next((s for s in scores if s["ready_to_award"] == "True"), None)
        mine = manual.get(ev)
        rows.append({"event": ev, "run": d.name, "planted": planted, "caught": caught, "missed": "; ".join(missed) or "-",
                     "system_top": top["supplier_id"] if top else "none", "manual_top": mine or "(not filled in)",
                     "match": "" if not mine else ("yes" if top and top["supplier_id"] == mine else "no"),
                     "minutes": json.loads((d / "run.json").read_text()).get("finished_at") and _minutes(d)})
        planted_total += planted
        caught_total += caught
    rate = caught_total / planted_total if planted_total else 0
    matched = [r for r in rows if r["match"]]
    lines = ["# Evaluation against the proposal's targets", "",
             f"Runs evaluated: the latest run of each of {len(rows)} events in work/runs/.", "",
             f"**Target 2, catch rate:** {caught_total} of {planted_total} planted errors caught = **{rate:.0%}** (target 90%).",
             f"Flags on bids where the generator planted nothing of that kind (possible false alarms): {fp_total}.", "",
             "| Planted error | Planted | Caught |", "|---|---|---|"]
    lines += [f"| {c} | {v[0]} | {v[1]} |" for c, v in sorted(by_code.items())]
    lines += ["", f"**Target 3, top pick matches Marianne's:** " +
              (f"{sum(r['match'] == 'yes' for r in matched)} of {len(matched)} events (target 4 of 5)." if matched
               else "not measured yet: fill in data/manual_ranking.csv with your own top pick per event, BEFORE looking at the dashboard."),
              "", "| Event | Planted | Caught | Missed | System's top pick | Marianne's top pick | Match | Run minutes |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['event']} | {r['planted']} | {r['caught']} | {r['missed']} | {r['system_top']} | {r['manual_top']} | {r['match']} | {r['minutes']} |" for r in rows]
    lines += ["", "Caution: the generator and the rule checks were written in the same build session, so a high catch rate on generated "
              "errors is expected. Errors planted by hand, by someone who has not read checks.py, are the fairer test."]
    out = "\n".join(lines) + "\n"
    (ROOT / "work" / "evaluation.md").write_text(out)
    print(out)
    return 0 if rate >= 0.9 else 1


def _minutes(d):
    for line in (d / "log.md").read_text().splitlines():
        if "Run finished in" in line:
            return line.split("Run finished in")[1].split("minutes")[0].strip()
    return ""


if __name__ == "__main__":
    sys.exit(main())
