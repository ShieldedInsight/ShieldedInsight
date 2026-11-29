# True Path Collective dashboard (Trading Network guide, Project 4)

Lightweight Charts v5.3.0 page: 15-minute MES / MNQ candles, ORB entry and exit markers, the last
trade's stop and target, cumulative P&L in a lower pane, and a trade table. Published privately
at https://claude.ai/artifact/WyySPsiSg3anW5pbvStcch (opens in Safari on the iPad).

Rebuild the data after forward-test days:

```bash
python3 build_data.py data.json --days 30      # forward-test ledger if it has trades, else a replay
```

Then republish `index.html`, `data.json` and `lightweight-charts.standalone.production.js`
(from `npm pack lightweight-charts`) to the same artifact. The TradingView attribution logo stays
on as the library's license requires.
