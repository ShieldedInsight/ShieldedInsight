# TruePath prediction markets: strategy review and next-quarter proposal

Prepared Dec 14, 2026. All numbers come from this repository's paper books:

- `trader/predict/paper_account.json`, the main account, active since Dec 2.
- `trader/predict/copy_account.json`, the copy book, active since Dec 9.

Both books are paper money. Where a figure comes from published research, the source is cited at the end. Where something isn't known yet, this document says so rather than estimating it.

---

## 1. What we ran, and what happened

| Book | Strategy | Closed | Realized P&L | Notes |
|---|---|---|---|---|
| Main | Cross-venue / price-sum arbitrage baskets | 2 baskets (4 legs) | +$0.93 | Fed Dec: +$0.22 on $49.78. TIME POY: +$0.71 on $97.29. |
| Main | Longshot fade (buy NO at about 94–96¢) | 2 | +$2.64 | TIME/Trump: +$1.58 on $25.02. Fed +50bp: +$1.06 on $25.01. |
| Main | Open positions | 4 | marked about −$5 | T0003 BTC $40k NO and T0004 Rubio NO (fades); T0007/T0008 Jan Fed basket. |
| Copy | Copy the most "consistent" top-10 wallet (0x2c33…0563) | 165 | **−$816.34** | 7 positions open; about $834 of the $1,000 start lost overall. |

Main account: +$3.57 realized, about −$0.4 total. Copy book: −$834 total.

---

## 2. What went wrong: the copy book

### 2.1 Over 60% of the loss came from one defect: buying at about 0¢

| Entry price | n | Wins | P&L |
|---|---|---|---|
| < 3¢ | 24 | **0** | **−$504.00** |
| 3¢ and above | 141 | 67 | −$312.34 |

All 24 sub-3¢ entries happened after the leader had paid 8–39¢. The price had collapsed because the game had effectively been decided against that side. The book still bought, for two reasons:

- the 3–97¢ range check is applied to the **leader's** price, not to ours;
- the A+ override lets a trade through no matter how far the price has moved **against** the leader.

This is a code defect, not a strategy finding. Fixing it alone would have cut the book's realized loss by 62%.

### 2.2 Even without that defect, copying showed no skill

The 141 remaining trades won 67 times. The market prices we paid implied **71.2 expected wins** (the sum of entry prices):

- z = −0.76, so the result is no better than chance;
- mean P&L per trade over all 165 trades was −$4.95, with a bootstrap 95% CI of [−$8.25, −$1.44];
- the "clean" subset (|our price − leader price| ≤ 2¢, n=47) made −$3.52 per trade, CI [−$8.69, +$1.76].

In plain terms, the copies won about as often as the prices said they would. They then paid fees (about $0.81 a trade, roughly 4% of stake) and the spread, so they lost money.

### 2.3 Why copying this wallet can't work: it is a liquidity provider

Our own consistency scan (`whale_consistency.json`) shows the wallet's profile:

- $1.58B volume against $9.18M lifetime P&L, a 0.58% margin;
- 11,834 closed positions;
- 56% win rate;
- buying **both sides** of the same game (C0170 Bulls and C0171 Rockets).

That is a market maker's profile. Its edge is earning the spread on fills, not predicting outcomes. When we copy a fill, we pay the spread it earned. Bürgi, Deng & Whelan (2025) find the same structure on Kalshi: takers lose far more than makers.

### 2.4 We were too slow

Median lag from the leader's fill to our copy was 32 minutes, against in-play sports prices that move in seconds. Win rate was about 40% in every lag bucket (0–15, 15–45 and 45–120 min). Speed alone would not have fixed the book, but it did not help.

### 2.5 "Consistency" was the wrong selector

The wallet was chosen for steady weekly P&L. For a market maker, steady P&L comes from spread capture, which a copier can't share in. Apesteguia, Oechssler & Weidenholzer (2020, *Management Science*) found in a lab study that copy trading pushes people into excessive risk-taking.

---

## 3. What went right, and what the data does and does not support

### 3.1 Cross-venue arbitrage worked twice

| Basket | Cost | P&L | Days | Return | Simple annualized |
|---|---|---|---|---|---|
| Fed Dec (Poly YES + Kalshi NO) | $49.78 | +$0.22 | 7 | 0.44% | ≈23% |
| TIME POY Amodei (Poly YES + Kalshi NO) | $97.29 | +$0.71 | 8 | 0.73% | ≈33% |

- Both locked in the gap as designed. In the TIME basket, one leg paid $94.14 and the other lost $93.43, exactly as an arbitrage should.
- **The risk is resolution wording.** If the two venues settle the question differently, both legs can lose. The Dec 2 rule check is what made these safe. That step should be kept and made more formal.
- **What we don't know yet:**
  - capacity: how many such gaps appear per week, and at what size;
  - whether two wins is representative. It is not statistically meaningful.

### 3.2 Longshot fades are 2 for 2; 2 are still open

The published evidence supports the direction:

- Bürgi, Deng & Whelan (2025), on more than 300,000 Kalshi contracts: low-priced contracts win less than they need to break even after fees, and high-priced ones win more.
- Page & Clemen (2013): the bias is largest for events far from expiry, and is only worth trading once the time value of money is counted.

**Our two wins prove nothing yet.** At a 95¢ entry, a $25 position wins about $1.32 or loses $25, so one loss erases about 19 wins. Telling a real edge from luck needs a large sample:

- to detect a 2-point edge (93% true vs 91% implied) at 95% confidence with 80% power, you need about **1,300 trades**;
- the formula is n ≈ (1.96 + 0.84)² · p(1−p) / d², with p(1−p) ≈ 0.065 and d = 0.02.

That has to come from a historical backtest, not from live paper trading at 2 trades a week.

### 3.3 One copy-book pattern worth testing, not trading

Copies did better when the price had moved **toward** the leader before we bought:

| Our price vs leader's | n | Win rate | P&L |
|---|---|---|---|
| ≥ 10¢ below | 38 | 13% | −$492 (mostly the 0¢ defect) |
| 2–10¢ below | 28 | 36% | −$123 |
| within 2¢ | 47 | 49% | −$165 |
| 2–10¢ above | 46 | 54% | −$61 |
| ≥ 10¢ above | 6 | 67% | +$25 |

This fits a story where prices keep moving after informed flow. But n=6 in the best bucket is far too few, and it is confounded with the entry-price buckets. It is a hypothesis to backtest, not a rule.

### 3.4 The 60–80¢ entry band was the only positive bucket

- n=40, 70% wins against 67.4% implied, +$15;
- z ≈ 0.35, so not significant;
- consistent with favourites being slightly underpriced, but not proof.

---

## 4. Proposed strategy for the quarter

The guiding rule: **no capital goes to a sleeve until a backtest on resolved markets shows positive net expectancy with a confidence interval above zero.**

### Sleeve A: cross-venue arbitrage (keep and expand)

- **Entry:**
  - the gap after fees on both venues is ≥ a threshold (to be set with you);
  - the two settlement rules are confirmed identical, using a written checklist;
  - the event resolves within N days.
- **Expansion:**
  - automate pairing across more market types;
  - log every gap seen (taken or not) so capacity can be measured.
- **Main risk:** the two venues settle differently. Every basket has its max loss capped as if that happens.

### Sleeve B: favourite-longshot (backtest first, then size)

- **Backtest:**
  - pull resolved Polymarket markets (Gamma `closed=true`) and Kalshi settled markets;
  - take prices at fixed points (7, 30 and 90 days before close);
  - bucket by price, category and horizon;
  - measure realized win rate against price, net of fees.
- **Trade only the cells where:**
  - the backtest shows an edge with the CI above zero;
  - and the edge survives walk-forward (fit on older data, test on newer).
- **Sizing:**
  - fractional Kelly, at most ¼ of Kelly using the lower CI bound of the edge;
  - caps per event and per theme, because many "will X happen by Dec 31" markets move together;
  - an explicit capital-lockup cost, per Page & Clemen.
- **Execution:** post limit orders (maker) instead of crossing the spread, per Bürgi, Deng & Whelan's maker/taker result.

### Sleeve C: copy trading (stop live copying; research only)

- **Now:**
  - fix the sub-3¢ defect;
  - move the 3–97¢ check to our own price;
  - block any buy where the price has moved more than X¢ against the leader;
  - or pause the copy book entirely (your call).
- **Research:** use historical fills from the data API to test whether a filtered flow signal predicts outcomes net of the spread. Candidate filters:
  - price moved toward the leader;
  - non-market-maker wallets;
  - non-live markets.
- No paper or live allocation unless that test passes.

### Risk framework, all sleeves

- A drawdown stop per sleeve: auto-pause at −15% of sleeve capital. The copy book had no stop and lost 83%.
- Correlation caps by event and theme.
- A weekly report showing realized against expected (Σ entry prices) and the z-score, so we see skill or luck early.

---

## 5. Decisions needed before I build anything

1. **Capital and mode.** Is next quarter paper again, or real money? If real, how much, and which venues can you legally use from where you are?
2. **Risk tolerance.** What is the maximum drawdown you accept for the whole programme and per sleeve?
3. **Capital lockup.** Is it fine to tie money up for 1–3 months in longshot fades, or do you want to resolve within weeks?
4. **Copy book.** Pause it now, or keep it running with the defect fixes as a control?
5. **Categories.** Any you want excluded (e.g. live sports, politics) or prioritised?
6. **Backtest first.** OK to spend the next step building the resolved-market backtest for Sleeves A and B before any allocation?

---

## Sources

- Bürgi, Deng & Whelan, *Makers and Takers: The Economics of the Kalshi Prediction Market* (2025 working paper): [UCD WP2025/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf), [CEPR/VoxEU column](https://cepr.org/index%2Ephp/voxeu/columns/economics-kalshi-prediction-market)
- Page & Clemen, *Do Prediction Markets Produce Well-Calibrated Probability Forecasts?*, Economic Journal 123(568), 2013: [PDF](https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf), [RePEc](https://ideas.repec.org/a/ecj/econjl/v123y2013i568p491-513.html)
- Bürgi, Deng & Whelan also at [CESifo WP 12122](https://www.ifo.de/DocDL/cesifo1_wp12122.pdf).
- *Decomposing Crowd Wisdom* (calibration by domain on Kalshi/Polymarket): [arXiv 2602.19520](https://arxiv.org/abs/2602.19520). Not yet used in this review; relevant for the Sleeve B backtest design.
- Apesteguia, Oechssler & Weidenholzer, *Copy Trading*, Management Science 66(12), 2020: [journal supplement](https://pubsonline.informs.org/doi/suppl/10.1287/mnsc.2019.3508), [CEPR column](https://cepr.org/article/copy-trading-platforms-and-risk-taking)
