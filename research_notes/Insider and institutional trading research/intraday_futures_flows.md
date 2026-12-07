# Institutional and Dealer Flows for Intraday Trading of ES/NQ (MES/MNQ) and CME Bitcoin Futures (BTC/MBT): Literature Notes (as of Dec 2026)

Scope note: papers.ssrn.com could not be fetched from this research session (host not reachable). SSRN IDs below come from search-engine listings and secondary pages; abstracts were confirmed from mirrors (RePEc, university repositories, GitHub READMEs) where possible. Figures marked "secondary" were not checked against the full paper. The audience is a day trader who must be flat by 4:45 PM ET, so overnight and weekly effects are flagged as context only.

## 1. Intraday momentum (Gao-Han-Li-Zhou 2018; Baltussen-Da-Lammers-Martens 2021; Zarattini-Aziz-Barbon "Beat the Market") and post-publication survival

### Takeaway
The "first half-hour (or rest-of-day) predicts last half-hour" effect is real in long historical samples. Its best-documented mechanism is short-gamma hedging (options dealers and leveraged ETFs), and it is concentrated on negative-gamma days. The R-squared is small (about 1-3%), and independent replications from 2024 to 2026 show steep post-publication decay. The most-cited retail version (Zarattini-Aziz-Barbon on SPY) fell from Sharpe 1.33 in-sample to about 0.39 out-of-sample (May 2024 to Mar 2026), and a falsification study on MNQ found no OHLCV-based variant that survives costs.

### Cited Findings
- **Gao, Han, Li & Zhou (2018), "Market Intraday Momentum," JFE 129(2):394-414.** SSRN working-paper ID 2440866 ("Intraday Momentum: The First Half-Hour Return Predicts the Last Half-Hour Return"). Sample: SPY high-frequency data, 1993-2013. The first half-hour return predicts the last half-hour return — [RePEc/JFE listing](https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414); [WUSTL profile](https://profiles.wustl.edu/en/publications/market-intraday-momentum/)
  - Working paper: predictive R² of 1.6% (first half-hour on last half-hour), rising to 2.6% when the 12th half-hour (the penultimate one) is added. Out-of-sample R² is 1.2% — [working paper PDF mirror](https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf); [Alpha Architect summary](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/)
  - Timing strategy returns are about 6.3-6.7% a year (secondary; figures differ by version). Alpha Architect cites a 1999-2012 sample for one draft — [Alpha Architect](https://alphaarchitect.com/2014/08/attention-prop-traders-the-first-half-hour-of-trading-predicts-the-last-half-hour/)
- **Baltussen, Da, Lammers & Martens (2021), "Hedging Demand and Market Intraday Momentum," JFE 142(1):377-403.** Sample: more than 60 futures across equities, bonds, commodities and FX, 1974-2020. The rest-of-day return predicts the last 30 minutes in every asset class. The effect is economically and statistically highly significant and reverts over the following days — [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:142:y:2021:i:1:p:377-403); [EUR repository](https://repub.eur.nl/pub/131621); [author PDF](https://www3.nd.edu/~zda/intramom.pdf)
  - Proposed mechanism: hedging short gamma forces trading in the direction of the move. Gamma sources are index options market makers and leveraged ETFs. Momentum is much stronger on negative net-gamma days and not significant on positive-gamma days (secondary) — [Alpha Architect](https://alphaarchitect.com/hot-topic-does-gamma-hedging-actually-affect-stock-prices/)
- **Zarattini, Aziz & Barbon, "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)."** SSRN 4824172; SFI Research Paper 24-97; first version May 2024, revised Feb 2025.
  - Mechanics: enters when price leaves a "noise area" built from historical intraday moves, uses dynamic trailing stops (VWAP and boundary based), and closes all positions by the end of the day.
  - Reported results, 2007 to early 2024 and net of assumed costs: total return 1,985%, 19.6% a year, Sharpe 1.33.
  - Placed 4th in the 2025 Quantpedia Awards.
  - Sources: [SFI](https://www.sfi.ch/fr/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy); [IDEAS](https://ideas.repec.org/p/chf/rpseri/rp2497.html); [HSG news](https://fsi.unisg.ch/de/newsdetail/news/quantpedia-awards-2025-fsis-barbon-and-team-secure-4th-place-with-intraday-momentum-strategy/)
- **Out-of-sample failure: Paz, "Out-of-Sample Evaluation of an Intraday Momentum Strategy for the S&P 500 ETF (SPY)."** SSRN 7290621.
  - In-sample replication (2015-2024): 19.8% a year, Sharpe 1.34, max drawdown 26.2%.
  - Out-of-sample (May 2024 to Mar 2026): 4.8% a year, Sharpe 0.39, hit ratio 45%, max drawdown 18.5%. It underperforms SPY buy-and-hold, and the Sharpe drop is reported as significant (p<0.001).
  - Cost assumptions: $0.0035/share commission and $0.001/share slippage, 2% daily vol target, leverage capped at 4x.
  - Sources: [SSRN listing](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7290621); [GitHub replication](https://github.com/PazSheimy/spy-intraday-momentum-oos)
- **Delgado, "'Beat the Market' Revisited: An Independent Replication and Statistical Audit."** SSRN 7323419. Reports a Probability of Backtest Overfitting of 38.49% and a pooled post-publication Sharpe of about 0.35 (from the search snippet; the abstract could not be fetched) — [SSRN listing](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7323419)
- **Mesfin, "Structural Limits of OHLCV-Based Intraday Momentum Signals in MNQ Futures: A Systematic Falsification Study."** SSRN 6709401. No tested signal met all five falsification criteria, and transaction costs were the main obstacle (search snippet) — [SSRN listing](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6709401)
- **Non-peer-reviewed GitHub replications on ES/NQ futures** (methods not audited): [VigorTas: 16 years of NQ and ES futures, after costs](https://github.com/VigorTas/beat-the-market-replication); [giovannibrusco: SPY and ES with frozen anti-overfitting protocol](https://github.com/giovannibrusco/zarattini-2024-momentum-spy)
- **Gao et al. replication on retail CFD data (US100 and others, 2021-2026, M15 bars).** The first half-hour coefficient is negative on all 7 instruments (t from -2.50 to -0.31). Of 19 specifications significant in development, none survived a sealed 2025-26 holdout. The author also warns that including the 16:00 bar (post-close prices) creates a spurious late-session reversal — [GitHub](https://github.com/talalmalikllc-debug/market-anomaly-replications)
- **Supportive international evidence: Li, Sakkas & Urquhart, "Intraday Time Series Momentum: Global Evidence."** SSRN 3460965. Intraday time-series momentum is significant in- and out-of-sample in most of 16 developed markets — [SSRN listing](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3460965)

### Inferences
- For ES/NQ, the defensible use of the effect is as a conditional bias for the 3:30-4:00 PM ET window, strongest when dealer gamma is negative (large down days, high vol). It is not a stand-alone unconditional strategy. With R² around 1-2%, per-trade expected value is small relative to MES/MNQ round-trip costs and slippage, consistent with the MNQ falsification result.
- The decay of "Beat the Market" after May 2024 is a common post-publication pattern (crowding plus regime). Its overlap with the 0DTE boom, which may have shifted dealer gamma toward positive and mean-reverting, is plausible but not tested in the sources found.
- A flat-by-4:45 PM constraint is compatible: the effect is entirely inside the 9:30-16:00 cash session and reverts over the following days, so it does not need to be held overnight.

### Gaps
- Full text of the Paz, Delgado and Mesfin SSRN papers could not be fetched (SSRN blocked). Exact Delgado and Mesfin numbers come from search snippets only.
- Gao et al. have not published a formal post-2013 update. A peer-reviewed out-of-sample study on ES futures for 2014-2026 was not located.

## 2. Dealer gamma, 0DTE options, and intraday volatility / reversal vs momentum; out-of-sample value of GEX

### Takeaway
Academic evidence consistently ties the sign of dealer net gamma to intraday dynamics. Negative gamma brings momentum and higher volatility; positive gamma brings reversal and lower volatility. On average, dealer gamma from SPX 0DTE options is positive and dampening. Cboe's own studies put net market-maker 0DTE hedging at a de minimis share of liquidity. No peer-reviewed study validates the out-of-sample predictive value of commercial GEX products (SpotGamma, SqueezeMetrics).

### Cited Findings
- **Dim, Eraker & Vilkov, "0DTEs: Trading, Gamma Risk and Volatility Propagation."** SSRN 4692190; working paper, SSRN version Nov 2023; presented at WFA.
  - Market makers' net gamma from 0DTE SPX options is on average positive and negatively related to future intraday volatility.
  - Positive (negative) dealer gamma strengthens intraday reversal (momentum).
  - Sources: [SSRN PDF](https://papers.ssrn.com/sol3/Delivery.cfm/4692190.pdf?abstractid=4692190&mirid=1); [WFA portal](https://westernfinance-portal.org/viewpaper?n=950096)
  - Secondary summaries add two points. High 0DTE open-interest gamma does not propagate past volatility, and intraday 0DTE volume shocks do not amplify recent index returns. These come from blogs, not verified in the paper — [Concretum Pills #31](https://concretumgroup.substack.com/p/concretum-pills-31-27f)
- **Vasquez et al., "0DTE Index Options and Market Volatility: How Large is Their Impact?"** OptionMetrics-listed, Mar 2025; hosted by Cboe. Uses proprietary trade data to estimate market-maker aggregate positions and gamma, then simulates a no-gamma-effect counterfactual to bound the impact. Volatility is elevated when OMM gamma is negative. The full magnitude was not retrieved — [Cboe-hosted PDF](https://cdn.cboe.com/resources/education/research_publications/gammasqueezes.pdf); [OptionMetrics](https://optionmetrics.com/?p=2486)
- **Cboe industry research (interested party).**
  - 2023: SPX 0DTE net market-maker gamma ranged from $170mm to $670mm through the day.
  - 2025: net MM gamma hedging is "at best, just 0.2% of SPX daily liquidity."
  - Caveat: these figures cover only SPX 0DTE positions.
  - Sources: [Cboe 2023](https://www.cboe.com/insights/posts/volatility-insights-evaluating-the-market-impact-of-spx-0-dte-options/); [Cboe 0DTEs Decoded](https://www.cboe.com/insights/posts/0-dt-es-decoded-positioning-trends-and-market-impact)
- **Princeton senior thesis (2026).** 0DTE trading is related to intraday volatility, but the gamma-hedging feedback channel is not supported as the primary mechanism — [Princeton](https://theses-dissertations.princeton.edu/entities/publication/61115cd1-cb09-4a8b-9230-ff488fc2a386)
- **Barbon & Buraschi, "Gamma Fragility"** (working paper, Univ. St. Gallen). Intraday momentum (reversal) comes from negative (positive) aggregate dealer gamma imbalance interacting with illiquidity. The effect is strongest in the least liquid stocks — [abarbon.com](https://abarbon.com/papers/gamma-fragility); [Alexandria](https://www.alexandria.unisg.ch/261487)
- **Barbon, Beckmeyer, Buraschi & Moerke (2021), "Liquidity Provision to Leveraged ETFs and Equity Options Rebalancing Flows: Evidence from End-of-Day Stock Prices."** SSRN 3925725. A large negative (positive) gamma imbalance relative to dollar volume produces significant end-of-day momentum (reversal), which reverts quickly at the next open — [SSRN](https://papers.ssrn.com/abstract=3925725)
- **Baltussen et al. (2021).** Market intraday momentum is concentrated on negative net-gamma days (see section 1) — [Alpha Architect](https://alphaarchitect.com/hot-topic-does-gamma-hedging-actually-affect-stock-prices/)
- **Da et al. (2025 working paper).** Finds a cross-sectional end-of-day reversal in individual stocks that is not explained by gamma hedging or liquidity, so not every end-of-day pattern is gamma-driven — [nd.edu EOD paper](https://www3.nd.edu/~zda/EOD.pdf)

### Inferences
- Practical regime rule from the literature: when estimated dealer gamma is negative (typically after selloffs and in high-VIX regimes), favor continuation and breakouts into the close. When it is positive (the typical 0DTE-dominated regime), favor fading extensions and mean reversion intraday.
- GEX dashboards build dealer positioning from assumptions (for example, that dealers are short calls and long puts), and the sources above use proprietary signed trade data unavailable to retail. Treat retail GEX levels as unvalidated heuristics.
- These effects concern SPX/ES. NQ has a much smaller 0DTE footprint (QQQ/NDX). CME Bitcoin options gamma is too small for any documented hedging-flow effect.

### Gaps
- No peer-reviewed or independent out-of-sample test of SpotGamma or SqueezeMetrics GEX/DIX signals was found.
- Ni-Pearson-Poteshman-White (stock pinning and expiration-day hedging) and Brogaard et al. 0DTE papers were not retrieved in this session, so their numbers are not reported.
- Exact effect sizes from Dim-Eraker-Vilkov (bps of volatility per unit of gamma) were not extracted.

## 3. Execution footprints: closing auction / MOC, leveraged ETF rebalancing, VWAP/TWAP, CTA flows

### Takeaway
The close is the dominant institutional benchmark. Closing auctions carry a rising share of volume (4% in 2013 to 11% by end-2019; about 7.5% on average in the study's sample). Auction volume is driven by passive and ETF flows, and auction-induced price deviations largely reverse overnight. Leveraged ETF rebalancing creates same-direction pressure in the last hour, scaled to the day's index move. Both effects peak at 3:50-4:00 PM ET, inside the day trader's window, but the reversal happens after the close.

### Cited Findings
- **Bogousslavsky & Muravyev (2023), "Who trades at the close? Implications for price discovery and liquidity," Journal of Financial Markets 66, DOI 10.1016/j.finmar.2023.100852.** Earlier title (2019): "Should We Use Closing Prices? Institutional Price Pressure at the Close."
  - Volume: closing auctions are about 7.5% of daily volume.
  - Ownership link: auction volume is associated with ETF and passive mutual fund ownership and institutional rebalancing, not with active funds.
  - Reversal: price deviations at the close fully reverse overnight, and by half in the first 20 minutes after the close.
  - Liquidity: liquidity migration to the close worsens intraday liquidity.
  - Sources: [RePEc](https://ideas.repec.org/a/eee/finmar/v66y2023ics1386418123000502.html); [UTS working paper](https://opus.lib.uts.edu.au/bitstream/10453/155907/2/SSRN_ClosingPrice.pdf)
  - Closing auction market share rose from 4% (2013) to 11% (end-2019) — [Melbourne paper citing the authors](https://minerva-access.unimelb.edu.au/server/api/core/bitstreams/2cfd9d16-65f5-470b-8ace-06e5c3d2a8f8/content)
- **Cheng & Madhavan (2009).** Aggregate leveraged ETF rebalancing demand exerts price pressure on end-of-day S&P 500 returns — [Tuzun, Fed FEDS 2013-48](https://www.federalreserve.gov/pubs/feds/2013/201348/201348pap.pdf)
- **Tuzun (Fed, FEDS 2013-48).** A 1% S&P 500 move implies leveraged ETF rebalancing that adds about 6.9 bps to price and 22.7 bps to daily volatility in an average large-cap stock — [Federal Reserve](https://www.federalreserve.gov/pubs/feds/2013/201348/201348pap.pdf)
- **Ivanov & Lenkey (2014) framework; UVA thesis (2017).** Rebalancing demand significantly raises last-hour volume — [UVA](https://libraetd.lib.virginia.edu/public_view/1n79h438n)
- **Lenkey (2024) survey of the leveraged ETF literature.** Many studies find significant associations with late-day returns and volatility, yet the abstract concludes that concerns about late-day effects are not supported overall, so the bottom line is contested — [Penn State](https://pure.psu.edu/en/publications/the-market-impact-of-leveraged-etfs-a-survey-of-the-literature/)
- **Industry view on MOC.** BlackRock's 2020 Viewpoint on market-on-close activity; Bloomberg on growing afternoon auction volumes — [BlackRock](https://BlackRock.com/corporate/literature/whitepaper/viewpoint-a-global-perspective-on-market-on-close-activity-july-2020.pdf); [Bloomberg](https://www.bloombergquint.com/markets/noise-for-sale-in-giant-u-s-auctions-used-to-end-stock-sessions)

### Inferences
- For ES/NQ: on large-move days, expect leveraged ETF and short-gamma flow in the same direction during 3:00-4:00 PM. That flow is the hypothesized driver of the Baltussen last-30-minute momentum. NYSE/Nasdaq MOC imbalance publications (around 3:50 PM ET) are a public, real-time signal of closing pressure.
- The documented reversal of closing pressure occurs after 4:00 PM and overnight. A trader flat by 4:45 PM can capture only part of it in the 4:00-4:15 ES session and would be fighting thin liquidity.
- No academic paper reviewed here quantifies VWAP/TWAP execution footprints or CTA flows intraday in ES. Commentary about "CTA trigger levels" is sell-side lore, not peer-reviewed evidence.

### Gaps
- No academic estimates were found of intraday CTA/trend-follower flow impact on ES/NQ, or of VWAP-schedule footprints (the volume U-shape is well known, but no 2023-26 citation was retrieved).
- The magnitude of the Bogousslavsky-Muravyev auction price impact in bps was not retrieved from the final JFM version.

## 4. Futures positioning: CFTC COT/TFF for index futures and CME Bitcoin

### Takeaway
Classic COT studies (Wang 2003) find large-speculator positioning in S&P 500 futures to be a continuation signal and hedger positioning a weak contrarian signal, at weekly or longer horizons. These are not intraday tools. The data is weekly (Tuesday positions, released Friday). No academic study was found showing that TFF leveraged-fund or asset-manager positioning in CME Bitcoin futures predicts returns. Bitcoin leveraged-fund shorts largely reflect basis (cash-and-carry) trades, which makes the "net short" reading misleading.

### Cited Findings
- **Wang (2003), "Investor sentiment, market timing, and futures returns," Applied Financial Economics 13(12):891-898.** In S&P 500 futures:
  - Large-speculator sentiment is a price-continuation indicator, and extreme readings are more reliable.
  - Large-hedger sentiment is a contrary indicator (described as "weak" in the 2000 working-paper version).
  - Small-trader sentiment hardly forecasts.
  - Sources: [IDEAS](https://ideas.repec.org/a/taf/apfiec/v13y2003i12p891-898.html); [working paper](https://typeset.io/pdf/investor-sentiment-market-timing-and-futures-returns-3a1nk4l7aq.pdf)
- **Wang (2003), Journal of Futures Markets 23(1):1-31.** Companion study across 15 futures markets — [IDEAS](https://ideas.repec.org/a/wly/jfutmk/v23y2003i1p1-31.html)
- **Smales (2016), "Trading behavior in S&P 500 index futures," Review of Financial Economics.** Studies trader-type predictive ability and market-timing in S&P 500 and E-mini futures. Findings not verified — [Curtin repository](https://espace.curtin.edu.au/bitstream/20.500.11937/29362/2/238494_238494.pdf)
- **TFF report structure.**
  - Four categories: Dealers, Asset Managers, Leveraged Funds (hedge funds, CTAs, CPOs) and Other Reportables.
  - "CME S&P 500 Consolidated" aggregates standard, E-mini and Micro contracts.
  - Weekly reports are still published through Nov 2026.
  - Sources: [CFTC TFF Nov 3 2026](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf110326.htm); [OFR Hedge Fund Monitor](https://financialresearch.gov/hedge-fund-monitor/datasets/tff)
- **CME Bitcoin COT (industry research only).**
  - Asset Managers are almost entirely futures-based ETFs, nearly all long.
  - Leveraged-fund shorts are driven by basis arbitrage, and directional leveraged trades are likely CTA/momentum.
  - Sources: [NYDIG](https://nydig.com/research/futures-data-highlights-trader-positioning); [The Block data](https://www.theblock.co/data/futures/net-positions-of-cme-bitcoin-futures-by-trader-category-weekly)
- **COT limits for Bitcoin.** It cannot separate directional, basis and expiry positioning, and it lags the market — [CryptoQuant quicktake](https://cryptoquant.com/insights/quicktake/6a75ca3ee5be6a24c8911e00)

### Inferences
- For a flat-by-4:45 PM trader, COT is at most a weekly regime filter. It has no documented intraday predictive power for ES/NQ or BTC/MBT.
- For CME Bitcoin, "leveraged funds record net short" headlines mostly mirror spot-ETF basis trades and should not be read as bearish directional bets.

### Gaps
- Bessembinder & Chan (1992), Sanders-Irwin-Merrin, and recent TFF-based equity-index return-predictability studies were not retrieved, so their results are not reported here.
- No peer-reviewed study of CME Bitcoin COT predictability was found.
- No post-2010 out-of-sample test of Wang's speculator-continuation result for E-mini futures was found.

## 5. Order flow imbalance, Kyle lambda, and retail aggressor-volume (delta) data

### Takeaway
Cont-Kukanov-Stoikov show that contemporaneous price changes are linearly explained by order flow imbalance (OFI) at the best quotes, with slope inversely proportional to depth. This is an explanatory (same-interval) result, not a forecasting result. No peer-reviewed evidence was found that retail "delta" (aggressor buy minus sell volume from footprint charts) predicts ES/NQ returns net of costs.

### Cited Findings
- **Cont, Kukanov & Stoikov (2014), "The Price Impact of Order Book Events," Journal of Financial Econometrics 12(1):47-88; arXiv 1011.6402.** Uses NYSE TAQ data on 50 US stocks. Price changes over short intervals are linear in OFI, with slope inversely proportional to market depth. The relation is robust to intraday seasonality and stable across time scales and stocks — [arXiv](https://arxiv.org/abs/1011.6402); [IDEAS](https://ideas.repec.org/a/oup/jfinec/v12y2013i1p47-88.html)
- **Xu, Gould & Howison (2019).** Cited a fit of roughly 65% for the CKS relation, but the metric and sample were not confirmed — [arXiv 1907.06230](https://www.arxiv.org/pdf/1907.06230)
- **Cont, Cucuringu & Zhang (2021), "Cross-impact of order flow imbalance."** Deeper book levels add explanatory power for price impact — [arXiv 2112.13213](https://arxiv.org/abs/2112.13213v1)

### Inferences
- Because OFI explains same-interval price moves, its forecasting value at multi-second-plus horizons is much weaker. Any edge is fleeting and latency-sensitive. Retail delta is a coarser proxy (trades only, no cancels or depth changes) than CKS OFI.
- Kyle's lambda (price impact per unit of signed volume) rises when depth thins. In practice this means the same delta moves ES more around open, close and news, consistent with the depth-scaling result.

### Gaps
- No academic test was found of retail aggressor-volume (delta/CVD) predicting ES/NQ or CME Bitcoin returns. No CME-futures-specific OFI predictability study was retrieved.

## 6. Pre-FOMC / macro-announcement drift and month-end effects

### Takeaway
The Lucca-Moench pre-FOMC drift (equity gains in the roughly 24 hours before scheduled FOMC announcements, 1994-2011 sample) weakened sharply. Kurov, Wolfe & Gilbert find it "essentially disappeared" after 2015, though Lucca-Moench's 2018 update saw about 40 bps on press-conference days after 2011. Evidence is mixed, and a day trader should treat it as at most a weak bias.

### Cited Findings
- **Lucca & Moench (2015), "The Pre-FOMC Announcement Drift," Journal of Finance.** Sample: Sept 1994 to Mar 2011 — [NBER/NY Fed related](https://nber.org/system/files/working_papers/w24748/w24748.pdf); [Liberty Street](https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html)
- **Lucca & Moench 2018 update (NY Fed Liberty Street Economics).** The post-2011 drift on press-conference days is about 40 bps, in line with the original. The authors question whether it will become "a more regular phenomenon" again — [Liberty Street](https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html)
- **Kurov, Wolfe & Gilbert (2021), "The Disappearing Pre-FOMC Announcement Drift," Finance Research Letters 40.** The drift essentially disappeared after 2015, both with and without press conferences. Sample extended to Dec 2019; reduced uncertainty is a suggested cause — [IDEAS](https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html); [working paper](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf)
- **Applied Economics (2025) 57(17):2021-2037.** Reports a pre-FOMC drift of positive excess equity returns before announcements (Ignatieva & Ohashi per the search snippet; not verified) — [IDEAS](https://ideas.repec.org/a/taf/applec/v57y2025i17p2021-2037.html)

### Inferences
- Every FOMC meeting has had a press conference since 2019, so the original press/non-press split is moot. The post-2015 evidence leans toward no reliable drift. A trader should not rely on it without a fresh 2020-2026 test on ES.

### Gaps
- No 2022-2026 academic update on the pre-FOMC drift in ES was retrieved.
- Month-end and turn-of-month intraday rebalancing flows (pension and balanced-fund rebalancing into the last hours of the month) were not covered by retrieved academic sources.

## 7. Bitcoin (CME BTC/MBT) intraday flow evidence

### Takeaway
Academic Bitcoin intraday studies use spot exchange data, not CME futures, and find both momentum and reversal depending on horizon. No study was found on dealer, institutional or COT-driven intraday effects specific to CME BTC/MBT.

### Cited Findings
- **Shen, Urquhart & Wang (2022), "Bitcoin intraday time-series momentum," Financial Review.** Using volume-clock bars, the first half-hour positively predicts the last half-hour. The effect is driven by liquidity provision rather than late-informed trading — [Reading repository](https://centaur.reading.ac.uk/100181); [Birmingham](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/)
- **Wen, Bouri, Xu & Zhao (2022), "Intraday return predictability in the cryptocurrency markets: Momentum, reversal, or both," NAJEF 62:101733.** Findings not retrieved — [Econbiz](https://www.econbiz.de/Record/intraday-return-predictability-in-the-cryptocurrency-markets-momentum-reversal-or-both/10013534113)
- **Munich study.** Significant negative first-order autocorrelation at 1-, 2- and 4-hour frequencies (mean reversion), attributed to overreaction and leveraged liquidations — [LMU](https://epub.ub.uni-muenchen.de/97651/)
- **Bouri, Lau, Saeed, Wang & Zhao (2021), IRFA.** Intraday return-curve strategies show profitable opportunities — [Reading](https://centaur.reading.ac.uk/97607)

### Inferences
- CME BTC trades nearly 24 hours on weekdays, but liquidity concentrates in US hours. Spot-market evidence (2010s-early 2020s) may not transfer to the post-ETF (2024+) regime, in which ETF creation and redemption around the 4 PM ET benchmark price may create closing-time flows. That last point is untested in any source found.

### Gaps
- No academic paper was found on CME Bitcoin futures intraday seasonality, on ETF-driven flows at the 4 PM benchmark, or on COT-based predictability.
