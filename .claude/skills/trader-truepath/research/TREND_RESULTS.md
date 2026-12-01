# Trend following · MES / MNQ / MBT · Dec 1 2026

`trend_robust.py`: grid fixed in advance.
- 6 families: EMA cross, Donchian, MTF alignment, TS momentum, Supertrend, Double Supertrend.
- Each family: 3 settings × 3 stops (1 ATR, 2 ATR, 5-bar swing) × 5 exits (2R, 3R, opposite signal,
  3-ATR trail, end of day) × 2 windows (RTH / full session).
- Hourly bars, Jul 2024 – Nov 2026; in-sample before 2026, out-of-sample 2026; costs in.
- About 1,600 configurations. Full output: `trend_robust_output.txt`, `trend_detail_output.txt`.

## What holds up

| Family · window | MNQ: % of configs profitable IS / OOS · median PF IS / OOS · IS→OOS rank r |
|---|---|
| **Supertrend · RTH** | **93% / 100% · 1.30 / 1.37 · +0.82** |
| **Double Supertrend · RTH** | **98% / 100% · 1.25 / 1.23 · +0.15** |
| MTF alignment · RTH | 91% / 98% · 1.11 / 1.20 · −0.14 |
| TS momentum · full | 93% / 78% · 1.12 / 1.04 |
| EMA cross · RTH | 53% / **0%** · 1.11 / 0.69 (fails) |

- MES: the same families are weaker (Supertrend RTH 82% / 89%, median 1.10 / 1.12).
- MBT: every family fails out-of-sample (0–24% of configs profitable in 2026).
- The full session is worse than RTH for almost every family on MES / MNQ.

## The edge is on the short side

- MNQ Supertrend plateau by side and year (PF):
  - longs: 0.67 / 1.13 / 0.82
  - shorts: 1.48 / 1.41 / 2.10
- Double Supertrend:
  - longs: 0.60 / 1.26 / 0.82
  - shorts: 1.88 / 1.34 / 1.78
- The long side of every trend family loses in 2024 and 2026.
- By quarter (MNQ Supertrend ×3, short side): profitable in 8 of 10 quarters, including UP quarters
  (2024Q4 NQ +6.4%, 2025Q3 +9.5%). It lost only in the two strongest rallies (2025Q2 +16.7%, 2026Q2
  +26.1%). 2026 is not just the Oct–Nov drop: 2026Q1 4.74 and 2026Q3 4.29.
- In-sample, ×3 multipliers beat ×2 on MNQ (shorts 1.4–2.15 vs 1.0–1.25), and this held
  out-of-sample.
- Same pattern as the ORB exports (MES shorts PF 1.30 vs longs 0.86): intraday sell-offs follow
  through; intraday rallies fade.
- Caution:
  - About 40–60 short trades a year per setting, so 2026 alone is under 100 trades.
  - The pooled t-stats in the detail file count near-identical trades 45 times. Ignore them.
  - Tries on trend so far: about 1,600 configurations.

Candidate (subject to a 5-minute Deep Backtest from 2019): MNQ, Supertrend ATR 10–14 × 3, RTH
(entries 10:00–15:00, flat 15:55), SHORT only, stop 2 ATR or 5-bar swing, exit 2R / 3R / opposite
flip. MES as a shadow. MBT excluded.
