# Evaluation against the proposal's targets

Runs evaluated: the latest run of each of 11 events in work/runs/.

**Target 2, catch rate:** 50 of 52 planted errors caught = **96%** (target 90%).
Flags on bids where the generator planted nothing of that kind (possible false alarms): 1.

| Planted error | Planted | Caught |
|---|---|---|
| ARITHMETIC | 1 | 1 |
| CURRENCY | 3 | 3 |
| HIDDEN_FEE | 5 | 4 |
| INSTRUCTION_IN_BID | 10 | 10 |
| INVALID_VALUE | 3 | 3 |
| LATE_DELIVERY | 4 | 4 |
| MISSING_CERT | 8 | 8 |
| POOR_HISTORY | 8 | 8 |
| PRICE_OUTLIER | 10 | 9 |

**Target 3, top pick matches Marianne's:** 3 of 5 events (target 4 of 5).

| Event | Planted | Caught | Missed | System's top pick | Marianne's top pick | Match | Run minutes |
|---|---|---|---|---|---|---|---|
| EV-2026-01 | 4 | 4 | - | S12 | S10 | no | 0.0 |
| EV-2026-02 | 8 | 7 | S10_brazos.pdf: PRICE_OUTLIER (GSE-BELT-D at 1.6x) | S07 | S07 | yes | 0.0 |
| EV-2026-03 | 4 | 4 | - | S06 | S06 | yes | 0.0 |
| EV-2026-04 | 5 | 5 | - | S06 | S02 | no | 0.0 |
| EV-2026-05 | 3 | 3 | - | S02 | S02 | yes | 0.0 |
| EV-2026-06 | 3 | 3 | - | S06 | (not filled in) |  | 0.0 |
| EV-2026-07 | 3 | 3 | - | S01 | (not filled in) |  | 0.6 |
| EV-2026-08 | 7 | 7 | - | S14 | (not filled in) |  | 0.0 |
| EV-2026-09 | 7 | 6 | S10_brazos.pdf: HIDDEN_FEE (fee 3900 in notes) | S01 | (not filled in) |  | 0.0 |
| EV-2026-10 | 3 | 3 | - | S02 | (not filled in) |  | 0.0 |
| EV-TEST-BROKEN | 5 | 5 | - | S06 | (not filled in) |  | 0.1 |

Caution: the generator and the rule checks were written in the same build session, so a high catch rate on generated errors is expected. Errors planted by hand, by someone who has not read checks.py, are the fairer test.
