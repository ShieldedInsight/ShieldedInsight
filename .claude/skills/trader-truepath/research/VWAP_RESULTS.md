# VWAP strategies · MES / MNQ · Nov 30 2026

`vwap_lab.py`: all five families, ten variants, rules fixed before the run, nothing tuned.

Setup:
- Session VWAP from the 18:00 ET session start, plus σ bands.
- Signal on the bar's close; entry at the next bar's open, 10:00–15:00 ET.
- Stop / target are brackets. A bar touching both counts as the stop.
- Flat 15:55 ET; at most 3 trades a day.
- Costs: $1.55 per side + 1 tick per side.

Pass rule (set in advance): PF ≥ 1.2 overall, positive in 2024, 2025 AND 2026 (out-of-sample),
at least 100 trades, and not negative on the last 60 days of 5-minute bars.

## Result: nothing passed

Best cells (1h, Jul 2024 – Nov 2026; 5m = Sep 20 – Nov 27 2026):

| Variant | Market | Trades | PF all | 2024 / 2025 / 2026 PF | t | 5m PF (trades) |
|---|---|---|---|---|---|---|
| 5 Trap + weekly & monthly VWAP | MNQ | 110 | 1.24 | 1.49 / 1.20 / 1.18 | 0.80 | 3.69 (12) |
| 3 Reclaim / trap | MNQ | 187 | 1.25 | 1.54 / 1.46 / 1.06 | 1.15 | 1.73 (25) |
| 5 Trap + weekly & monthly VWAP | MES | 133 | 1.15 | 1.39 / 0.81 / 1.72 | 0.57 | 1.99 (16) |
| 1 Pullback · 2R | MNQ | 251 | 1.05 | 1.28 / 0.91 / 1.14 | 0.32 | 0.59 (31) |

The rest lost:
- Pullback to the day's high/low: PF 0.65 / 0.78.
- Breakout & flip: 0.77 / 0.85.
- Band fades at 2SD: 0.66 on MES, about breakeven on MNQ.
- 3SD signals are too rare to judge (2–17 trades).

The closest (MNQ trap with weekly + monthly VWAP) is positive in every year. But it has t 0.80 and
is the best of 40 cells, which is about what chance alone would produce. It is a candidate for a
5-minute Deep Backtest from 2019 (`TruePath_VWAP_Lab.pine`), not for money.

Limits:
- Yahoo data, and hourly bars for the multi-year test (a 1h "candle" is a slow version of these
  setups).
- The 5-minute check covers only ~50 sessions.

## Optimization · reclaim / trap (Nov 30) · `vwap_opt.py`

Grid fixed in advance: filter {none, weekly, weekly + monthly} × target {1, 1.5, 2, 3}R × max
trades a day {1, 3}, so 24 runs per market. Chosen on Jul 2024 – Dec 2025 only.

- MES: all 24 settings lost in-sample (best PF 0.98). Rejected.
- MNQ in-sample: plateau with no filter, 1.5–3R: PF 1.46–1.54, t 1.6–1.7, both years ≥ 1.4. The
  weekly + monthly filter that led the first run was the WORST in-sample (PF 1.01–1.29). Its earlier
  lead was luck.
- Shortlist, then out-of-sample:

| Setting | In-sample PF | 2026 1h | 5m Sep–Nov |
|---|---|---|---|
| no filter · 2R · 1 a day | 1.54 (t 1.72) | 66 tr · PF 1.19 · t 0.52 | 15 tr · PF 1.80 |
| no filter · 2R · 3 a day | 1.49 | 77 tr · PF 1.06 | 25 tr · PF 1.73 |
| weekly · 2R · 3 a day | 1.56 | 61 tr · PF 1.06 | 16 tr · PF 2.57 |

Verdict: it fails the out-of-sample rule (PF ≥ 1.3 with 100+ trades). PF 1.54 → 1.19 is the usual
in-sample shrink. Best candidate for a 5-minute Deep Backtest from 2019 (TruePath_VWAP_Lab.pine:
"3 Reclaim / trap", R 2, max trades a day 1, weekly/monthly switch off). Not for the account.
