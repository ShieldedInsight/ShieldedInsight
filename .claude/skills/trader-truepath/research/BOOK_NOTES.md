# Book and paper review for TruePath strategy building (Dec 19 2026)

These notes keep only what bears on our work: futures day trading (MNQ / MES / MGC), prop-firm evaluations, and the phase playbooks.
- Each point gives its source, so it can be checked.
- Each idea is tagged against the edge tests in the Notion playbook:
  - **DOING**: we already do this.
  - **GAP**: we should do it and don't yet.
  - **TEST**: worth a pre-registered test.
  - **SKIP**: not useful for us.
- Nothing here is invented to fill a gap. Where a source was not read, that is stated.

## 0. What was actually read

| Source the user named | What was available | What was read |
|---|---|---|
| *Machine Learning for Algorithmic Trading*, Stefan Jansen | The author's official code repository for the 3rd edition, `github.com/stefan-jansen/machine-learning-for-trading` (MIT licence). The book text itself is sold by the publisher and was not available. | The chapter guides for all 27 chapters, plus the explanatory text of the key notebooks:<br>- 06/02 cross-validation<br>- 07/04 excursions<br>- 09/11-13 regimes<br>- 16/05, 10-13 backtests and Sharpe inference<br>- 19/02 exits, 19/07 drift<br>- the CME futures and NASDAQ-100 case-study guides |
| *Topological Data Analysis Quant Finance*, "Helena K. Marwo" | No book under this title or author could be found (web search, Dec 18). | Replaced, as agreed, by six open TDA papers on arXiv (section 2). |
| *A Practical Guide to Quantitative Finance Interviews*, Xinfeng Zhou | Self-published, no free legal copy found. | **Not reviewed.** Upload a copy you own and it will be added. |

---

## 1. Jansen, *Machine Learning for Trading* (3rd ed.): what matters for us

### 1.1 The core message: the process is the edge (ch. 1, 6, 27)
- **The thesis.** Durable results come from a research process that survives regime change, noise and costs, not from model sophistication (ch. 1, ch. 27).
- **The "evidence boundary".** Exploration (tuning, choosing) is kept strictly apart from confirmation (a sealed holdout opened once). Every trial is logged, so the search can be counted (ch. 1 §1.2, ch. 6 §6.7).
- **The "baseline checkpoint".** Start with a narrow, auditable baseline and pass timing, coverage and trading-intensity sanity checks before widening the search (ch. 6 §6.6).
- **For us:**
  - **DOING:** the pass rule (choose on 2018-21, check on 2022-26, 2012-17 as a regime check), the deflated Sharpe and pre-registration.
  - **GAP:** we have no running trial ledger; trial counts were estimated after the fact.

### 1.2 Regimes are a risk lens, not a timing signal (ch. 1 §1.4, ch. 9 §9.5)
- Ch. 1 §1.4: regime methods help "identify adverse environments", but regimes are "primarily a risk lens rather than a reliable timing signal".
  - **This matches our result:** phase switching and phase sizing failed out of sample (`playbook_tests_output.txt`).
- `09/11_hmm_regimes`:
  - Two rules that need no fitting set the bar a fitted regime model must beat: an index threshold and a long moving average.
  - Use **filtered** probabilities (past only), never smoothed ones.
  - A hard state label from `predict` reads the future.
  - Refit the regime model inside each fold.
- `09/13_regime_as_feature`:
  - A single model with a regime column degrades gracefully.
  - A "mixture of experts" (one model per regime) "pays for its sharpness in sample size": each expert sees only its own regime's rows.
  - **This is exactly the structure of our phase playbooks.** It explains why choppy-day results swing between periods on 40-70 trades.
  - Where volatility is already a feature, a volatility-based regime adds little.
- `09/12_wasserstein_regimes` (Horvath, Issa & Muguruza 2021): cluster rolling return windows by Wasserstein distance.
  - Label each window at its close (writing the label back over the window leaks the future).
  - Fit centroids on a first block only.
  - Any unsupervised method always reports a clean separation, so separation proves nothing.
- **For us:**
  - **DOING:** pre-open phase labels, thresholds fixed on 2012-21.
  - **TEST:** compare "phase as a feature inside one model" with the hard playbooks (T4).
  - **TEST:** require any fitted regime to beat the plain VIX-threshold rule.

### 1.3 Honest validation (ch. 6 §6.5, notebook 06/02)
- **Leakage.** Five leakage channels: label, standardisation, threshold, survivorship and point-in-time.
- **Walk-forward with a label buffer.**
  - Training ends at least one label horizon before validation starts ("purging").
  - Count the buffer in **trading days**, not calendar days.
- **Feature buffer ("embargo").** Only needed when training data follows validation in time (CPCV, k-fold); zero in pure walk-forward.
- **Nested walk-forward.** Re-tune in an inner loop for each outer test year. If the chosen parameter differs between years, it is not stable enough to carry into production.
- **CPCV.**
  - Split time into N blocks and validate on k of them, in all C(N,k) combinations, to get several complete backtest paths. For example, N=6, k=2 gives 15 splits and 5 paths.
  - Similar Sharpe on all paths means the result is robust; widely varying Sharpe means it is path-dependent and possibly overfit.
  - This leads to the Probability of Backtest Overfitting (Bailey et al. 2014).
- **For us:**
  - **GAP (biggest):** setup A's ML coefficients were fit on NQ data through 2026, so every backtest of A is in-sample. This needs a walk-forward refit (T1). Our labels resolve the same day, so a 1-session buffer is enough.
  - **TEST:** CPCV and the probability of overfitting over the playbook letter choices (T2).

### 1.4 How much a Sharpe ratio tells you (notebooks 16/11, 16/12, 16/13)
- **The standard error is large.** For an annualised Sharpe estimated on one year of daily data, it is "on the order of one" (16/11). Strategies with and without an edge produce overlapping evidence.
  - Standard-error formula (i.i.d. normal): sqrt((1 + SR²/2)/T).
  - Mertens (2002) adds skew and kurtosis: Var = [1 - γ3·SR + (γ4-1)/4·SR²]/T.
- **PSR (probabilistic Sharpe ratio):** the probability that the true Sharpe exceeds a benchmark, Φ((SR - SR*)/σ(SR)).
- **MinTRL (minimum track record length):** the number of observations needed for an observed Sharpe to clear significance. Also do a power calculation *before* collecting data: if a target needs a decade of data, look for a stronger effect.
- **Lo (2002) annualisation for autocorrelated returns.** It is right in principle but noisy on short samples (the multiplier moved about 5 units between years on SPY), so report it beside the plain number rather than using it as a gate.
- **DSR (deflated Sharpe ratio).** The expected best Sharpe out of N strategies with no edge is about sqrt(2 ln N)·σ(SR). Correlated candidates mean fewer effective trials.
- **For us:**
  - **DOING:** a deflated Sharpe on the 3-leg book (96% at 300 trials).
  - **GAP:** PSR, MinTRL and DSR for the phase book with an honest trial count. We have run several hundred variants since November (T2).

### 1.5 Labels, stops and targets from measured excursions (notebook 07/04, ch. 19)
- **Definitions (Sweeney 1996):**
  - MFE (maximum favourable excursion) = the best move in our favour before exit.
  - MAE (maximum adverse excursion) = the worst move against us before exit.
  - Measure from the bar **after** entry, because the entry bar's own range was never at risk.
- **Barrier widths should come from the measured excursion distribution, not convention.** The notebook prints "TP = 2×ATR, SL = 1×ATR" only as a comparison. On SPY daily data the measured excursions support a stop "over three times ATR".
- **ATR uses Wilder smoothing:** an EMA with α = 1/n of the true range.
- **`19/02_exit_strategies`:**
  - Compare exit rules on **random entries**, because entries with an edge let an exit rule look good by accident.
  - Put the standard error beside every mean.
  - When a bar touches both stop and target, assume the stop first.
- **For us:**
  - **DOING:** a structural stop (the range edge) and a 3R target, which beat ATR targets in all three periods.
  - **TEST:** an MAE/MFE study of the ORB setups, calibrated on 2018-21 and checked on 2022-26, plus a random-entry exit comparison (T3, T7).

### 1.6 Costs (ch. 18)
- Costs are a design constraint, not a backtest adjustment.
- Use break-even turnover, minimum required edge and kill criteria.
- **The "cost cliff":** intraday strategies that look strong before costs often fail after them (18/11).
- Cost parameters vary with time of day, volatility and stress.
- **For us:**
  - **DOING:** $4.10 per MNQ / $5.60 per MES round turn, with +1-tick stress tests.
  - This is also why the 5-minute key-level and SMC ideas failed: micro costs were 0.2-1.0 R per trade (`RESULTS_15Y.md`).

### 1.7 Risk controls in production (ch. 19, ch. 26)
- **Drift detection (19/07):**
  - PSI: warn and act thresholds per feature.
  - Wasserstein distance per feature.
  - A "domain classifier" for multivariate drift: AUC 0.5 means no drift; use time-blocked folds, not random ones.
  - **Retrain only on drift *and* performance degradation.** Retraining on drift alone shortens the training window and brings the next alert sooner.
  - Feature drift does not prove the edge has broken (that is concept drift).
- **Circuit breakers (ch. 26 §26.5):** at trade, strategy, portfolio and system level, with a closed / open / half-open lifecycle.
- **Drawdown rules.** Ch. 19 cites Varma (2025), "The False Promise of Drawdown Rules" (*JPM* 52(1)). Not read here.
- **Stateful simulation (16/05).** When sizing depends on realised P&L (Kelly, drawdown breakers), use a sequential simulator.
- **For us:**
  - **DOING:** the prop simulators are stateful, and the 60-trade profit-factor kill switch exists.
  - **GAP:** no drift monitor on the ML features, and the kill switch is one-level with no "half-open" restart rule (T6).

### 1.8 Futures specifics (16/02, CME case study)
- Contract multipliers, per-contract commission and overnight session boundaries.
- The CME case study is daily term-structure / roll-yield, which does not apply to our intraday book.
- **SKIP** for now.

### 1.9 Other chapters, briefly
- **Features (ch. 8):** design them from a hypothesis using three filters: horizon alignment, a driver hypothesis, and role separation.
- **Gradient boosting with SHAP (ch. 12):** a candidate model class if setup A's logistic model is refit (T1).
- **Text, causal inference, RL execution, RAG, agents (ch. 10, 15, 21-24):** **SKIP** for our book.

---

## 2. Topological data analysis (TDA): six open papers, read in full

Background used by all of them:
- Build a point cloud from returns in a rolling window.
- Compute a Vietoris-Rips filtration and its persistence diagram: H0 counts connected components, H1 counts loops.
- Summarise it with a persistence landscape and its L1 / L2 norm, or with the Wasserstein distance between consecutive diagrams.

### 2.1 Gidea & Katz (2018), "Topological data analysis of financial time series: Landscapes of crashes", *Physica A* 491, 820-834 (arXiv 1703.04385)
- **Data:** daily log returns of the S&P 500, DJIA, NASDAQ and Russell 2000, Dec 23 1987 - Dec 8 2016 (7,301 days, Yahoo Finance).
- **Method:**
  - Each day is a point in 4-D (the four returns).
  - Sliding window w = 50 or 100 days, step 1 day.
  - Vietoris-Rips, H1 only, persistence landscape, L1 and L2 norms (R package "TDA").
- **Result:**
  - The norms rise strongly before the main peak around the 2000 and 2008 crashes.
  - A 500-day rolling variance and the low-frequency spectral density of the norm series rise for the 250 days before the Mar 10 2000 crash and the Sep 15 2008 Lehman date. Mann-Kendall tau = **0.89** and **1.00**.
  - Lag-1 autocorrelation shows no trend.
  - VIX's low-frequency spectral density also rose before Lehman (tau 0.89), but its variance fell before 2000.
- **The critical caveat, from the paper's own simulations:**
  - For white noise with growing variance, the L^p norms are **proportional to the variance σ²**.
  - The norm rose sharply as simulated "market temperature" (variance) rose.
  - So a large part of the signal is a volatility measure.
- **Further limits:**
  - Two crash events, with the case largely made visually (figs 9-11).
  - No trading test, and no false-positive rate outside the crash windows.

### 2.2 Ruiz-Ortiz, Rodríguez-Viorato & Gómez-Larrañaga (2023), "A persistent-homology-based turbulence index & some applications of TDA on financial markets" (arXiv 2203.05603 v3)
- **It reviews:**
  - Gidea (2017): DJIA correlation networks with a 15-day window; Wasserstein distance of H0 diagrams oscillated before 2008.
  - Gidea & Katz (2018): section 2.1 above.
  - Gidea et al. (2020): crypto, time-delay embedding with d = 4, w = 50, a "C1 norm" = L1 + |change in L1|, then k-means.
    - It gave early warnings for Bitcoin, Ethereum and Ripple.
    - It gave a false positive for Litecoin.
    - It gave 2 false positives in 8 other series.
- **Baitinger & Flegel (2019) turbulence index (PHTI), the one result with a strategy test:**
  - N industry portfolios, 60-day window, Wasserstein distance between consecutive diagrams, 60-day moving average.
  - The last value is compared with the quintiles of the last 60 monthly values (the "60-60-60 rule").
  - Monthly S&P 500 strategies, Jun 1991 - Jun 2019 (337 months):

    | Strategy (S&P 500) | Benchmark | PHTI(10) | PHTI(30) | VIX |
    |---|---|---|---|---|
    | Stay out in the top quintile: Sharpe / max drawdown | 0.60 / 52.6% | **0.83 / 33.4%** | 0.82 / 33.4% | 0.55 / 39.5% |
    | Scale exposure 100→20% by quintile: Sharpe / max drawdown | 0.60 / 52.6% | **0.72 / 24.8%** | 0.70 / 26.4% | 0.64 / 35.0% |

    PHTI beat VIX and the Mahalanobis (Chow et al.) turbulence index on Sharpe and drawdown in all three variants.
- **Their own new index:**
  - Time-delay embedding (d, τ), window w, L2 distance between landscapes T days apart, H0 or H1.
  - 240 parameter sets were tuned to the 2020 COVID crash, so it is in-sample.
  - Tested on Black Monday, the dot-com crash and 2007-09: the averaged index "shows a prominent peak **after** the crash started" in all events but two. It is coincident, not leading.
  - Code: github.com/miguelruor/TDA_financial_markets (giotto-tda).

### 2.3 Kim, Kim, Lee & Kook (2020), "Investigation of Flash Crash via Topological Data Analysis" (arXiv 2008.11558)
- **Data:** 1-minute S&P 500, Dow and NASDAQ futures, Apr 1 - May 28 2010 (42 days).
- **Method:**
  - w = 50 one-minute returns in 3-D, giving the L1 norm Y.
  - Score Z = (Y - EMA)/sqrt(EMVar), using a recursive exponential mean and variance.
- **Result:**
  - Z = **28,034.92** just before the May 6 2010 crash began, far above any other time in the sample.
  - One event, 42 days of data, no false-alarm rate.
- **For us:** an intraday "abnormal market" alarm design, but the evidence is anecdotal.

### 2.4 Rai, Sharma, Luwang, Nurujjaman & Majhi (2024), "Identifying Extreme Events in the Stock Market: A Topological Data Analysis" (arXiv 2405.16052)
- **Data:** daily log returns of world indices grouped by continent. Periods: 2006-2010 (2008 crisis) and around 2020 (COVID).
- **Method:** L1 / L2 norms and the Wasserstein distance. An "extreme event" = above **μ + 4σ** of the series.
- **Result:** the 2008 and COVID crashes cross the threshold on all continents. Indian banks stayed above μ + 2σ for an extended period after COVID; pharma showed no spike.
- **Limit:** μ and σ come from the whole sample window, so this describes the past and is not a forecast.

### 2.5 Dlotko, Qiu & Rudkin (2022), "Topological Data Analysis Ball Mapper for Finance" (arXiv 2206.03622)
- **What it is:** a visualisation and exploration tool. The data is covered with balls of radius ε and drawn as a graph coloured by an outcome.
- **There is no optimal radius.** The authors recommend looking at several.
- **Stock-direction example:**
  - Monthly data, 1960 - Sep 2020: 3-month T-bill, 10-year yield, their changes, term spread, D/P, E/P, realised volatility.
  - The S&P 500 beat T-bills in 57% of months overall.
  - Some regions of the graph had ≥70% up months, others below 40%; no region was 0% or 100%.
- **No out-of-sample forecast test.**
- **For us:** **SKIP** as a signal. It could be useful for looking at our own feature space.

### 2.6 Diamantis (2025), "The Shape of Data: Topology Meets Analytics" (arXiv 2511.13503)
- A practical introduction with business case studies: consumer data, European equities (SAX/eSAX vs TDA on 12 monthly windows) and FX.
- It proposes a Topological Stability Index from persistence lifetimes.
- Its equity and FX sections compare clusterings; they do not test a trading rule.
- **For us:** **SKIP**, except as tutorial material.

### 2.7 What the TDA literature means for our strategies
1. **The documented use is a turbulence or crash-regime gauge at daily horizons.** Only one result tests a strategy: Baitinger & Flegel, monthly, long-only S&P. None tests intraday futures day trading.
2. **It is largely a volatility measure.** Gidea & Katz show the norm scales with variance, and our phase rule already uses VIX and the ATR ratio. Jansen 09/13 warns that a regime feature adds little when volatility is already in the model. **TDA has to show information beyond VIX and ATR to be worth adding.**
3. **It conflicts with how our edge works.** The ORB earns most on VOLATILE days (PF 1.54 / 1.52 in 2018-21 / 2022-26). A "cut exposure when turbulence is high" overlay, which is what improved the monthly S&P strategy, could cut our best days. It may still help as a *crash* filter in the top quintile only. That is testable, not assumable.
4. **Most papers are coincident, not leading:**
   - Ruiz-Ortiz et al.: peaks after crash starts.
   - Rai et al.: whole-sample thresholds.
   - Kim et al.: one event.

---

## 3. Ranked tests to run next (to be pre-registered before running)

| # | Test | Source | Why it matters | Pass rule |
|---|---|---|---|---|
| **T1** | Walk-forward refit of setup A's ML model: refit each January on prior years only, 1-session label buffer, then re-run `phases_backtest.py` and the prop sim | Jansen 6.5, 06/02 | Removes the known in-sample bias in our best setup. Every A number so far is optimistic. | A keeps PF ≥ 1.15 in 2018-21 and 2022-26 with walk-forward scores |
| **T2** | Honest statistics for the phase book: PSR, MinTRL and DSR with the full trial count; CPCV paths and the probability of overfitting over the playbook letter choices | Jansen 16/11-13, 06/02 | Tells us whether a 2022-26 Sharpe of 1.76 is distinguishable from luck after our search | DSR ≥ 0.95 at the counted trials; probability of overfitting < 0.5 |
| **T3** | MAE/MFE of setups A, B, D, K: stop and target widths from the measured excursions, calibrated on 2018-21 | Jansen 07/04, 19/03 | The 2R/3R targets were chosen by test, not by excursion data; NR4's 2R was never compared | Beats the current target in both periods |
| **T4** | Phase as a feature vs hard playbooks: one model (or one book) with the phase as an input vs per-phase playbooks | Jansen 09/13 | Per-phase playbooks see only their phase's rows, so small samples swing (choppy n 40-70) | Higher out-of-sample Sharpe in both periods |
| **T5** | TDA turbulence index for NQ/ES:<br>- (a) Gidea-Katz L1 norm, daily SPX/NDX/DJI/RUT returns from Yahoo, w = 50<br>- (b) PHTI-style Wasserstein-of-diagrams index<br>Questions: does it add to VIX + ATR ratio in the phase label, and does a top-quintile "crash filter" help the ORB book? | Gidea & Katz 2018; Baitinger & Flegel via Ruiz-Ortiz 2023 | Turns the TDA papers into a yes/no for our book | Incremental value beyond VIX / ATR (partial correlation, PF lift) in both periods; must beat the plain VIX-threshold rule |
| **T6** | Production controls: a PSI drift monitor on the ML features, and a multi-level circuit breaker (trade / day / strategy) with a closed / open / half-open restart rule | Jansen 19/07, 26.5 | Our kill switch is one-level, with no restart rule and no input monitoring | Design and paper-run, not a backtest |
| **T7** | Exit rules on random entries: 3R vs trailing vs ATR stop vs time exit, with standard errors | Jansen 19/02 | Confirms whether 3R is the best exit apart from entry skill | Differences > 2 standard errors |

---

## 4. Rules adopted for future research (from these sources)
1. **Keep a trial ledger** (`research/TRIALS.md`): every variant tried, with date, data period and result. Deflated Sharpe and probability of overfitting use its count (Jansen 6.7, 7.4).
2. **Refit any fitted component inside each walk-forward fold:** ML filter, regime model, thresholds. Use filtered, never smoothed, regime probabilities (Jansen 6.5, 09/11, 09/13).
3. **Report every Sharpe with its sample length, interval and PSR**, never alone (Jansen 16/11).
4. **Any regime or turbulence method must beat the plain VIX-threshold rule** before it is used (Jansen 09/11).
5. **Compare exit rules on random entries**, with standard errors (Jansen 19/02).
6. **Retrain the live model only on drift *and* measured degradation** (Jansen 19/07).
