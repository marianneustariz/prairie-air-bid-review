# Run EV-2026-09_20261201-043601

Event: EV-2026-09 - Passenger stairs for remote stands  
Input folder: `data/raw/events/EV-2026-09`

- **2026-12-01T04:36:01+00:00** · `workflow` · **start**: New run for EV-2026-09 with 5 bid files: S01_lone.xlsx, S02_redbird.xlsx, S09_caddo.xlsx, S10_brazos.pdf, S13_llano.xlsx. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:36:01+00:00** · `workflow` · **intake**: Read 5 bids (4 cleanly, 1 with problems). S10_brazos.pdf: No price lines could be read from this file; Currency 'blank' is missing or unknown.  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:36:01+00:00** · `workflow` · **benchmark**: Compared 1 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:36:01+00:00** · `workflow` · **check**: Round 1: 7 flags (5 blocking, 2 warnings, 0 notes). 2 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:36:01+00:00** · `workflow` · **score**: Scored 5 bids. Top ready-to-award supplier: Lone Star Ground Systems (score 91.7, landed cost $118,243.24).  
  outputs: scores.csv
- **2026-12-01T04:36:01+00:00** · `workflow` · **verify**: 9 of 9 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:36:01+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:38:02-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 5 bids, 5 scores and 7 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
