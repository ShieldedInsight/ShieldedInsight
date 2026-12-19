# Trial ledger (started Dec 19 2026, per Jansen ch. 6.7 / 7.4)

Every strategy variant evaluated from now on gets one row. The deflated Sharpe ratio and the probability of
overfitting use this count.

**Before this ledger:** research from Nov 25 to Dec 18 2026 tested several hundred variants. They are recorded in
`RESULTS_15Y.md` and the `*_output.txt` files and were not counted one by one. Use N = 300-1000 as the prior trial
count.

| # | Date | Variant | Data / periods | Result | Kept? |
|---|---|---|---|---|---|
| 1 | Dec 19 | Phase playbooks, walk-forward ML for setup A (defaults) | NQ 5m 2012-26 | PF 0.92 / 1.36 / 1.45; Sharpe 1.49 / 1.70 (2018-21 / 2022-26) | yes (replaces in-sample run) |
| 2 | Dec 19 | Phase playbooks chosen on 2018-21 only, walk-forward ML | same | PF 0.90 / 1.38 / 1.41; Sharpe 1.62 / 1.66 | reference |
| 3 | Dec 19 | Always-on A+B+C, walk-forward ML | same | PF 0.91 / 1.14 / 1.24; Sharpe 0.94 / 1.47 | no |
| 4 | Dec 19 | TDA crash filter (Gidea-Katz L1 norm, top 20% of trailing 252 days) | same | Sharpe 1.51 -> 1.29 (2018-21), 1.72 -> 1.12 (2022-26); loses to VIX filter | no |
| 5 | Dec 19 | TDA tercile on VOLATILE days | same | best tercile flips (high vs low) | no |
| 6-9 | Dec 19 | NR4 target 1.5 / 2 / 2.5 / 3R | same | book Sharpe 1.69-1.70 for all | keep 2R |
| 10 | Dec 19 | Core A+K every day | same | PF 0.96 / 1.25 / 1.47 | no |
| 11 | Dec 19 | **Core A+K, VOLATILE days only** | same | PF **1.11 / 1.64 / 1.61**, max DD -$6.1K across 2012-26, Sharpe 1.04 over 2012-26 | **candidate** |
| 12 | Dec 19 | Phases + A,K in every phase | same | PF 0.90 / 1.26 / 1.41 | no |
| 13-14 | Dec 19 | Core VOLATILE-only at risk x1.5 / x2.0 (Select 150K) | same | pass 52% / 38%, median 155 / 100 days (x1.0: 78%, 274 days) | open |
| 15-27 | Dec 19 | Reward-to-risk study (`rr_study.py`): E target 2 / 3R; D, K, W targets 2 / 3R vs time exit; G only when the gap target is >= 1R / 2R | NQ 5m 2012-26, walk-forward ML | Passed the pre-registered rule: E 3R, D 3R. Kept as is: K, W (time exit), G (no filter) | E 3R, D 3R candidates |
| 28 | Dec 19 | PHASES with E 3R + D 3R combined (`rr_combined.py`) | same | Sharpe -0.49 / 1.63 / 1.77 (current -0.37 / 1.49 / 1.70); Select 150K pass 31% (current 33%), median 2018-21 97 days (current 121) | candidate for after the paper window |
