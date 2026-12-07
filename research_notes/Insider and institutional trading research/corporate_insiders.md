# Legal Corporate Insider Trading (SEC Form 4) as a Return Signal

Research notes compiled December 2026. Scope: legal, publicly reported insider trades (Forms 3/4/5) only.

**Research-environment caveat (read first):** In this session only web *search* worked. Direct page fetches to papers.ssrn.com, nber.org, alphaarchitect.com, interactivebrokers.com and clsbluesky.law.columbia.edu were blocked by the sandbox network. sec.gov was reachable. Most numbers below therefore come from abstracts, journal/RePEc listings, author blog posts and search-result excerpts, not from the papers' tables. Where a figure is commonly cited but could not be checked here, it is listed under **Gaps** as "recalled, unverified". The writer should not promote those to facts without checking.

---

## 1. Foundational papers: what is the documented edge?

### Takeaway
Since the 1970s-1990s samples, the evidence has been consistent: insider **purchases** predict positive abnormal returns of roughly 0.4-0.8% per month, while insider **sales** carry little or no reliable signal. The edge is concentrated in "opportunistic" (non-routine) trades. Cohen-Malloy-Pomorski (2012) report 82 bp/month value-weighted for opportunistic insiders and about zero for routine insiders (1986-2007 sample). Whether the edge is stronger in small firms is disputed (Lakonishok-Lee yes, Jeng-Metrick-Zeckhauser no).

### Cited Findings
**Seyhun (1986, JFE; 1988, J. Business; 1992, QJE; 1998 book "Investment Intelligence from Insider Trading")**
- Seyhun's 1986/1988 conclusion, as summarized by later papers: outsiders **cannot** earn abnormal profits by copying insiders, at either the firm level or the market level, once transaction costs and reporting lags are counted. — [Masson & Madhavan, Cornell](https://masson.economics.cornell.edu/docs/02Masson-Madhavan-InsiderTrading.pdf)
- Seyhun (1988, J. Business 61(1):1-24): uses about 60,000 open-market insider trades, 1975-1981. Net aggregate insider trading in a month is significantly and positively correlated with the market return over the next 2 months. — [IDEAS/RePEc](https://ideas.repec.org/a/ucp/jnlbus/v61y1988i1p1-24.html)
- Seyhun (1992, QJE 107(4):1303-1331): the aggregate net number of open-market insider purchases and sales predicts up to 60% of the variation in one-year-ahead aggregate stock returns, 1975-1989. — [IDEAS/RePEc](https://ideas.repec.org/a/oup/qjecon/v107y1992i4p1303-1331..html)

**Lakonishok & Lee (2001), "Are Insider Trades Informative?", RFS 14(1):79-111 (NBER w6656)**
- Sample: all NYSE, AMEX and Nasdaq firms, 1975-1995. — [IDEAS/RePEc](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html)
- Predictive power comes from **purchases**. Insider selling has no predictive ability. Cross-sectional predictability is driven by **smaller firms**. — [IDEAS/RePEc](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html); [LSV full text](https://www.lsvasset.com/pdf/research-papers/Insider-Trades-Informative.pdf)
- Little market movement occurs when insiders trade or when they report their trades to the SEC. Most of the drift comes later. — [IDEAS/RePEc](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html)
- No sign that predictability weakened during 1975-1995. — [LSV full text](https://www.lsvasset.com/pdf/research-papers/Insider-Trades-Informative.pdf) (via search excerpt)
- In aggregate, insiders are contrarian, but they predict market moves better than simple contrarian strategies. — [IDEAS/RePEc](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html)

**Jeng, Metrick & Zeckhauser (2003), "Estimating the Returns to Insider Trading: A Performance-Evaluation Perspective", REStat 85(2):453-471 (NBER w6913)**
- Method: calendar-time portfolios of insider holdings (the insiders' own returns, measured from the trade date). Purchases earn abnormal returns of **more than 6% per year** (about 50 bp/month). Sales earn no significant abnormal returns. — [Harvard Kennedy School listing](https://www.hks.harvard.edu/publications/estimating-returns-insider-trading-performance-evaluation-perspective); [RePEc](https://econpapers.repec.org/RePEc:tpr:restat:v:85:y:2003:i:2:p:453-471)
- In the 1999 working-paper version (transactions 1975-1996), the purchase portfolio earned about **40 bp/month**. — [NBER w6913 / Wharton WP](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2014/04/9919.pdf)
- Abnormal returns are **not** significantly different between small and large firms, which contradicts Lakonishok-Lee. Top executives do not earn more than other insiders. The cost of insider trading to non-insiders is about 10 cents per $10,000 traded. — [Harvard scholar PDF](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/rzeckhauser/files/insider_trading.pdf)
- About **one-quarter** of the abnormal return accrues within the first 5 days after the trade, and about **half within the first month**. This matters for filing-lag analysis. A separate calendar-time estimate puts the remaining abnormal performance at 52-68 bp/month. — [Aalto thesis citing the literature](https://aaltodoc.aalto.fi/bitstreams/fbbd1ec6-d5b4-44dd-881d-144ffd0ea21c/download) (search excerpt; attribution of the "1/4 in 5 days" figure to JMZ is consistent with the JMZ PDF but was not confirmed from its table)

**Cohen, Malloy & Pomorski (2012), "Decoding Inside Information", Journal of Finance (NBER w16454)**
- Sample: Thomson Reuters insider filings, January 1986 to December 2007. — [NBER w16454](https://www.nber.org/papers/w16454)
- "Routine" insiders trade in the same calendar month in each of the past 3 years. Everyone else is "opportunistic". The classification uses the trade's timing within the year and the insider's history of similar past trades. — [NBER](https://www.nber.org/papers/w16454); [Harvard CorpGov summary](https://corpgov.law.harvard.edu/2012/02/03/decoding-inside-information)
- Routine trades make up **more than half** of all insider trades. — [NBER](https://www.nber.org/papers/w16454)
- A portfolio of opportunistic traders earns **82 bp/month value-weighted** abnormal return. Routine traders earn about **0**. — [NBER](https://www.nber.org/papers/w16454); [NBER Digest](https://www.nber.org/digest/apr11/decoding-inside-information)
- Opportunistic trades predict firm news, analyst-forecast revisions, management forecasts and earnings-announcement returns. Routine trades do not. Opportunistic trading raises the probability of SEC enforcement. Institutions appear to mimic opportunistic trades. — [NBER](https://www.nber.org/papers/w16454)

**Other notable later work**
- Alldredge & Cicero (2015), "Attentive Insider Trading", JFE 115(1):84-101: insiders can profit by trading quickly on *public* information about economically linked firms (e.g., customers) that outsiders are slow to process. — [IDEAS/RePEc](https://ideas.repec.org/a/eee/jfinec/v115y2015i1p84-101.html)
- Cziraki & Gider (SSRN 2887628, 2019, "Perks or Peanuts? The Dollar Profits to Insider Trading"): the typical insider's **dollar** profits are small. Uses a 20-day post-trade window. — [Wharton PDF](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/03/CZiraki.pdf); [ABFER 2017 version](https://abfer.org/media/abfer-events-2017/annual-conference/corporate-finance/ac2017p2014_perks_or_peanuts_the_dollar_profits_to_insider_trading.pdf)
- Wintoki (2016 working paper; 2020 J. Corporate Finance): accounting for the *sequence/pattern* of an insider's trades reveals returns that simple averages hide. Abnormal returns are larger when insiders report after the market closes. — [Wichita WP](https://www.wichita.edu/academics/business/accountancy/documents/InsiderTradingPatternsWintokiNov2016.pdf); [JCF 2020 PDF](https://mbwintoki.github.io/files/21_JCF_2020_Wintoki.pdf)

### Inferences
- Across all of these papers, the investable part of the signal is the **purchase** side, filtered to non-routine trades. The sell side is weak except in special cases (see Section 3).
- CMP's 82 bp/month and JMZ's about 50 bp/month are measured from the **trade date** over pre-2008 samples. They are upper bounds on what an outsider can earn today.

### Gaps
- **Recalled, unverified:** Seyhun (1986) reports roughly +3-4% abnormal return for purchases and roughly -2% for sales over about a 300-day window, and finds the signal is stronger for top executives and larger trades. The exact figures and t-stats could not be fetched.
- **Recalled, unverified:** Lakonishok-Lee's 12-month return spread between high and low net-purchase-ratio portfolios, which is reportedly several percent and larger in small caps. Exact numbers were not retrieved.
- CMP's equal-weighted numbers, t-stats, and their separate buy vs. sell results were not retrieved because the NBER PDF was blocked.
- Ali & Hirshleifer (2017, JFE, "Opportunism as a firm and managerial trait") was not found in searches.

---

## 2. The outsider's edge after the Form 4 is public (filing date vs. trade date); which subsets keep it

### Takeaway
After SOX Section 403 (Aug 2002) required Form 4 filing within 2 business days, filings became more informative. Two-day post-filing CARs rose from about 0.32% to about 1.13% for purchases. However, much of the return accrues within days of the trade, and a January 2026 SSRN paper (secondhand reports only) claims that 70-80% of insider alpha now falls between the transaction and its public filing. Clustered, executive, opportunistic and small or high-asymmetry purchases keep the most edge.

### Cited Findings
- **SOX §403 rule change:** Before August 2002, a Form 4 was due within 10 days after the end of the month of the trade, so lags could reach about 40 days. After SOX, it is due within 2 business days. — [Harvard CorpGov, Brochet](https://corpgov.law.harvard.edu/2009/10/30/sox-and-insider-trades/)
- **Brochet (2010, The Accounting Review), "Information Content of Insider Trades before and after the Sarbanes-Oxley Act":** every result except returns around insider-*sale* filings indicates that SOX **increased** the information content of Form 4 filings. Supplementary tests support a causal role for §403. — [Harvard CorpGov](https://corpgov.law.harvard.edu/2009/10/30/sox-and-insider-trades/)
- **Hossain (Dec 2010), via CXO summary:** 2-day CAR starting on the Form 4 filing date. Purchases earn +1.13% post-SOX vs. +0.32% pre-SOX. Sales earn -0.54% vs. -0.19%. SOX and the credit crisis both increased informativeness. Note: the window starts *on* the filing date, so part of it may not be capturable. — [CXO Advisory](https://cxoadvisory.com/investing-expertise/evolving-informativeness-of-insider-trading)
- **Ozlen & Batumoglu (SSRN, Jan 2026), "The Death of Insider Trading Alpha: Most Returns Occur Before Public Disclosure":** reported to find that **70-80%** of insider-trading alpha falls in the window between the transaction date and the public Form 4. On this view, an end-of-day Form 4 pipeline is too slow. Exception: large single-director purchases had their price move concentrated on the filing day itself. A follow-on analysis of cluster buys found a prior-day excess return of +1.61%, with same-day and next-day excess returns about 0. — [Tommi Johnsen Substack](https://tommijohnsen.substack.com/p/most-of-the-insider-trading-alpha); [Alpha Architect](https://alphaarchitect.com/insider-trading-signals/) (secondary sources only; the SSRN ID and author names are not verified, and sources disagree on the first-name spelling)
- **Pre-filing price moves:** an AEA 2020 paper finds that prices move before EDGAR filing timestamps for several form types, including Form 4, and the effect persists after the SEC's March 2015 server fix. — [AEA 2020](https://aeaweb.org/conference/2020/preliminary/paper/ysbrKYQS)
- **Clusters:** cluster purchases earn about **3.8%** abnormal return over 21 trading days vs. about **2%** for non-cluster purchases. The gap widens to 2.5% at 90 days. Cluster buys by executives beat cluster buys by directors, and joint executive+director clusters beat executive-only clusters. — [McGill eScholarship (search excerpt)](https://escholarship.mcgill.ca/downloads/9019s756x) (source attribution is approximate; the excerpt did not name the paper)
- **CEO vs. CFO is contested:** a UK study finds CEO buys more informative than CFO buys. Another paper finds CFO trades earn higher abnormal returns than CEO trades. — [Hull repository](https://hull-repository.worktribe.com/OutputFile/436869); [Swansea WP2018-10](https://rahwebdav.swan.ac.uk/repec/pdf/WP2018-10.pdf) (search excerpts; mapping of each claim to each source not confirmed)
- **Small vs. large firms:** Lakonishok-Lee find small firms drive the predictability. JMZ find no significant difference by size. — [RePEc LL](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html); [JMZ PDF](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/rzeckhauser/files/insider_trading.pdf)
- **Insider purchases after short-interest spikes** are studied as a possible *false* signaling device. Not every insider buy is informative. — [AEA 2017](https://www.aeaweb.org/conference/2017/preliminary/paper/Dfizas4D)

### Inferences
- From an outsider's position (entering the day after filing), the most realistic expectation for a broad "all insider buys" portfolio is a fraction of the trade-date numbers. If roughly half of the first-month abnormal return accrues within about 5 days of the trade (JMZ timing) and filings now take 0-2 business days, then roughly 25-50% of the total edge is lost to the lag. The 2026 claim of 70-80% lost is more pessimistic.
- The subsets most likely to keep a post-filing edge are: opportunistic (non-routine) buys, multi-insider clusters with executives, small or illiquid firms, filings made after the close, and large direct purchases by officers. These are also the subsets that cost the most to trade (see Section 4).

### Gaps
- No primary-source, peer-reviewed estimate of **post-filing-date** returns for CMP-style opportunistic buys in a post-2010 sample was found.
- The Ozlen-Batumoglu SSRN abstract ID, sample period, t-stats and methodology could not be verified (SSRN was blocked).
- The paper behind the 3.8% vs. 2% cluster numbers could not be identified (it may be a McGill thesis).

---

## 3. Post-publication decay and recent-sample (2010-2025) evidence; sales, 10b5-1 plans and the 2022-23 amendments

### Takeaway
The large-scale replication evidence is mostly indirect. Hou-Xue-Zhang (2020) find that 65% of 452 anomalies fail |t|>1.96 under value-weighted, NYSE-breakpoint tests, and Chen-Zimmermann publish replicated long-short returns, but no insider-specific replication statistic was retrieved. Secondary evidence points to a 60-70% decline in insider abnormal returns. The 10b5-1 literature shows that plan sales were opportunistic before the 2023 amendments (Jagolinzer 2009). After the amendments, plan sales no longer precede negative returns, but returns after plan *terminations* remain positive.

### Cited Findings
- **Hou, Xue & Zhang (2020), "Replicating Anomalies", RFS 33(5):2019-2133 (NBER w23394):** with microcaps mitigated (NYSE breakpoints, value-weighted returns), **65% of 452 anomalies** fail |t|>1.96. Under a multiple-testing hurdle of t=2.78, 82% fail. **96% of the trading-frictions category** fails. Replicated anomalies are much smaller in magnitude than originally reported. — [NBER w23394](https://nber.org/papers/w23394); [RePEc](https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html)
- **Chen & Zimmermann (2022), "Open Source Cross-Sectional Asset Pricing", Critical Finance Review 11(2):207-264 (SSRN 3604626):** 319 characteristics. Reproduced t-stats regressed on the original t-stats give a slope of 0.90 and R² of 83%. 158 of 161 "clear predictors" have t>1.96. Monthly long-short returns are published free. — [SSRN 3604626](https://papers.ssrn.com/abstract=3604626); [Fed FEDS 2021-037](https://www.federalreserve.gov/econres/feds/files/2021-037pap.pdf); [Fed data page](https://www.federalreserve.gov/econres/feds/open-source-cross-sectional-asset-pricing.htm)
- **Decline in the insider anomaly:** an Aalto University thesis reports that insider-trading abnormal returns **dropped by about 60-70%** in recent periods, in line with broader anomaly decay. — [Aalto thesis](https://aaltodoc.aalto.fi/bitstreams/fbbd1ec6-d5b4-44dd-881d-144ffd0ea21c/download) (method and sample not verified; this is a thesis, not peer-reviewed)
- **Non-US replications:** FTSE-350 abnormal returns from insider trading are much lower than earlier literature reports and are similar in size to trading costs. — [PMC FTSE-350 study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8886886/)
- **Jagolinzer (2009), Management Science 55(2):224-239 (SSRN 541502):** under Rule 10b5-1, participating insiders' sales systematically follow positive and precede negative firm performance. Their abnormal forward-looking returns are larger than those of non-participating colleagues. Early termination of plans is one channel. — [IDEAS/RePEc](https://ideas.repec.org/a/inm/ormnsc/v55y2009i2p224-239.html)
- **Counter-evidence:** Sen (NYU working paper) argues that the event-study method biases the estimates. He finds abnormal returns after plan sales are small and not significant, with no difference between plan and non-plan sales. — [Sen JMP](https://pages.stern.nyu.edu/~rsen/RikSen_JobMktPaper-2.pdf)
- **Henderson, Jagolinzer & Muller (2015):** insiders using the Rule earn large abnormal returns relative to non-users, and the returns increase with disclosure. — [NBER SI 2008 draft](https://conference.nber.org/confer/2008/si2008/CL/henderson.pdf) (via search excerpt)
- **2022 amendments (SEC final rule, Federal Register 2022-27675, effective Feb 27, 2023):** introduce a cooling-off period of up to 120 days for directors and officers (the later of 90 days, or 2 business days after the 10-Q/10-K, capped at 120 days), and 30 days for other persons. They also add disclosure requirements, including a Form 4 checkbox for 10b5-1 trades. — [Federal Register](https://www.govinfo.gov/content/pkg/FR-2022-12-29/pdf/2022-27675.pdf); [Willkie summary](https://willkie.com/publications/2023/05/sec-adopts-amendments-to-rule-10b51-insider-trading-plans-and-related-disclosures)
- **Kim, Kim & Rajgopal (2025; accepted in the Journal of Accounting and Economics, 2026), "Insider Trading After the 2022 Rule 10b5-1 Amendment":** the share of 10b5-1 sales executed within 90 days of plan adoption fell from **31.1% to 1.7%**. Among insiders who had previously traded soon after adoption, plan usage fell by 8.6 percentage points. After the amendment, plan sales show flat or slightly positive abnormal returns, meaning they are no longer followed by negative returns. Insiders are less likely to sell under plans ahead of earnings misses. There is a deterrent effect on non-plan trades. Positive abnormal returns **persist after plan terminations**. Intraday price efficiency declined at firms that had relied heavily on short cooling-off periods. — [Wharton PDF](https://accounting.wharton.upenn.edu/wp-content/uploads/2025/10/KimKimRajgopal.pdf); [CLS Blue Sky summary](https://clsbluesky.law.columbia.edu/2025/07/31/insider-trading-after-the-2022-rule-10b5-1-amendment/); [JAE pre-proof/discussion](https://law.stanford.edu/wp-content/uploads/2026/08/1-s2.0-S0165410126000777-main.pdf)
- **Market-efficiency side:** another study finds that more firms adopted 10b5-1 programs and plans after the amendments, with a roughly neutral effect on market efficiency. — [CLS Blue Sky Oct 2025](https://clsbluesky.law.columbia.edu/2025/10/28/do-stricter-insider-selling-policies-impede-market-efficiency-and-hurt-innocent-players/)
- **Deng, Pan, Yan & Yang (2024):** a longer cooling-off period helps uninformed small traders only when trading plans are not subject to mandatory disclosure. — [Harvard CorpGov](https://corpgov.law.harvard.edu/?p=168006)
- **SEC data flag:** in July 2025, the SEC's Insider Transactions Data Sets for 2023-2025 were reprocessed to add the **AFF10B5ONE** element, a 10b5-1 affirmation flag. Researchers can now filter plan trades out mechanically. — [SEC data page](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets)
- **Regulatory reform and opportunistic trading (SSRN 5634530):** a related SSRN paper on 10b5-1 reform and opportunistic insider trading surfaced in search. Its content was not retrievable. — [SSRN 5634530](https://papers.ssrn.com/abstract=5634530)

### Inferences
- For a post-2023 strategy, the clean approach is to **exclude 10b5-1-flagged trades** using the Form 4 checkbox or AFF10B5ONE, and to treat non-plan sales and **plan terminations** as the residual informative sell signals.
- Because the rule now flags plan trades, the "routine" filter is easier to build than CMP's 3-year calendar heuristic. Plan trades are close to a mechanical proxy for routine trades.
- The McLean-Pontiff (2016) average decay is about 26% out-of-sample and about 58% post-publication (recalled; see Gaps). Applied to CMP's 82 bp, this would suggest roughly 35-60 bp/month on a trade-date basis. Applying the filing-lag haircut from Section 2 gives a crude, unverified guess of about 15-40 bp/month before costs for an outsider.

### Gaps
- **Recalled, unverified:** McLean & Pontiff (2016, JF) report an average anomaly decline of about 26% out-of-sample and about 58% post-publication across 97 predictors. It was not confirmed whether insider variables are in their set. Searches did not retrieve this.
- The insider-specific t-stat or status in the Chen-Zimmermann dataset and in the Hou-Xue-Zhang library could not be retrieved. Check the OpenSourceAP/CrossSection signal documentation directly.
- No peer-reviewed, US, 2010-2025 out-of-sample test of opportunistic insider buys was found in this session.
- **Recalled, unverified:** CMP report that opportunistic *sales* also predict negative returns, but more weakly. Not confirmed.

---

## 4. Implementation: costs, capacity, shorting, holding period, aggregate/index-level content

### Takeaway
Whether outsiders can profit after costs has been contested since the 1980s. Seyhun says no after costs and lags. Bettis-Vickrey-Vickrey (1997) say yes for large-volume trades. A FTSE study finds costs roughly equal the abnormal returns. The signal sits in small, illiquid names, so capacity is limited, and typical dollar profits are small. At the market level, aggregate net insider buying forecast 1-12 month US market returns in older samples (Seyhun: up to 60% of one-year return variation, 1975-89). Evidence outside the US is mixed.

### Cited Findings
- **Seyhun (1986, 1988):** outsiders cannot earn abnormal profits copying insiders at the firm or market level after transaction costs and lags. — [Masson & Madhavan](https://masson.economics.cornell.edu/docs/02Masson-Madhavan-InsiderTrading.pdf)
- **Bettis, Vickrey & Vickrey (1997), "Mimickers of Corporate Insiders Who Make Large-Volume Trades", Financial Analysts Journal 53(5):57-66:** outsiders **can** earn significant abnormal returns by mimicking large-volume insider trades, even after mean spreads plus commissions. — [CFA Institute](https://rpc.cfainstitute.org/research/financial-analysts-journal/1997/mimickers-of-corporate-insiders-who-make-large-volume-trades); [RePEc](https://ideas.repec.org/a/taf/ufajxx/v53y1997i5p57-66.html)
- **UK evidence:** after an adjustment for transaction costs, outsiders' potential short-term abnormal returns are more or less whittled down to zero. — [FMG LSE DP332](https://www.fmg.ac.uk/sites/default/files/2021-01/dp332.pdf)
- **Dollar profits are small:** Cziraki & Gider. — [Wharton PDF](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/03/CZiraki.pdf)
- **Holding-period profile:** about 1/4 of the abnormal return comes in the first 5 days and about 1/2 in the first month (JMZ timing). The remainder is spread over subsequent months, and calendar-time estimates run about 52-68 bp/month. — [Aalto thesis](https://aaltodoc.aalto.fi/bitstreams/fbbd1ec6-d5b4-44dd-881d-144ffd0ea21c/download); [JMZ](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/rzeckhauser/files/insider_trading.pdf)
- **Sales signal and shorting:** JMZ and Lakonishok-Lee find insider sales carry no significant abnormal returns. Post-SOX two-day CARs after sale filings are only -0.54%. Brochet finds SOX did *not* clearly increase informativeness around sale filings. — [JMZ](https://www.hks.harvard.edu/publications/estimating-returns-insider-trading-performance-evaluation-perspective); [CXO](https://cxoadvisory.com/investing-expertise/evolving-informativeness-of-insider-trading); [Brochet](https://corpgov.law.harvard.edu/2009/10/30/sox-and-insider-trades/)
- **Aggregate / index level:**
  - Seyhun (1988): net aggregate insider trading predicts the market return over the next 2 months (1975-81). — [RePEc](https://ideas.repec.org/a/ucp/jnlbus/v61y1988i1p1-24.html)
  - Seyhun (1992): up to 60% of the variation in 1-year-ahead market returns (1975-89). — [RePEc](https://ideas.repec.org/a/oup/qjecon/v107y1992i4p1303-1331..html)
  - Lakonishok-Lee (2001): insiders are contrarian in aggregate but predict market moves better than simple contrarian rules. — [RePEc](https://ideas.repec.org/a/oup/rfinst/v14y2001i1p79-111.html)
  - Seyhun's aggregate sell-to-buy ratio is described as having a strong record of forecasting market returns. This is a secondary columnist source. — [Investing.com](https://investing.com/analysis/insiders-are-sending-a-clear-signal-about-the-stock-market-and-the-economy-200573143)
  - "Insider sentiment and stock returns" (Dartmouth Tuck working paper) examines aggregate insider sentiment as a predictor. — [Tuck PDF](https://tuck.dartmouth.edu/uploads/content/insider_sentiment_stock_returns.pdf) (content not retrieved)
  - Across 32 countries (Int'l J. Finance & Economics, 2022), aggregate insider trading is positively associated with future market returns in the US, Asia, China, Hong Kong and India, but negatively in Germany, Austria, Ireland and Denmark. — [RePEc IJFE 27(1):802-821](https://econpapers.repec.org/RePEc:wly:ijfiec:v:27:y:2022:i:1:p:802-821)
  - Contrary evidence: some studies find that insider activity lags market moves and that market timing on insider data does not produce superior performance. A UK study finds aggregate insider trading is contrarian but does not predict market returns. — [EUR thesis](https://thesis.eur.nl/pub/73724/Bachelor_Thesis_Drini_Hoxha_558635.pdf); [Hull repository](https://hull-repository.worktribe.com/OutputFile/436869)
  - Style timing: insiders sell (buy) when markets, especially growth stocks, are overvalued (undervalued). — [Ivey PDF](https://www.ivey.uwo.ca/media/3775517/style_timing_with_insiders.pdf)
- **Intraday content:** abnormal returns are larger when insiders report after the close (Wintoki). Prices move before EDGAR filing timestamps (AEA 2020). — [Wintoki](https://www.wichita.edu/academics/business/accountancy/documents/InsiderTradingPatternsWintokiNov2016.pdf); [AEA 2020](https://aeaweb.org/conference/2020/preliminary/paper/ysbrKYQS)

### Inferences
- A practical design that follows from these findings:
  - Long-only opportunistic or cluster purchases.
  - Enter at the next open after the filing; the filing is often after the close.
  - Hold 1-6 months. Most of the remaining drift is in month 1, with a tail to 12 months.
  - Skip shorting insider sales, since the sell signal is weak and shorting small caps is costly.
- Because the edge is concentrated in small, illiquid names, round-trip costs of 1-3% (spread plus impact) can consume a large share of a 2-4% one-month edge. This is consistent with the FTSE and UK findings. Capacity is likely a small-fund or personal-account scale. This is an inference; no direct capacity study was found.
- Aggregate insider buying is best treated as a slow-moving (1-12 month) contrarian market-timing indicator with old-sample support, not a tradable intraday signal.

### Gaps
- No published post-2010 transaction-cost-adjusted or capacity study for US Form 4 mimicking strategies was found.
- No recent (2015-2025) peer-reviewed US test of aggregate insider buying predicting S&P 500 or Nasdaq returns was found.
- The cost of borrowing for shorting stocks with insider sales was not studied in any retrieved source.

---

## 5. Data available today (December 2026)

### Takeaway
Form 4 data is free from the SEC. Options are real-time EDGAR XML (rate-limited to 10 requests/second with a declared User-Agent) and quarterly flattened "Insider Transactions Data Sets" from January 2006 through 2026 Q3, which now include the 10b5-1 flag. Free aggregators such as OpenInsider exist, but their terms and coverage were not verified here.

### Cited Findings
- **SEC Insider Transactions Data Sets:**
  - Flat files extracted from the XML portion of Forms 3, 4 and 5.
  - Coverage runs from **January 2006 to September 2026**. The latest posting is **2026 Q3** (8.26 MB ZIP), and the page was last updated Sept 30, 2026.
  - Updated **quarterly**. Filings made after 5:30 PM ET on the last business day of a quarter roll into the next quarter.
  - File sizes range from about 7.6 MB to 16.5 MB per quarter.
  - The 2023-2025 sets gained the **AFF10B5ONE** element in July 2025.
  - The SEC does not guarantee accuracy.
  - — [SEC data page](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets); [Readme PDF](https://SEC.gov/files/insider_transactions_readme.pdf); [data.gov catalog](https://catalog.data.gov/dataset/insider-transactions-data-sets)
- **EDGAR real-time access:**
  - Fair-access limit of **10 requests/second per user**, across all machines, in effect since July 27, 2021.
  - A declared User-Agent with company name and contact is required. Without it, requests return 403.
  - data.sec.gov offers JSON submission APIs.
  - — [SEC Accessing EDGAR Data](https://www.sec.gov/os/accessing-edgar-data); [SEC rate-control announcement](https://www.sec.gov/oit/announcement/new-rate-control-limits); [SEC Developer Resources](https://www.sec.gov/developer)
- **Open-source tooling:** the edgartools Python library documents SEC compliance requirements. A QuantInsti tutorial runs a filing-date event study of Form 4 purchases on free EDGAR data. — [edgartools docs](https://edgartools.readthedocs.io/en/latest/resources/sec-compliance/); [QuantInsti blog](https://blog.quantinsti.com/sec-form-4-insider-trading-python-event-study/)
- **Academic dataset (Nature Scientific Data, 2023):** a published structured dataset built from SEC insider filings. — [Nature s41597-023-02147-6](https://www.nature.com/articles/s41597-023-02147-6.pdf)
- **Academic standard:** CMP used the Thomson Reuters insider filings database, which is commercial and available via WRDS. — [NBER](https://www.nber.org/papers/w16454)
- **Chen-Zimmermann replication data:** monthly long-short returns for 205+ predictors are free from the Fed and openassetpricing.com. — [Fed page](https://www.federalreserve.gov/econres/feds/open-source-cross-sectional-asset-pricing.htm)

### Inferences
- For a backtest, the SEC quarterly flat files from 2006 onward are sufficient and free. Pre-2006 history requires Thomson/LSEG (WRDS) or parsing legacy EDGAR text filings.
- For live trading, poll the EDGAR "latest filings" feed for Form 4 within the 10 req/s limit. Given the evidence that much of the edge is captured by the next day, latency within minutes of filing matters more than the choice of dataset.

### Gaps
- OpenInsider's coverage, update latency, terms of use and cost could not be verified (no source retrieved). The same applies to paid feeds such as Quiver, InsiderScore/VerityData, 2iQ and LSEG pricing.
- The 2-business-day deadline means that a filing for a Friday trade may arrive Tuesday. Typical actual filing lags after 2010 (median days from trade to filing) were not quantified in any retrieved source.
