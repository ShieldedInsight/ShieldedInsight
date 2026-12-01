# 15-year check of the locked rules (Dec 1 2026) · `run15y.py` · output `run15y_output.txt`

Data: 1-minute NQ (Jun 2010 → Nov 24 2026) and ES (Dec 2011 → Jul 31 2026) from
TamaraKGreen/nq-futures-stats-research.
- Used as data only. No licence or named vendor in that repo, so it is for private research and is
  not copied into this repo.
- Bars built with `load15y.py`; the known ×100 week in Feb 2012 is corrected.
- Matches Yahoo on the 2024–26 overlap: median difference 0 pts, 97% of hourly closes within 0.1%.
- Raw front-month prices (roll gaps in the multi-day indicators).

Every rule was run exactly as locked, with no new tuning. The years before 2024 were never seen while
designing them. Micro costs; results per contract.

| Rule | MNQ: years with PF > 1 · pooled PF · t | MES | Verdict |
|---|---|---|---|
| **ORB (the bot)** · 5m | **9 of 16 · 1.17 · t 2.52 — every year 2018–2026 positive (1.04–1.55)**; 2011–2017 all negative | 4 of 15 · 0.91 · t −1.59 | **MNQ only**, and only in the post-2018 regime |
| VWAP reclaim / trap · 5m | **0 of 16** · 0.76 · t −4.41 | **0 of 15** · 0.70 · t −5.60 | **FAIL** |
| VWAP reclaim / trap · 1h | 4 of 16 · 0.87 | 3 of 15 · 0.83 | FAIL (2024–26 was the exception) |
| Supertrend short · 1h | 8 of 16 · 1.23 · t 1.60 (wins in sell-off years: 2018, 2022, 2025–26; loses 2012–15, 2017, 2019–20, 2023) | 3 of 15 · 0.86 | **FAIL** (regime bet, not an edge) |
| Overnight reversal long · 1h | 10 of 16 · 1.13 · t 1.53 (2022: −$35/trade) | 7 of 15 · 0.99 | **FAIL** the bar (weak, bear-market losses) |

What this means:
1. The Jul 2024 – Nov 2026 window flattered everything. Three of the four rules that looked best
   there lose over 15 years. Two years of hourly Yahoo data are not enough to find an edge.
2. The ORB on MNQ is the only rule with a long positive run: 2018–2026, nine straight years, both
   sides. On MES it loses in 11 of 15 years. The forward-test ACCOUNT (MES) is the weaker market; MNQ
   is the one to judge.
3. ORB 2011–2017 lost on NQ too. The edge may depend on the higher-volatility, more retail /
   algorithmic regime since 2018. A return to 2013–2017-style quiet markets would likely hurt it.
