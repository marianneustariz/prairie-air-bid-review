# Run EV-2026-02_20261201-043554

Event: EV-2026-02 - Belt loaders for AUS and SAT  
Input folder: `data/raw/events/EV-2026-02`

- **2026-12-01T04:35:54+00:00** · `workflow` · **start**: New run for EV-2026-02 with 6 bid files: S04_mesa.pdf, S05_northwind.xlsx, S07_bluebonnet.xlsx, S08_pecos.pdf, S10_brazos.pdf, S13_llano.xlsx. Fingerprints of every raw file saved so the finish step can prove none changed.  
  outputs: run.json
- **2026-12-01T04:35:54+00:00** · `workflow` · **intake**: Read 6 bids (5 cleanly, 1 with problems). S10_brazos.pdf: No price lines could be read from this file; Currency 'blank' is missing or unknown.  
  outputs: intake.json, intake_table.csv, text/
- **2026-12-01T04:35:54+00:00** · `workflow` · **benchmark**: Compared 1 items with benchmark_ranges_PLACEHOLDER.csv. WARNING: these are placeholder ranges, not public data yet. Run scripts/fetch_benchmarks.py.  
  outputs: benchmark.csv
- **2026-12-01T04:35:54+00:00** · `workflow` · **check**: Round 1: 9 flags (5 blocking, 3 warnings, 1 notes). 2 can go back to intake.  
  outputs: flags_round1.json, flags.csv
- **2026-12-01T04:35:54+00:00** · `workflow` · **score**: Scored 6 bids. Top ready-to-award supplier: Bluebonnet Industrial Supply (score 91.2, landed cost $228,242.07).  
  outputs: scores.csv
- **2026-12-01T04:35:54+00:00** · `workflow` · **verify**: 10 of 10 figure checks passed.  
  outputs: verify_round1.json
- **2026-12-01T04:35:54+00:00** · `workflow` · **finish**: Run finished in 0.0 minutes after 1 review round(s). Raw files unchanged: yes.
- **2026-12-01T11:37:13-06:00** · `workflow` · **load**: Approved by Marianne. Wrote 6 bids, 6 scores and 9 flags to the MySQL database ai_ustariz_ma.  
  outputs: MySQL database ai_ustariz_ma
