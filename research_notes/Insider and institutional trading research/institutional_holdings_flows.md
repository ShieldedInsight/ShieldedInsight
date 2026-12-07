# Institutional-investor trading as a return signal (daily to quarterly horizons): 13F holdings, hedge-fund cloning, herding, fund-flow pressure, rebalancing, index reconstitution

Compiled 2026-12-07. Method note: about 16 web searches. Direct fetches of nber.org and edhec.edu failed because those hosts are blocked in this session's network, so most numbers come from search-result abstracts and summaries. Anything not checked this session is labelled "recalled, not verified" and placed under Gaps or Inferences, never under Cited Findings.

---

## 1. 13F holdings, herding, hedge-fund cloning and "best ideas"

### Takeaway
Hedge funds' 13F "best ideas" and the holdings they keep confidential do carry stock-level alpha in backtests: about 1 to 2.5%+ per quarter for best ideas, and 5 to 7.5% a year for confidential holdings. These are multi-month, single-stock effects. The live record of a 13F-clone product is poor: GURU has lagged the S&P 500 by roughly 5 percentage points a year over 5 and 10 years. Nothing here has ES/NQ index-futures content.

### Cited Findings
- **Cohen, Polk and Silli, "Best Ideas"** (working paper from 2008; LSE eprint 24471). A manager's highest-conviction holdings beat the market and the rest of the manager's portfolio by about **1 to 2.5% per quarter**, depending on specification. Popular summaries quote 1 to 4% per quarter. For hedge funds, **small funds' best ideas beat large funds' best ideas by about 15% a year**. The sample covers mutual funds and hedge funds, mostly 1991 to 2005. The SSRN ID (1364827) was not confirmed. — [LSE PDF](https://personal.lse.ac.uk/polk/research/BestIdeas.pdf); [LSE repository](https://researchonline.lse.ac.uk/id/eprint/24471); [HBS Working Knowledge](https://hbswk.hbs.edu/item/best-ideas); [Motley Fool summary](https://www.fool.com/investing/general/2010/10/18/best-buys-now.aspx)
- **Angelini, Iqbal and Jivraj (2019), "Systematic 13F hedge fund alpha"** (Imperial College; listed with an SSRN link). The authors apply the Cohen-Polk-Silli tests to hedge-fund 13Fs and build conviction and consensus measures. A combined strategy beats the S&P 500 by **3.80% a year**, with a **Sharpe ratio of 0.75**, over **Q1 2004 to Q2 2019**. The edge depends on picking managers with longer-term views. This is a backtest, and the lag treatment needs checking. — [Imperial Spiral](https://spiral.imperial.ac.uk/entities/publication/59bae988-0303-450f-8b11-62ebe5d8cb03)
- **Agarwal, Jiang, Tang and Yang (2013), "Uncovering Hedge Fund Skill from the Portfolio Holdings They Hide," JF 68:739-783.** Holdings filed under confidential treatment (delayed disclosure, usually up to one year) earn significantly higher abnormal returns than the same funds' regular holdings, at horizons of 2 to 12 months. The 12-month difference is about **5.2 to 7.5% annualised**. The main motives for hiding are private information and price impact. — [Columbia page](https://business.columbia.edu/faculty/research/uncovering-hedge-fund-skill-portfolio-holdings-they-hide); [WP PDF](https://business.columbia.edu/sites/default/files-efs/pubfiles/6037/Hedge_fund_skill.pdf); [JFQA follow-up on confidential 13Fs](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/why-do-hedge-funds-avoid-disclosure-evidence-from-confidential-13f-filings/D26B3BC0EF07E387B4E80519565C33E8)
- **Implication for cloners:** the alpha sits in exactly the positions a 13F cloner cannot see when they are filed. — same sources as above
- **Mixed cloning evidence elsewhere:**
  - A Wharton analytics deck concludes that you can copy hedge-fund returns over the long run from 13Fs, but that picking the top funds is very hard. — [Wharton slides](https://finance.wharton.upenn.edu/~mrrobert/resources/Analytics/2022-blp-phase3-slides.pdf)
  - A 2024 master's thesis found its piggyback strategy failed to outperform from **May 2018 to November 2023**, matching the S&P 500 before costs. — [search summary via CXO/UCP listing](https://repositorio.ucp.pt/bitstreams/3a7cc5d4-073d-40bf-b7d5-8f4cf18a12f1/download)
  - CXO Advisory tracks 13F clone performance. — [CXO](https://www.cxoadvisory.com/miscellaneous/form-13f-clone-portfolio-performance/)
- **GURU (Global X Guru Index ETF)**
  - Launched **4 June 2012**. It holds the top 13F positions of a selected group of hedge funds. Expense ratio is **0.75%**. — [Global X](https://globalxetfs.com/funds/Guru); [AAII](https://www.aaii.com/security/ticker/GURU)
  - Performance against the S&P 500 total return:
    - Five years (as Schwab reports it): **+7.1% vs +13.8%** a year.
    - Ten years (PortfolioSlab, date not stated): **5.88% vs 10.77%** a year.
    - 2026 year to date through September: **+8.3% vs +12.7%**.
    - Maximum drawdown: **-38.5%**, reached 14 Oct 2022.
  - Sources: [Schwab](https://www.schwab.wallst.com/Prospect/Research/etfs/performance.asp?symbol=guru); [PortfolioSlab](https://portfolioslab.com/symbol/GURU)
- **Chen and Zimmermann, "Open Source Cross-Sectional Asset Pricing," CFR 11(2) 2022 (SSRN 3604626).**
  - Reproduces 319 characteristics, including several institutional-ownership signals.
  - Reproduced t-stats line up with the originals: slope 0.88, R² 82%.
  - **98%** of the 180 clearly significant originals reproduce with t > 1.96.
  - Data are updated every year at openassetpricing.com.
  - Sources: [SSRN](https://papers.ssrn.com/abstract=3604626); [Fed FEDS version](https://www.federalreserve.gov/econres/feds/open-source-cross-sectional-asset-pricing.htm)

### Inferences
- Even in the paper's own backtest, the cloning edge is small: about 3.8% a year, Sharpe 0.75, using hand-picked managers. A 45-day filing lag, the 0.75% fee and turnover consume most of it, which fits GURU's 5 to 6 point annual shortfall. Momentum and crowding exposure in hedge-fund top holdings probably explain the deep 2022 drawdown.
- These are holding-period signals measured in quarters. They have no session-level or ES/NQ content.

### Gaps
- **Recalled, not verified this session:**
  - Wermers (1999, JF 54:581-622), "Mutual Fund Herding and the Impact on Stock Prices": stocks that herds buy beat stocks that herds sell by about **4% over the next six months**, mostly in small caps (1975-1994).
  - Sias (2004, RFS 17:165-206), "Institutional Herding": institutional demand persists from quarter to quarter, which he attributes mainly to institutions following each other.
  - Brunnermeier and Nagel (2004, JF), "Hedge Funds and the Technology Bubble": hedge funds rode the tech bubble and cut exposure before the 2000 peak.
  - Jiao, Massa and Zhang (2016, JFE), "Short selling meets hedge fund 13F": stocks that hedge funds buy while short interest falls do well, and the reverse.
  - Wermers' herding-measure results are generally reported to weaken in later samples.
  - McLean and Pontiff (2016, JF 71:5-32): across 97 predictors, returns are about **26% lower out of sample** and **58% lower after publication**.
- I could not open the Chen-Zimmermann per-signal post-publication returns for the institutional-ownership signals (for example change in breadth of ownership, which is Chen-Hong-Stein 2002, and institutional ownership among high-short-interest stocks). Check openassetpricing.com.
- Data availability is from general knowledge, not checked this session:
  - **13F data** are free on SEC EDGAR, with quarterly structured datasets on the SEC 13F data-sets page.
  - **Deadline:** 45 days after quarter end.
  - **Threshold:** filers with at least $100m in 13(f) securities.
  - The SEC's 2020 proposal to raise the threshold to $3.5bn was not adopted.
  - The **2023 Form SHO / short-position reporting** rule was adopted. Its status after court challenges needs checking.
- No verified since-inception GURU-vs-SPX figure was found.

---

## 2. Mutual-fund flow pressure, fire sales, dumb money and ETF flows

### Takeaway
Flow-induced trading moves stock prices temporarily and then reverses. That holds over quarters (Coval-Stafford, Lou) and over days for ETF arbitrage (Ben-David et al.). Expected flows can be predicted from past fund returns, but the standard measure has a mechanical-correlation flaw (Wardlaw 2020). Nearly all of this is stock-level and multi-week. The ETF-flow channel is the one that works over days.

### Cited Findings
- **Coval and Stafford (2007), "Asset fire sales (and purchases) in equity markets," JFE 86(2):479-512 (NBER w11357).**
  - Sample: 1980-2003 (the journal abstract says 1980-2004).
  - Funds with large outflows (inflows) sell (buy) the stocks they already hold. That creates price pressure in stocks held in common, which later reverses.
  - Liquidity providers who trade against constrained funds earn **highly significant** returns.
  - The commonly quoted strategy return was not confirmed this session.
  - Sources: [IDEAS](https://ideas.repec.org/a/eee/jfinec/v86y2007i2p479-512.html); [NBER](https://www.nber.org/papers/w11357)
- **Lou (2012), "A Flow-Based Explanation for Return Predictability," RFS 25(12):3457-3489.**
  - Adds up flow-induced trading across all mutual funds into a stock-level demand shock.
  - Because flows are predictable, the **expected** part of flow-induced trading forecasts stock and fund returns over the **following year**, which then **reverse in later years**.
  - It can fully account for fund performance persistence and the "smart money" effect, and partly accounts for stock momentum.
  - Sources: [IDEAS](https://ideas.repec.org/a/oup/rfinst/v25y2012i12p3457-3489.html); [LSE](https://eprints.lse.ac.uk/46328)
- **Wardlaw (2020), "Measuring Mutual Fund Flow Pressure as Shock to Stock Returns," JF 75(6):3221-3243.**
  - The standard Edmans-Goldstein-Jiang style outflow-pressure measure (MFFlow) is mechanically a function of the stock's own realised return in the outflow quarter. It is therefore not an exogenous shock.
  - This is a key failed-validity result for the flow-pressure literature.
  - Sources: [IDEAS](https://ideas.repec.org/a/bla/jfinan/v75y2020i6p3221-3243.html); [CFA FAJ 2025, "Measuring mutual fund flows"](https://rpc.cfainstitute.org/research/financial-analysts-journal/2025/measuring-mutual-fund-flows)
- **Ben-David, Franzoni and Moussawi (2018), "Do ETFs Increase Volatility?," JF 73(6):2471-2535 (NBER w20071).**
  - A one-standard-deviation rise in ETF ownership goes with about **16% higher daily stock volatility**.
  - Flow and arbitrage shocks pass through to the underlying stocks.
  - Prices **revert after large ETF flows, within a few days**, which suggests noise.
  - Identification uses Russell 1000/2000 switches.
  - Sources: [NBER digest](https://www.nber.org/digest/sep14/do-etfs-increase-stock-volatility); [NBER WP](https://www.nber.org/papers/20071)

### Inferences
- **ETF primary-market flows** (daily creations and redemptions) are the only flow channel here that works over a short horizon. They are public with a one-day lag from issuer files and vendors. A large flow into SPY or QQQ is a pressure-then-reversal signal over days. It is not a clean ES/NQ intraday signal, because ETF arbitrage itself runs through futures and baskets.
- Mutual-fund flow pressure can be predicted from public data in principle: past fund returns predict flows, and holdings come from N-PORT and 13F. But holdings arrive quarterly with a lag, and Wardlaw's critique means naive constructions are contaminated by the stock's own return.

### Gaps
- **Recalled, not verified:**
  - Frazzini and Lamont (2008, JFE 88:299-322), "Dumb money": stocks with high retail inflows underperform low-inflow stocks by about **0.85% a month** over the following years (1980-2003).
  - Lou, Polk and related work on flows (for example Lou-Polk "Comomentum," 2022 RFS) was not checked.
- Post-2010 survival of the Coval-Stafford and Lou effects was not verified.
- Data availability is from general knowledge, not checked this session:
  - Weekly mutual-fund flows: ICI.
  - Daily ETF flows: issuer shares-outstanding files and vendors.
  - Monthly holdings: N-PORT, made public quarterly with a 60-day lag.

---

## 3. Calendar rebalancing, turn of the month and the "dash for cash"

### Takeaway
This is the strongest area for index-futures timing.
- Harvey, Mazzoleni and Melone (2025) show that predictable pension and balanced-fund rebalancing lowers next-day equity returns by about 17bp when equities are overweight. The trades can be front-run with public data and cost investors about $16bn a year.
- Etula et al. (RFS 2020) tie the turn-of-the-month pattern to institutions selling for month-end cash, with a reversal near day T-4 before month end.
- McConnell and Xu show the turn-of-the-month premium (last day plus first three days) holds through 2005.

### Cited Findings
- **Harvey, Mazzoleni and Melone, "The Unintended Consequences of Rebalancing," NBER WP 33554 (March 2025).**
  - The PDF carries SSRN ID **5122748**. A December 2025 version is on the AFA site.
  - When equities are overweight relative to target weights, funds sell stocks and buy bonds. Equity returns then fall about **17bp over the next day**.
  - Estimated cost to investors: **about $16bn a year**, or about $200 per US household.
  - The trades are predictable, so other participants front-run them.
  - Randomising rebalancing dates would cut the cost to about **0.5bp**.
  - Sources: [NBER](https://www.nber.org/papers/w33554); [AFA Dec-2025 version](https://afajof.org/management/viewp.php?n=144452); [OSU Fisher summary](https://fisher.osu.edu/news/portfolio-rebalancing-and-its-unintended-consequences); [CFA Enterprising Investor](https://rpc.cfainstitute.org/blogs/enterprising-investor/2025/rebalancings-hidden-cost-how-predictable-trades-cost-pension-funds-billions); [RePEc](https://ideas.repec.org/p/nbr/nberwo/33554.html)
- **Etula, Rinne, Suominen and Vaittinen (2020), "Dash for Cash: Monthly Market Impact of Institutional Liquidity Needs," RFS 33(1):75-111.**
  - The monthly payment cycle produces recurring patterns in liquid markets across many countries.
  - Costs of equity and debt capital rise temporarily around month-end cash dates.
  - Institutions, including pensions and mutual funds, sell a few days before month end to raise cash. Settlement conventions shape the timing.
  - A course slide summarising the paper shows a strong market-wide reversal at **T-4 before month end** in stocks and bonds, and cites about **30bn a year** in timing losses. That figure is unverified.
  - Sources: [OUP RFS](https://academic.oup.com/rfs/article/33/1/75/5494694); [Aalto final PDF](https://beta.aalto.fi/sites/g/files/flghsv161/files/2021-03/dashforcashpaper_final_complete.pdf); [Aalto research portal](https://research.aalto.fi/en/publications/dash-for-cash-monthly-market-impact-of-institutional-liquidity-ne/)
- **McConnell and Xu (2008), "Equity Returns at the Turn of the Month," FAJ 64(2):49-64 (SSRN 917884).**
  - Full sample **1926-2005**: average daily value-weighted market return over the 4-day turn of the month (last day plus first 3 days) is **0.15%** (equal-weighted 0.22%).
  - **1987-2005**: **0.14% vs -0.01%** on the other days (equal-weighted 0.24% vs 0.04%). These figures come from CXO's summary.
  - The effect appears in **31 of 35 countries**.
  - The authors find **no** evidence that volume or equity mutual-fund flows are higher at the turn of the month, and call it a "puzzle."
  - This conflicts with the Etula et al. institutional-cash explanation.
  - Sources: [CFA FAJ](https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/equity-returns-at-the-turn-of-the-month); [Purdue WP](https://docs.lib.purdue.edu/ciberwp/43); [CXO summary](https://www.cxoadvisory.com/calendar-effects/the-turn-of-the-month-effect/)

### Inferences
- Rebalancing pressure is the one institutional-flow signal with direct **ES/NQ content over one session**.
  - It can be computed from public data: month-to-date or quarter-to-date equity vs bond performance against a 60/40-style target.
  - Expected direction: when equities have outperformed into month or quarter end, expect equity selling and futures weakness in the last days and around the close. The reverse when bonds have outperformed.
  - The HMM randomisation proposal implies the trade is crowded and well known, so expect the edge to shrink after 2025 publication (McLean-Pontiff style).
- Pairing the turn-of-the-month premium with the dash-for-cash dip a few days before month end gives a simple calendar template for index futures. Its post-2005 strength should be checked out of sample.
- Window dressing (quarter-end buying of winners) is a stock-level effect. It was not researched here.

### Gaps
- **Not verified:**
  - HMM's exact sample period, whether they use futures (ES, TY) or cash indices, the intraday timing (close-of-day versus the next session), and the Sharpe of the front-running strategy. The PDF hosts were blocked.
  - Lakonishok and Smidt (1988, RFS) original turn-of-the-month numbers (recalled: the 1897-1986 DJIA showed a turn-of-month return premium). Not checked.
  - Post-2010 turn-of-the-month performance. No recent out-of-sample study was retrieved.
  - Window-dressing papers, for example Lakonishok-Shleifer-Thaler-Vishny 1991 and Ng-Wang 2004.

---

## 4. Index reconstitution: S&P 500, Russell, Nasdaq-100

### Takeaway
The S&P 500 inclusion premium has largely disappeared:
- about 3.4% in the 1980s;
- about 7.4 to 7.6% in the 1990s;
- under 1%, about 0.8%, in the last decade (Greenwood-Sammon, JF 2025).

Russell reconstitution still shows pre-event pressure and a modest post-event reversal of about 2% over 20 days (Dimensional, 2014-2023). All of this is stock-level. The index-futures effect is limited to closing-auction liquidity and volume on reconstitution day.

### Cited Findings
- **Greenwood and Sammon, "The Disappearing Index Effect," JF 80(2):657-698 (April 2025); SSRN 4294297; NBER w30748.**
  - Announcement abnormal return for S&P 500 additions: about **7.4%** in the 1990s, falling to **under 1%** recently.
  - The HKS summary gives 1980s **3.4%**, 1990s **7.6%**, past decade **0.8%**.
  - Drivers:
    - more additions are migrations from the S&P MidCap 400, which creates offsetting trades;
    - additions are more predictable (the "largest eligible firm" rule);
    - markets are more liquid;
    - the type of firms added has changed.
  - The effect shrank even as S&P 500 index funds grew to about **7% of market cap**.
  - Sources: [SSRN](https://papers.ssrn.com/abstract=4294297); [IDEAS/JF](https://ideas.repec.org/a/bla/jfinan/v80y2025i2p657-698.html); [HKS summary](https://www.hks.harvard.edu/centers/mrcbg/programs/growthpolicy/disappearing-index-effect); [Alpha Architect](https://alphaarchitect.com/2024/11/disappearing-index-effect/)
- **Russell reconstitution (Dimensional, 2014-2023 data).**
  - Stocks migrating between the Russell 1000 and 2000 show price pressure before reconstitution and a reversal of about **2% over the 20 trading days after**.
  - Volume on reconstitution day is about **12x normal for migrating deletions** and **10x for migrating additions**.
  - The pressure is smaller than for non-migrating additions and deletions.
  - Source: [Dimensional](https://www.dimensional.com/us-en/insights/even-migrating-stocks-face-index-reconstitution-costs)
- **FTSE Russell's view (2024).** Traders anticipate the changes, so moves on reconstitution day can run against intuition. Reconstitution day is among the highest-volume days of the year. This is the index provider's claim, not a measured study.
  - Source: [LSEG/FTSE Russell](https://www.lseg.com/en/insights/ftse-russell/what-you-need-to-know-about-this-years-russell-recon)

### Inferences
- **For ES, NQ and RTY**, reconstitution is mainly an event about closing-auction volume and liquidity: the S&P quarterly rebalance on the third Friday of Mar/Jun/Sep/Dec, the June Russell reconstitution, and the December Nasdaq-100 annual reconstitution. It does not give a directional index return signal, because index-level net demand from adds and deletes roughly cancels. Directional edges are in single stocks, and mostly arbitraged away for S&P 500 additions.
- Russell has moved to semi-annual reconstitution. Separately, an under-the-radar pattern may exist, and it is not cited here: specials such as the 2023 Nasdaq-100 special rebalance cut mega-cap weights. These deserve checking.

### Gaps
- **Recalled, not verified:**
  - Patel and Welch (2017), "Extended Stock Returns in Response to S&P 500 Index Changes" (RAPS): post-2000 inclusion effects are small and partly reverse.
- Not found:
  - an independent 2023-2025 event study of Russell reconstitution;
  - any academic study of Nasdaq-100 annual-reconstitution returns;
  - the 2023 Nasdaq-100 special rebalance;
  - published dates for FTSE Russell's semi-annual (June and December) reconstitution.

---

## 5. Which signals have ES/NQ content usable intraday or over one session, and which are stock-level multi-week holds

### Takeaway
Only the calendar and rebalancing-flow effects (pension and balanced-fund month- and quarter-end rebalancing; turn of month and dash for cash) map naturally onto index futures over one session to a few days. Signals from 13F, herding, cloning, fund flows and index-inclusion are stock-level, at horizons of 1 to 12 months, and their value has decayed or is lost to lags.

### Cited Findings
- **Index-level, daily horizon:**
  - Rebalancing pressure: **-17bp next day** when equities are overweight, about $16bn a year in costs. — [NBER 33554](https://www.nber.org/papers/w33554)
  - Turn-of-month premium: 0.14 to 0.15% a day over the 4-day window. — [CFA FAJ](https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/equity-returns-at-the-turn-of-the-month)
  - Month-end cash selling with a reversal around T-4. — [RFS](https://academic.oup.com/rfs/article/33/1/75/5494694)
- **Stock-level, multi-week to multi-month:**
  - Best ideas: 1 to 2.5% per quarter. — [LSE](https://personal.lse.ac.uk/polk/research/BestIdeas.pdf)
  - Confidential holdings: 2 to 12 months. — [Columbia](https://business.columbia.edu/faculty/research/uncovering-hedge-fund-skill-portfolio-holdings-they-hide)
  - Lou flow pressure: 1 year, then reversal. — [IDEAS](https://ideas.repec.org/a/oup/rfinst/v25y2012i12p3457-3489.html)
  - Coval-Stafford fire sales: quarters. — [IDEAS](https://ideas.repec.org/a/eee/jfinec/v86y2007i2p479-512.html)
  - Russell migration reversal: 20 days. — [Dimensional](https://www.dimensional.com/us-en/insights/even-migrating-stocks-face-index-reconstitution-costs)
- **Live 13F-cloning record:** GURU trails the S&P 500 by about 5 percentage points a year. — [Schwab](https://www.schwab.wallst.com/Prospect/Research/etfs/performance.asp?symbol=guru); [PortfolioSlab](https://portfolioslab.com/symbol/GURU)

### Inferences
- For an ES/NQ day trader, the actionable items are:
  1. A month-end and quarter-end rebalancing estimate (equity vs bond month-to-date return gap), used as a directional tilt for the last 1 to 3 sessions of the month and the next-day effect.
  2. Turn-of-month seasonality: last day plus first three days.
  3. Elevated closing-auction volume and volatility on index rebalance and reconstitution days, which affects how wide stops need to be and whether to be flat by the close.
- All of these are well published. The rebalancing paper came out in 2025, so expect decay. Validate on post-publication data before trading.

### Gaps
- No study found that measures these effects intraday in ES/NQ: for example, the timing of quarter-end pension selling in the last hour or MOC imbalances. HMM's intraday or futures design was not verifiable this session because the NBER and EDHEC hosts were blocked.
- No post-publication decay estimates specific to these calendar effects were found.
