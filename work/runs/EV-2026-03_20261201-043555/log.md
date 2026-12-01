# Run EV-2026-03_20261201-043555

Event: EV-2026-03 - Ground power units, DFW gates C1-C8  
Input folder: `data/raw/events/EV-2026-03`

- **2026-12-01T04:35:55+00:00** · `workflow` · **start**: New run for EV-2026-03 with 6 bid files: S02_redbird.xlsx, S05_northwind.xlsx, S06_trinity.pdf, S07_bluebonnet.xlsx, S12_sabine.pdf, S13_llano.xlsx. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:35:55+00:00** · `workflow` · **intake**: Read 6 bids (6 cleanly, 0 with problems).  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:35:55+00:00** · `workflow` · **benchmark**: Compared 1 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:35:55+00:00** · `workflow` · **check**: Round 1: 4 flags (2 blocking, 1 warnings, 1 notes). 0 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:35:55+00:00** · `workflow` · **score**: Scored 6 bids. Top ready-to-award supplier: Trinity Ramp Solutions (score 98.8, landed cost $296,436.72).  
  outputs: scores.csv
- **2026-12-01T04:35:55+00:00** · `workflow` · **verify**: 11 of 11 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:35:56+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:37:20-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 6 bids, 6 scores and 4 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
