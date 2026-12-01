# Run EV-2026-08_20261201-043600

Event: EV-2026-08 - Electric belt loaders, pilot fleet  
Input folder: `data/raw/events/EV-2026-08`

- **2026-12-01T04:36:00+00:00** · `workflow` · **start**: New run for EV-2026-08 with 8 bid files: S01_lone.xlsx, S03_gulf.xlsx, S07_bluebonnet.xlsx, S09_caddo.xlsx, S10_brazos.pdf, S11_panhandle.xlsx, S12_sabine.pdf, S14_comal.pdf. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:36:00+00:00** · `workflow` · **intake**: Read 8 bids (7 cleanly, 1 with problems). S10_brazos.pdf: No price lines could be read from this file; Currency 'blank' is missing or unknown.  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:36:00+00:00** · `workflow` · **benchmark**: Compared 2 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:36:00+00:00** · `workflow` · **check**: Round 1: 9 flags (6 blocking, 3 warnings, 0 notes). 2 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:36:00+00:00** · `workflow` · **score**: Scored 8 bids. Top ready-to-award supplier: Comal Aviation Parts (score 97.5, landed cost $192,276.74).  
  outputs: scores.csv
- **2026-12-01T04:36:00+00:00** · `workflow` · **verify**: 12 of 12 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:36:00+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:37:55-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 8 bids, 8 scores and 9 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
