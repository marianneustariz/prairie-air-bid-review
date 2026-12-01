# Prairie Air Supplier Bid Review Agent

**New here? Follow [START_HERE.md](START_HERE.md) step by step.**

AI in Business final project, Marianne Ustariz. Prairie Air, Dana and every supplier are fictional; all bid data is generated.

**The user.** Dana is a procurement analyst at Prairie Air, a small regional airline in Dallas (40 jets, a procurement team of three).
She runs about 25 sourcing events a year. Today she copies 5 to 8 supplier bids (PDF and Excel, all in different layouts) into one
spreadsheet by hand, converts units and scores each supplier herself: about two days per event, and mistakes slip through
(a delivery fee in a footnote, a price per case instead of per unit).

**What this does.** One command reads a folder of bids into one standard table, checks prices against benchmarks, flags hidden
charges, missing documents, late delivery, bad arithmetic and suspicious prices, scores and ranks the suppliers, has a reviewer
agent recheck every figure, stores everything in a database, and shows Dana a shortlist with the reason behind every flag.

![How it fits together](docs/architecture.png)

## Set up (once)

See [START_HERE.md](START_HERE.md): install the packages, put the class MySQL login in `.env` and
`.streamlit/secrets.toml` (copied from the `.example` files), and check it with `python scripts/check_cloud_db.py`.
The project uses only the class MySQL database; there is no local database file.

## Run the workflow

In Claude Code, from this folder:

```
/review-bids data/raw/events/EV-2026-07
```

The command (`.claude/commands/review-bids.md`) runs the scripts and hands the judgment steps to four agents
(`.claude/agents/`): **bid-intake**, **price-benchmark**, **bid-scoring** and **bid-reviewer**. The reviewer can send bids back to
intake; the loop stops after 3 rounds at most. Each run writes everything to `work/runs/<RUN_ID>/`, including `log.md`
(every step, who did it, what it found).

Without agents, for a quick test: `python scripts/bidrun.py all data/raw/events/EV-2026-07` (it shows what it would save but doesn't save).

Saving to the database always needs a person's yes: `/review-bids` asks you, and the script needs `--yes --approved-by <name>`.

When a new bid folder arrives, put it in `data/raw/events/<NEW-ID>/` (with `rfq.json` and `bids/`) and run the command on it:
the dashboard picks up the new event.

## Open the dashboard

```bash
streamlit run app/dashboard.py
```

Then go to http://localhost:8501 and pick an event in the sidebar. What Dana sees, top to bottom: the recommended supplier
and its total cost, the shortlist, a chart of each supplier's total cost against the benchmark, the flags with their evidence,
and a line on what the data can't tell her. The data date is under the title.

## Check the results

```bash
python scripts/evaluate.py
```

Compares the latest run of each event with `data/answer_key/` (the errors the generator planted; agents never read it) and with
`data/manual_ranking.csv` (Marianne's own top pick per event, filled in by hand). Writes `work/evaluation.md`.

## Folders

| Path | What it is |
|---|---|
| `data/raw/` | Inputs, never edited: `events/<ID>/rfq.json` + `bids/`, `suppliers/supplier_history.csv`, `benchmarks/` |
| `data/answer_key/` | Planted errors per event, for `evaluate.py` only |
| `bidreview/` | intake, checks, scoring, database code |
| `scripts/bidrun.py` | One command per workflow step, and the run log |
| `scripts/generate_data.py` | Makes the fictional events, bids and history |
| `scripts/evaluate.py`, `fetch_benchmarks.py` | Evaluation, public benchmarks |
| `scripts/check_cloud_db.py`, `load_all_runs.py`, `check_before_push.py` | Database login check and password change, save existing runs, check before GitHub |
| `app/dashboard.py` | Streamlit dashboard |
| `config/settings.json` | Business rules: weights, thresholds, exchange rates |
| `work/runs/` | One folder per run: log, outputs of each step, dashboard screenshot |
| `CLAUDE.md`, `.claude/` | Rules for the agents, the slash command and the four agents |
| `decisions.md` | Main choices and why |

## Online dashboard

Following the professor's feedback, the data lives in the class MySQL database, so the same dashboard can run on
Streamlit Community Cloud and Dana opens it from a link. Steps: START_HERE.md, part 9.

## Rules this project follows

No real people's data, no employer data, no keys in the project. Agents never send, post, publish or spend: writing to the cloud
database, pushing to GitHub or contacting a supplier needs a person's yes.
