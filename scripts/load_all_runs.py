"""Save the latest run of every event in work/runs/ to the MySQL database in one go.

Use it once, after you get your database login, to fill the database with the runs that already exist.
    python scripts/load_all_runs.py         -> shows what would be saved (nothing is written)
    python scripts/load_all_runs.py --yes --approved-by Marianne   -> saves it, after you have read the list and approved it
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--approved-by", default="")
    ap.add_argument("--include-test", action="store_true", help="also save EV-TEST-* practice events (skipped by default)")
    a = ap.parse_args()
    latest = {}
    for d in sorted((ROOT / "work" / "runs").iterdir()):
        if (d / "scores.csv").exists() and (d / "run.json").exists():
            ev = json.loads((d / "run.json").read_text())["event_id"]
            if ev.startswith("EV-TEST") and not a.include_test:
                continue  # practice events stay out of the database unless asked for
            latest[ev] = d.name
    for ev, run in sorted(latest.items()):
        cmd = [sys.executable, str(ROOT / "scripts" / "bidrun.py"), "load", run] + (["--yes", "--approved-by", a.approved_by] if a.yes else [])
        out = subprocess.run(cmd, capture_output=True, text=True)
        print(f"{ev}: {(out.stdout or out.stderr).strip().splitlines()[0 if a.yes else 0]}")
        if out.returncode:
            sys.exit(out.stderr.strip() or out.stdout.strip())
    if not a.yes:
        print(f"\n{len(latest)} runs listed. Nothing written. Re-run with --yes --approved-by <your name> once you approve.")


if __name__ == "__main__":
    main()
