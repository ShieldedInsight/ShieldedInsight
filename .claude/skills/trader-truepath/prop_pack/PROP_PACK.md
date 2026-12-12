# TruePath Prop Pack: strategies that pass more than 50% of prop evaluations

_Dec 12 2026. Research, not advice. Every number comes from Monte Carlo simulation on MNQ / MES 5-minute data,
after costs. Check every result in TradingView and paper trade before buying an evaluation._

## Files in this folder

| File | What it is | How to test it in TradingView |
|---|---|---|
| `TruePath_ML_v2.1.pine` | **ORB v2.0** (the ML-filtered opening-range breakout) plus the new "Halve risk near the floor" option | MNQ1! 5-min. Inputs: Account Plan (or Custom), Risk per Trade, displacement risk, Halve risk near the floor |
| `TruePath_Prop_Pack_v1.0.pine` | Six add-on strategies, picked from a **Strategy** dropdown | MNQ1! 5-min (MES1! for the MES inside day + NR4) |

**Combos** are two or more of these strategies run together on one account. In TradingView, add each strategy to its own
chart with the risk shown, then add their results together. The combo's numbers below come from the combined daily P&L.

## Account rules used

No consistency rule and an end-of-day trailing drawdown that locks at the starting balance, as you specified. Other rules
are from third-party summaries, so check them against the firm's current rules.

| Account | Target | EOD drawdown | Payout requirement | Payout size | Split |
|---|---|---|---|---|---|
| Tradeify Select 50K | $3,000 | $2,000 | 5 winning days ≥ $150 | 50% of profit, max $1,250 | 90% (assumed) |
| Tradeify 150K | $9,000 | $4,500 | 5 winning days ≥ $250 | 50% of profit, max $3,000 (assumed) | 90% (assumed) |
| Lucid Flex 50K | $3,000 | $2,000 | 5 profitable days ≥ $150 | 50% of profit, max $2,000 | 90% |
| Lucid Flex 150K | $9,000 | $4,500 | 5 profitable days ≥ $250 | 50% of profit, max $3,000 | 90% |

## How to read the tables

- **Rules:**
  - **FAST:** the setting with the best pass rate whose median days to pass is 30 or less.
  - **ROBUST:** the setting with the widest gap between pass and fail rates (pass must be above 50%).
- **Pass / Fail:** share of evaluations that hit the target or the floor. The rest were still open after 150 trading days.
- **Median days:** median trading days to pass.
- **Expected payout:** average take-home per evaluation bought, failures counted as $0. The funded account keeps
  trading and withdrawing every payout until it is blown, for up to 250 trading days (about one year). Not net of the
  evaluation fee.
- **Payouts:** average number of payouts per funded account.
- **Blown within a year:** share of funded accounts blown within the year.
- **2018-21 stress:** the same setting replayed on 2018-21 market days, a weaker period for these strategies.

## Tradeify 50K

| Strategy | Rule | Risk per trade | Halve near floor | Pass | Fail | Median days | Reached a payout | **Expected payout** | Payouts | Blown within a year | 2018-21 stress pass / fail / payout |
|---|---|---|---|---|---|---|---|---|---|---|---|
| COMBO ORB v2.0 + NR4 ORB (MNQ) | ROBUST | $300 on each of the two | yes | 61% | 13% | 80 | 56% | **$1,775** | 4.4 | 62% | 53% / 31% / $1,166 |
| COMBO ORB v2.0 + NR4 ORB (MNQ) | FAST | $700 on each of the two | no | 55% | 45% | 24 | 36% | **$1,691** | 3.0 | 85% | 47% / 53% / $1,192 |
| ORB v2.0 (ML filter, MNQ) | FAST | $1,000 | no | 56% | 44% | 23 | 34% | **$1,672** | 2.8 | 72% | 42% / 58% / $738 |
| ORB v2.0 (ML filter, MNQ) | ROBUST | $400 | yes | 56% | 9% | 78 | 51% | **$1,480** | 3.7 | 39% | 38% / 28% / $664 |
| COMBO 8-edge book (equal weight) | FAST | book scale $1,500 (each of 8 components ≈ $188) | no | 53% | 47% | 29 | 39% | **$1,419** | 2.9 | 96% | 50% / 50% / $1,455 |
| COMBO 8-edge book (equal weight) | ROBUST | book scale $800 (each of 8 components ≈ $100) | yes | 54% | 13% | 72 | 49% | **$1,369** | 4.4 | 61% | 58% / 24% / $1,484 |

## Lucid 50K

| Strategy | Rule | Risk per trade | Halve near floor | Pass | Fail | Median days | Reached a payout | **Expected payout** | Payouts | Blown within a year | 2018-21 stress pass / fail / payout |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ORB v2.0 (ML filter, MNQ) | FAST | $1,000 | no | 56% | 44% | 23 | 34% | **$2,123** | 2.4 | 81% | 42% / 58% / $906 |
| COMBO ORB v2.0 + NR4 ORB (MNQ) | ROBUST | $300 on each of the two | yes | 61% | 13% | 80 | 56% | **$1,792** | 4.3 | 63% | 53% / 31% / $1,170 |
| COMBO ORB v2.0 + NR4 ORB (MNQ) | FAST | $700 on each of the two | no | 55% | 45% | 24 | 36% | **$1,768** | 2.3 | 94% | 47% / 53% / $1,213 |
| ORB v2.0 (ML filter, MNQ) | ROBUST | $400 | yes | 56% | 9% | 78 | 51% | **$1,535** | 3.6 | 41% | 38% / 28% / $675 |
| COMBO 8-edge book (equal weight) | ROBUST | book scale $800 (each of 8 components ≈ $100) | yes | 54% | 13% | 72 | 49% | **$1,364** | 4.3 | 62% | 58% / 24% / $1,475 |
| COMBO 8-edge book (equal weight) | FAST | book scale $1,500 (each of 8 components ≈ $188) | no | 53% | 47% | 29 | 39% | **$1,298** | 2.3 | 99% | 50% / 50% / $1,319 |

## Tradeify 150K

| Strategy | Rule | Risk per trade | Halve near floor | Pass | Fail | Median days | Reached a payout | **Expected payout** | Payouts | Blown within a year | 2018-21 stress pass / fail / payout |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ORB v2.0 (ML filter, MNQ) | ROBUST | $1,000 | no | 52% | 21% | 93 | 45% | **$3,591** | 3.7 | 72% | 35% / 46% / $1,456 |
| COMBO ORB v2.0 + NR4 ORB (MNQ) | ROBUST | $800 on each of the two | yes | 50% | 16% | 87 | 46% | **$3,266** | 4.7 | 69% | 42% / 35% / $2,047 |
| COMBO 8-edge book (equal weight) | ROBUST | book scale $2,600 (each of 8 components ≈ $325) | yes | 51% | 34% | 68 | 45% | **$2,957** | 4.2 | 92% | 51% / 44% / $2,766 |

## Lucid 150K

| Strategy | Rule | Risk per trade | Halve near floor | Pass | Fail | Median days | Reached a payout | **Expected payout** | Payouts | Blown within a year | 2018-21 stress pass / fail / payout |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ORB v2.0 (ML filter, MNQ) | ROBUST | $1,000 | no | 52% | 21% | 93 | 45% | **$3,591** | 3.7 | 72% | 35% / 46% / $1,456 |
| COMBO ORB v2.0 + NR4 ORB (MNQ) | ROBUST | $800 on each of the two | yes | 50% | 16% | 87 | 46% | **$3,266** | 4.7 | 69% | 42% / 35% / $2,047 |
| COMBO 8-edge book (equal weight) | ROBUST | book scale $2,600 (each of 8 components ≈ $325) | yes | 51% | 34% | 68 | 45% | **$2,957** | 4.2 | 92% | 51% / 44% / $2,766 |

## Which account type fits each strategy

| Account type | Best fit | Why |
|---|---|---|
| **50K, speed (Tradeify or Lucid)** | ORB v2.0 FAST ($1,000 risk), or ORB v2.0 + NR4 FAST ($700 each) | Median 23-24 days to pass, pass rate about 55%. About 44% of evaluations fail, so buy several small evaluations. Lucid's higher payout cap ($2,000) makes the same trades worth more: ORB v2.0 FAST pays an expected $2,123 per evaluation at Lucid vs $1,672 at Tradeify. |
| **50K, survival (Tradeify or Lucid)** | ORB v2.0 + NR4 ROBUST ($300 each, halve near the floor) | Highest pass rate (61%) and only 13% fail; 56% reach a payout. Median 80 days to pass. It held up best in the 2018-21 stress test (53% / 31%). |
| **150K, Tradeify or Lucid ($4,500 drawdown)** | ORB v2.0 ROBUST ($1,000), v2.0 + NR4 ROBUST ($800 each, halve), 8-edge book ROBUST | Pass rate 50-52% and median 68-93 days. The highest expected payouts here ($2,957-3,591 per evaluation), but slow. No setting passes in under 30 days on a $4.5K drawdown. |
| **150K with a wider drawdown ($7,500)** | ORB v2.0 + NR4 at $2,200 each, halve near the floor | The only setting that met every requirement (62% pass / 37% fail, 27 days, 2018-21 stress 53%). See `research/prop_150k_output.txt`. Tradeify and Lucid do not offer this drawdown under these rules; check other firms. |
| Any account with a daily loss limit or a consistency rule | Use lower risk | Not modelled. Large single days would break a 40-50% consistency rule. |

## Strategy reference: rules and standalone results

Standalone results: MNQ 5-min, 2018-26, after costs, $400 risk. Pine: v2.1 = `TruePath_ML_v2.1.pine`;
Pack = `TruePath_Prop_Pack_v1.0.pine`.

| Strategy (Pine) | Rules | PF 2018-21 / 2022-26 | Net / max DD | Passes > 50% alone? |
|---|---|---|---|---|
| **ORB v2.0** (v2.1) | 09:00-10:00 range, opening-candle side, first break on that side, stop at the other edge, 3R, flat 15:55; trade only the ML top-40% days; $600 on displacement days | 1.28 / 1.54 | +$39.9K / -$5.1K | **yes** |
| **NR4 + 30-min ORB** (Pack) | Only after the narrowest range of the last 4 days; 09:30-10:00 range; first break either side 10:00-15:00; stop at the other side; 2R | 1.34 / 1.27 | +$21.4K / -$2.5K | no (combo part) |
| **Williams volatility breakout** (Pack) | Stop entries at the RTH open ± 0.4 × yesterday's RTH range from 09:35; stop at the open; exit 15:55 | 1.21 / 1.20 | +$58.1K / -$7.0K | no (combo part) |
| **Keltner breakout, 15-min** (Pack) | 15-min close outside EMA20 ± 2.5 × ATR14 between 10:00 and 15:00; enter the next bar; stop at the EMA; exit 15:55 | 1.23 / 1.25 | +$31.4K / -$4.3K | no (combo part) |
| **Opening drive** (Pack) | 09:30-10:00 move ≥ 0.4 × ADR(14): enter at 10:00 in that direction; stop at the 30-min range midpoint; exit 15:55 | 1.38 / 1.30 | +$26.6K / -$5.4K | no (combo part) |
| **Wide first 15-min bar** (Pack) | 09:30-09:45 range ≥ 0.3 × ADR and close in its top / bottom 25%: enter at 09:45; stop at the range's other end; 1.5R | 1.16 / 1.12 | +$17.4K / -$5.9K | no (combo part) |
| **Inside day + NR4 ORB** (Pack) | Yesterday was an inside day and the NR4: 30-min ORB, 2R | 2.19 / 1.15 (50 trades each) | +$7.5K / -$1.5K | no (combo part) |
| MES inside day + NR4 ORB (Pack on MES1!) | Same rules on MES | 1.32 / 1.10 | +$4.0K / -$2.6K | no (combo part) |

The **8-edge book** is all eight rows at equal weight: book scale ÷ 8 risk on each strategy.

## Caveats
- The edge exists from 2018 onward. Every strategy here lost money in 2012-17, so a return to that kind of market is the
  main risk.
- The add-on strategies were shortlisted after looking at data that included 2022-26. Their settings were then chosen on
  2018-21 only, but 2022-26 is not fully unseen for them.
- These are simulations. Account rules come from third-party sites. Daily loss limits, consistency rules, the evaluation
  fee and taxes are not included.
- Pine vs Python: small differences are expected (OCA stop entries, target re-anchoring, early-close days). A trade count
  within about 5% and a similar profit factor confirm the port.

## Key-Level ORB (added Dec 12 2026) · `research/level_orb.py`, `level_prop.py`, `level_prop2.py`
Key levels: prior-day RTH high/low, overnight (18:00-09:30) high/low, prior-week high/low. "Room" = the nearest level ahead
of the ORB entry is at least 1 range (1R) away.

| MNQ, after costs | 2018-21 PF | 2022-26 PF | 2022-26 net / max DD |
|---|---|---|---|
| ORB v2.0 | 1.28 | 1.54 | +$26.3K / -$2.3K |
| v2.0, room days only (skip the rest) | 1.36 | **1.75** | +$13.8K / -$1.7K |
| **v2.0 with key-level tilt (x1.25 room, x0.75 blocked)** | 1.29 | 1.59 | +$26.6K / -$2.3K |
| v2.0 + NR4 | 1.31 | 1.43 | +$35.5K / -$3.6K |
| **v2.0 tilt + NR4** | 1.32 | 1.45 | +$35.8K / -$3.6K |

Skipping blocked days raises PF but halves the trades, and the blocked trades still made money (PF 1.42), so it
passes fewer prop evaluations. The tilt keeps every trade and is slightly better in both periods.

Prop fit (EOD DD, no consistency; stress = 2018-21):

| Account | Strategy | Rule | Risk | Halve | Pass / fail | Median days | Reached payout | E[payout] | Stress pass / fail |
|---|---|---|---|---|---|---|---|---|---|
| Tradeify / Lucid 50K | v2.0 tilt + NR4 | **ROBUST** | $300 each | yes | **61% / 12%** | 81 | 57% | $1,826 (Tradeify) | 54% / 31% |
| Tradeify / Lucid 50K | v2.0 tilt + NR4 | FAST | $700 each | no | 56% / 44% | 24 | 37% | $1,757 | 49% / 51% |
| Tradeify / Lucid 50K | v2.0 tilt | ROBUST | $400 | yes | 58% / 8% | 82 | 54% | $1,602 | 40% / 27% |
| Lucid / Tradeify 150K | v2.0 tilt | ROBUST | $1,200 | yes | 54% / 20% | 80 | 47% | $3,807 | 36% / 45% |
| Lucid / Tradeify 150K | v2.0 tilt + NR4 | ROBUST | $800 each | yes | 51% / 14% | 87 | 47% | $3,407 | 45% / 34% |

Pine: `TruePath_ML_v2.1.pine` → Prop group → "Key-level size tilt" ON (Room x1.25, Blocked x0.75, Room Needed 1.0).
NR4 ORB: `TruePath_Prop_Pack_v1.0.pine` (unchanged, no tilt).
MES: no key-level filter or tilt helped (base PF 0.95 in 2018-21); not recommended.

## Three-leg book: Key-Level ORB + NR4 + Overnight long (added Dec 12 2026)
Overnight leg: `TruePath_Overnight_v1.0.pine` (MNQ, buy at the 18:00 session open, stop 0.5 x 20-session average range,
out before 09:30). Its daily P&L has 0.00 correlation with the ORB legs, so it smooths the book (Sharpe 1.55 -> 1.72 in 2022-26).

| 50K (Tradeify / Lucid) | ORB legs risk | Overnight risk | Halve | Pass / fail | Median days | Reached payout | E[payout] | 2018-21 pass / fail |
|---|---|---|---|---|---|---|---|---|
| **FAST** | $600 each | $300 | no | **58% / 42%** | **28** | 43% | $2,059 | 48% / 52% |
| **ROBUST** | $300 each | $150 | yes | **65% / 14%** | 77 | 60% | $2,112 | 55% / 32% |
| 150K ROBUST | $800 each | $400 | yes | 54% / 17% | 82 | 51% | $4,025 | 45% / 38% |

Live sizing note: at 2026 volatility 1 MNQ on the overnight leg risks ~$514 (10-90%: $381-$730), so a $300 cap skips most
nights. Tradeable versions: FAST = ORB legs $600 each + overnight capped at $650 (1 MNQ most nights, weight ~0.85, inside the
tested 0.5-1.0 plateau: ~58% pass / 42% fail, 28-30 d). ROBUST = the two ORB legs only ($300 each, halve ON): 61% / 12%.
Caveat: the overnight leg is long-only Nasdaq overnight exposure; it lost in 2012-17 and depends on the post-2018 market.
