# Run EV-2026-01_20261201-043553

Event: EV-2026-01 - Electric baggage tugs for DFW ramp  
Input folder: `data/raw/events/EV-2026-01`

- **2026-12-01T04:35:53+00:00** · `workflow` · **start**: New run for EV-2026-01 with 7 bid files: S01_lone.xlsx, S02_redbird.xlsx, S04_mesa.pdf, S06_trinity.pdf, S07_bluebonnet.xlsx, S10_brazos.pdf, S12_sabine.pdf. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:35:53+00:00** · `workflow` · **intake**: Read 7 bids (6 cleanly, 1 with problems). S10_brazos.pdf: No price lines could be read from this file; Currency 'blank' is missing or unknown.  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:35:53+00:00** · `workflow` · **benchmark**: Compared 2 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:35:53+00:00** · `workflow` · **check**: Round 1: 6 flags (5 blocking, 1 warnings, 0 notes). 2 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:35:53+00:00** · `workflow` · **score**: Scored 7 bids. Top ready-to-award supplier: Sabine Safety Wholesale (score 90.3, landed cost $264,509.92).  
  outputs: scores.csv
- **2026-12-01T04:35:53+00:00** · `workflow` · **verify**: 11 of 11 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:35:53+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:37:07-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 7 bids, 7 scores and 6 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
