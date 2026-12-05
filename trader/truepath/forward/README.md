# TruePath forward test · Nov 30 – Dec 11, 2026

Rules: TP-ORB-forward-4 (frozen 2026-11-29) · account: Tradeify Select 50K · MES $400 risk (1.5x range filter, half size against the 5-day trend) in the account, MNQ $500 logged as a shadow.

**Account:** $50,166.30 (+166.30) · floor $48,166.30 · room $2,000.00 · target +$3,000 · best day $166.30 · **in evaluation**

- MES (account): 1 trades, 1 winners, P&L $166.30, avg R +0.47
- MNQ (shadow): 1 trades, 1 winners, P&L $165.90, avg R +0.38
- MNQ-ON (shadow, overnight reversal, 1 MNQ, 2 x hourly ATR stop): 1 trades, 0 winners, P&L $-513.53, avg R -1.00
- MNQ-CAP (shadow, ORB $400 with capped stop on wide days (bot v1.8)): 4 trades, 3 winners, P&L $347.10, avg R +0.10
- MNQ-ML (shadow, ML-filtered ORB, no half size (TruePath ML v1.9)): 3 trades, 3 winners, P&L $546.70, avg R +0.46
- MNQ-ML2 (shadow, ML v2.0: top-40% score, $600 on displacement days): 1 trades, 1 winners, P&L $117.90, avg R +0.22

**Shadow accounts (same trades): plain sizing, and scaling ladders (base contracts + 1 per step of profit, max 10):**

- Plain sizing (no momentum half-size): $50,264.45 · floor $48,264.45 · room $2,000.00 · last trade – contracts · **in evaluation**
- A: +1 micro per $500 profit: $50,166.30 · floor $48,166.30 · room $2,000.00 · last trade 2 contracts · **in evaluation**
- B: +1 micro per $1,000 profit: $50,166.30 · floor $48,166.30 · room $2,000.00 · last trade 2 contracts · **in evaluation**

| Date | Mkt | Side | Result | Entry | Stop | Target | Exit | Qty | P&L | R | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-30 | MES | long | no trade |   |  |  |   | 2 | 0.0 | 0.0 | first break down at 10:10, against the side |
| 2026-11-30 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-27 was an early close (last bar 13:00) |
| 2026-11-30 | MNQ | long | end of day | 11:15 27100.0 | 26886.25 | 27741.25 | 15:50 27185.0 | 1 | 165.9 | 0.38 |  |
| 2026-11-30 | MNQ-CAP | long | end of day | 11:15 27100.0 | 26902.25 | 27396.5 | 15:50 27185.0 | 1 | 165.9 | 0.42 | range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-11-30 | MNQ-ML | long | end of day | 11:15 27100.0 | 26902.25 | 27396.5 | 15:50 27185.0 | 1 | 165.9 | 0.42 | ML score 0.448; range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-11-30 | MNQ-ML2 |  | no trade |   |  |  |   |  |  |  | ML score 0.448 < 0.475 |
| 2026-11-30 | MNQ-OF | long | skipped | 11:15 27100.0 | 26886.25 | 27420.625 |   | 0 | 0.0 | 0.0 | overnight flow +3,171; range 213.75 pts: 1 contract would risk $432 > $400 |
| 2026-11-30 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-27 was an early close (last bar 13:00) |
| 2026-12-01 | MES | long | no trade |   |  |  |   | 1 | 0.0 | 0.0 | first break down at 10:10, against the side |
| 2026-12-01 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-30 closed up |
| 2026-12-01 | MNQ | long | skipped | 10:55 27439.25 | 27140.5 | 28335.5 |   | 0 | 0.0 | 0.0 | range 298.75 pts: 1 contract would risk $602 > $500 |
| 2026-12-01 | MNQ-CAP | long | end of day | 10:55 27439.25 | 27241.5 | 27735.75 | 15:50 27572.75 | 1 | 262.9 | 0.66 | range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-12-01 | MNQ-ML | long | end of day | 10:55 27439.25 | 27241.5 | 27735.75 | 15:50 27572.75 | 1 | 262.9 | 0.66 | ML score 0.469; range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-12-01 | MNQ-ML2 |  | no trade |   |  |  |   |  |  |  | ML score 0.469 < 0.475 |
| 2026-12-01 | MNQ-OF | long | skipped | 10:55 27439.25 | 27140.5 | 27887.375 |   | 0 | 0.0 | 0.0 | overnight flow +3,605; range 298.75 pts: 1 contract would risk $602 > $400 |
| 2026-12-01 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-30 closed up (09:00 open 26916.00, 16:00 close 27083.75) |
| 2026-12-02 | MES | short | no trade |   |  |  |   | 0 | 0.0 | 0.0 | no break before 15:00 |
| 2026-12-02 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-12-01 closed up |
| 2026-12-02 | MNQ | short | skipped | 10:20 27290.5 | 27553.0 | 26503.0 |   | 0 | 0.0 | 0.0 | range 262.50 pts: 1 contract would risk $529 > $500 |
| 2026-12-02 | MNQ-CAP | short | stop | 10:20 27290.5 | 27388.25 | 27144.0 | 10:55 27388.25 | 1 | -199.6 | -1.0 | range too wide: 1 contract, stop capped at 97.75 pts, target 1.5x |
| 2026-12-02 | MNQ-ML |  | no trade |   |  |  |   |  |  |  | ML score 0.407 < 0.429 |
| 2026-12-02 | MNQ-ML2 |  | no trade |   |  |  |   |  |  |  | ML score 0.407 < 0.475 |
| 2026-12-02 | MNQ-OF | short | skipped | 10:20 27290.5 | 27553.0 | 26896.75 |   | 0 | 0.0 | 0.0 | overnight flow -4,473; range 262.50 pts: 1 contract would risk $529 > $400 |
| 2026-12-02 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-12-01 closed up (09:00 open 27234.75, 16:00 close 27572.25) |
| 2026-12-03 | MES | long | end of day | 10:15 7388.5 | 7354.0 | 7492.0 | 15:50 7406.25 | 2 | 166.3 | 0.47 |  |
| 2026-12-03 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-12-02 closed up |
| 2026-12-03 | MNQ | long | skipped | 10:15 27527.0 | 27258.5 | 28332.5 |   | 0 | 0.0 | 0.0 | range 268.50 pts: 1 contract would risk $541 > $500 |
| 2026-12-03 | MNQ-CAP | long | end of day | 10:15 27527.0 | 27329.25 | 27823.5 | 15:50 27588.0 | 1 | 117.9 | 0.3 | range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-12-03 | MNQ-ML | long | end of day | 10:15 27527.0 | 27329.25 | 27823.5 | 15:50 27588.0 | 1 | 117.9 | 0.3 | ML score 0.562; range too wide: 1 contract, stop capped at 197.75 pts, target 1.5x |
| 2026-12-03 | MNQ-ML2 | long | end of day | 10:15 27527.0 | 27258.5 | 28332.5 | 15:50 27588.0 | 1 | 117.9 | 0.22 | ML score 0.562; displacement 0.33 -> $600 risk |
| 2026-12-03 | MNQ-OF | long | no trade | 10:15 27527.0 | 27258.5 | 27929.75 |   | 0 | 0.0 | 0.0 | overnight flow -1,807 disagrees with the long side |
| 2026-12-03 | MNQ-ON | long | stop | Wed 18:00 27360.25 | 27105.54 |  | Thu 06:35 27105.54 | 1 | -513.53 | -1.0 | cash 2026-12-02 closed down; stop 2 x hourly ATR = 254.71 pts, risk $514 |
| 2026-12-04 | MES | short | skipped | 10:05 7326.25 | 7384.75 | 7150.75 | 15:50 7305.5 | 0 | 0.0 | 0.33 | half size: against the 5-day trend; half size rounds to 0 contracts (no trade) |
| 2026-12-04 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-12-03 closed up |
| 2026-12-04 | MNQ | long | no trade |   |  |  |   | 0 | 0.0 | 0.0 | first break down at 10:05, against the side |
| 2026-12-04 | MNQ-CAP | long | no trade |   |  |  |   | 0 | 0.0 | 0.0 | first break down at 10:05, against the side |
| 2026-12-04 | MNQ-ML | long | no trade |   |  |  |   | 0 | 0.0 | 0.0 | ML score 0.510; first break down at 10:05, against the side |
| 2026-12-04 | MNQ-ML2 | long | no trade |   |  |  |   | 0 | 0.0 | 0.0 | ML score 0.510; displacement 0.04 -> $400 risk; first break down at 10:05, against the side |
| 2026-12-04 | MNQ-OF | long | no trade |   |  |  |   | 0 | 0.0 | 0.0 | overnight flow -29,182; first break down at 10:05, against the side |
| 2026-12-04 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-12-03 closed up (09:00 open 27267.50, 16:00 close 27652.75) |

Backtest expectation per trade (hourly, Jul 2024 – Nov 2026): MES with the filter win ≈ 55%, avg ≈ +0.24 R; MNQ win ≈ 56%, avg ≈ +0.18 R. Ten sessions is far too few to confirm or reject the edge;
this log checks that the rules run as designed on unseen data. Yahoo 5-minute futures data; history, not advice.
