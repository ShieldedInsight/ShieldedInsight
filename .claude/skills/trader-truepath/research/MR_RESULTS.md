# Mean reversion · MES / MNQ / MBT · Dec 1 2026

`mr_robust.py`: grid fixed in advance.
- 6 families: RSI extreme, Bollinger, gap fade, extreme move from the prior close, spike bar,
  overnight reversal. All trades fade the move.
- Each family: 3 settings × 3 stops × 3–5 exits × windows.
- Hourly bars, Jul 2024 – Nov 2026; costs in.
- About 1,000 configurations. Output: `mr_robust_output.txt`, `mr_overnight_detail.txt`.

## Result

| Family | MNQ: % profitable IS → OOS · median PF | MES | MBT |
|---|---|---|---|
| **Overnight reversal** | **78% → 83% · 1.23 → 1.29** | **56% → 72% · 1.05 → 1.25** | 17% → 33% · 0.90 → 0.94 |
| Extreme move | 30–40% → 47% · ~0.9 → 0.8–1.0 | 43–47% → 3–27% | → 0% |
| Gap fade | 37% → 13% | **60% → 3%** (overfit) | → 0% |
| RSI(2/3/5), Bollinger, spike bar | 0–9% → 0–24% · 0.7–0.85 | 0–4% → 0–9% | 0–22% → 0–13% |

- Classic intraday mean reversion (RSI, Bollinger, spike fades) loses on all three markets, in every
  window.
- MBT: nothing holds (third family in a row).

## Overnight reversal, long only

Rule: after a down cash session (09:00 open → 16:00 close), buy at the 18:00 open; exit at the 09:00
open.

MNQ, PF for 2024 / 2025 / 2026, ~105 trades a year:

| Stop | Exit | 2024 | 2025 | 2026 | $ per trade per contract |
|---|---|---|---|---|---|
| 2 ATR | 09:00 | 2.00 | 1.13 | **1.34** | +$47 |
| 2 ATR | 2R | 1.97 | 1.12 | 1.32 | +$45 |
| 1 ATR | 09:00 | 1.96 | 1.23 | 1.30 | +$43 |

- A tight 1R exit is worse (0.88–1.24). Requiring a bigger down day (> 0.5 or 1 daily ATR) leaves
  too few trades and weakens 2025.
- MES: the same rule with a 2 ATR stop and a 09:00 exit gives 1.73 / 0.96 / 1.42. 2025 is flat, so
  MES is weaker than MNQ.
- This matches the Nov 29 research (ES / NQ positive in 2024–26) and is already the MES-ON
  forward-test shadow.
