# TruePath forward test · Nov 30 – Dec 11, 2026

Rules: TP-ORB-forward-4 (frozen 2026-11-29) · account: Tradeify Select 50K · MES $400 risk (1.5x range filter, half size against the 5-day trend) in the account, MNQ $500 logged as a shadow.

**Account:** $50,000.00 (+0.00) · floor $48,000.00 · room $2,000.00 · target +$3,000 · best day $0.00 · **in evaluation**

- MNQ (shadow): 1 trades, 1 winners, P&L $165.90, avg R +0.38

**Shadow accounts (same trades): plain sizing, and scaling ladders (base contracts + 1 per step of profit, max 10):**

- Plain sizing (no momentum half-size): $50,000.00 · floor $48,000.00 · room $2,000.00 · last trade – contracts · **in evaluation**
- A: +1 micro per $500 profit: $50,000.00 · floor $48,000.00 · room $2,000.00 · last trade – contracts · **in evaluation**
- B: +1 micro per $1,000 profit: $50,000.00 · floor $48,000.00 · room $2,000.00 · last trade – contracts · **in evaluation**

| Date | Mkt | Side | Result | Entry | Stop | Target | Exit | Qty | P&L | R | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-30 | MES | long | no trade |   |  |  |   | 2 | 0.0 | 0.0 | first break down at 10:10, against the side |
| 2026-11-30 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-27 was an early close (last bar 13:00) |
| 2026-11-30 | MNQ | long | end of day | 11:15 27100.0 | 26886.25 | 27741.25 | 15:50 27185.0 | 1 | 165.9 | 0.38 |  |
| 2026-11-30 | MNQ-OF | long | skipped | 11:15 27100.0 | 26886.25 | 27420.625 |   | 0 | 0.0 | 0.0 | overnight flow +3,171; range 213.75 pts: 1 contract would risk $432 > $400 |
| 2026-11-30 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-27 was an early close (last bar 13:00) |
| 2026-12-01 | MES | long | no trade |   |  |  |   | 1 | 0.0 | 0.0 | first break down at 10:10, against the side |
| 2026-12-01 | MES-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-30 closed up |
| 2026-12-01 | MNQ | long | skipped | 10:55 27439.25 | 27140.5 | 28335.5 |   | 0 | 0.0 | 0.0 | range 298.75 pts: 1 contract would risk $602 > $500 |
| 2026-12-01 | MNQ-OF | long | skipped | 10:55 27439.25 | 27140.5 | 27887.375 |   | 0 | 0.0 | 0.0 | overnight flow +3,605; range 298.75 pts: 1 contract would risk $602 > $400 |
| 2026-12-01 | MNQ-ON | none | no trade |   |  |  |   | 0 | 0.0 | 0.0 | cash session 2026-11-30 closed up (09:00 open 26916.00, 16:00 close 27083.75) |

Backtest expectation per trade (hourly, Jul 2024 – Nov 2026): MES with the filter win ≈ 55%, avg ≈ +0.24 R; MNQ win ≈ 56%, avg ≈ +0.18 R. Ten sessions is far too few to confirm or reject the edge;
this log checks that the rules run as designed on unseen data. Yahoo 5-minute futures data; history, not advice.
