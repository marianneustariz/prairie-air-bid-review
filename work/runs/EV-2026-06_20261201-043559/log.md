# Run EV-2026-06_20261201-043559

Event: EV-2026-06 - Lavatory service carts  
Input folder: `data/raw/events/EV-2026-06`

- **2026-12-01T04:35:59+00:00** · `workflow` · **start**: New run for EV-2026-06 with 8 bid files: S01_lone.xlsx, S02_redbird.xlsx, S03_gulf.xlsx, S04_mesa.pdf, S06_trinity.pdf, S07_bluebonnet.xlsx, S08_pecos.pdf, S11_panhandle.xlsx. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:35:59+00:00** · `workflow` · **intake**: Read 8 bids (8 cleanly, 0 with problems).  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:35:59+00:00** · `workflow` · **benchmark**: Compared 1 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:35:59+00:00** · `workflow` · **check**: Round 1: 3 flags (1 blocking, 2 warnings, 0 notes). 0 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:35:59+00:00** · `workflow` · **score**: Scored 8 bids. Top ready-to-award supplier: Trinity Ramp Solutions (score 97.2, landed cost $66,407.25).  
  outputs: scores.csv
- **2026-12-01T04:35:59+00:00** · `workflow` · **verify**: 13 of 13 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:35:59+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:37:41-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 8 bids, 8 scores and 3 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
