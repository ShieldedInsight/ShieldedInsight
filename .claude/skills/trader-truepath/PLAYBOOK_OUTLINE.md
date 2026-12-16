# TruePath Market-Phase Playbooks: outline (draft v0, Dec 16 2026)

Idea (user): instead of one strategy for every market, keep three playbooks and rotate by market phase. This outline
uses only what our data shows (`research/regime_study.py` -> `regime_study_output.txt`, `regime_check_2012_17.txt`).
No signal code yet.

## 1. What the data says about phases (15 years, NQ / ES, costs in)

Phase labels known BEFORE the open, thresholds fixed on 2012-21 and never refit:
- VOLATILE: prior VIX close >= 18.03 (70th pct) or ATR14 / ATR100 >= ~1.13 (70th pct). 58% of days since 2018.
- TRENDING: otherwise, 20-day efficiency ratio (Kaufman) >= 0.22. 25% of days.
- CHOPPY: otherwise. 17% of days.

| Finding | Evidence | Meaning for the playbooks |
|---|---|---|
| Breakouts earn their money on VOLATILE days | PF in both 2018-21 and 2022-26: ORB v2.0 1.54 / 1.52, Keltner 1.48 / 1.30, Williams 1.25 / 1.36, NR4 ORB 1.45 / 1.17, NR7 ORB 1.89 / 1.30, opening drive 1.42 / 1.41 | The volatile playbook is the core and is already built |
| TRENDING (calm, directional) days are weaker and inconsistent | ORB v2.0 1.03 / 1.87; only opening drive (1.16 / 1.28) and wide first bar (1.16 / 1.16) hold in both | Smaller size; few strategies qualify |
| CHOPPY days have no reliable edge | Gap fade looked good (1.24 / 1.20) but failed on untouched 2012-17 (0.72); RSI(2) loses in every phase | The choppy playbook is mainly defence |
| The multi-year regime dominates | Every breakout lost in 2012-17, even on volatile days (PF 0.31-0.88) | A slow "edge alive?" monitor matters more than the daily label |
| Multiple testing | 23 strategies x 3 phases = 69 cells; 10 passed, 1 of the surprising ones failed out of sample | Every phase rule must be pre-registered and counted |

## 1b. Can a choppy session be predicted before the open? (`research/chop_predictors.py`)

Choppy session = intraday efficiency |close - open| / 5-min path length in the bottom third (about 30% of days).
Range day = inside day or closes back inside the prior day's range (41% of days since 2018).

| Pre-open measure | Rank correlation with today's efficiency (NQ, 2018-21 / 2022-26) | Choppy-day rate, low vs high third |
|---|---|---|
| ADX14 | +0.02 / -0.01 | 33% vs 29% (2018-21), 26% vs 32% (2022-26): flips |
| Choppiness Index 14 | +0.03 / +0.03 | ~32% vs ~29% |
| ER20, ATR ratio, Bollinger width, NR7 | -0.04 to +0.04 | within 3 points of the base rate |
| VIX | +0.02 / +0.05 | 34-37% when VIX is low vs 29% when high |
| Yesterday's efficiency | -0.09 / -0.10 (ES the same) | 28% after a choppy day vs 34-39% after a trending day |

Conclusion: pre-open indicators barely predict whether TODAY will be choppy (the best, yesterday's efficiency and low
VIX, move the odds from ~30% to ~35%). They do change how breakouts pay (section 1), so they belong in SIZING, not in
switching strategies. Detecting chop has to happen intraday (next study: does the first hour predict the rest of the day?).

## 2. Proposed structure

```
Layer 0  Edge monitor (slow)      rolling 60-trade PF of the live book; < 1.0 -> pause everything (2012-17 protection)
Layer 1  Phase classifier (pre-open, 09:00 ET)   VOLATILE / TRENDING / CHOPPY from VIX, ATR ratio, ER20
Layer 2  Playbook for the phase    which strategies trade and at what size
Layer 3  Prop risk layer           halve near the floor, daily loss limit, flat 15:55 / 16:55
```

| Playbook | Candidates (all MNQ, already coded in Pine or Python) | Default size | Status |
|---|---|---|---|
| VOLATILE | ORB v2.1, NR4 ORB, Keltner, Williams, opening drive | full | Evidence in both periods |
| TRENDING | opening drive, wide first bar; ORB v2.1 at reduced size | reduced | Weak evidence |
| CHOPPY | stand aside, or wide first bar at minimum size; overnight long | minimum / off | No proven edge; research slot |

Overnight long: PF 1.07-1.37 in every phase, uncorrelated; candidate for all playbooks.

## 3. Pass rule for the playbook itself (pre-registered)

The rotation is only adopted if the playbook book beats the current always-on book (v2.1 tilt + NR4 + overnight)
in BOTH 2018-21 and 2022-26 on Sharpe and on the Tradeify Growth 150K pass / fail, with the phase thresholds as
fixed above and every strategy-phase choice counted toward the deflated-Sharpe trial total.

## 4. Open decisions (questions to the user)

1. Phase detection: pre-open only, intraday (first-hour behaviour), or both.
2. Choppy playbook: stand aside, or keep searching for a choppy-day strategy.
3. Rotation style: hard switch (only the phase's strategies trade) or size tilt (all trade, sizes vary by phase).
4. Markets: MNQ only now, or add MES / MGC / others after the TradingView multi-market test.
