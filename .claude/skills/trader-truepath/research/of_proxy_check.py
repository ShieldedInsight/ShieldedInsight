"""Can overnight order flow be approximated from 1-minute candles (what Yahoo / TradingView provide)?
True overnight net delta (18:00 -> 09:00, aggressor volume) vs two candle proxies:
  dir   : +volume if the 1-minute bar closed above its open, -volume if below
  tick  : +volume if the bar closed above the previous bar's close, -volume if below
Reports the share of sessions where the proxy has the same sign as the true delta.
Usage: python -I of_proxy_check.py <repo_dir>"""
import os, sys
import numpy as np
import pandas as pd
repo = sys.argv[1]
d = pd.concat(pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                              columns=["ts", "open", "close", "volume", "delta", "sess", "partial_sess", "src"]) for s in ("dev", "oot"))
d = d.sort_values("ts")
m = d.ts.dt.hour * 60 + d.ts.dt.minute
on = d[((m >= 18 * 60) | (m < 9 * 60)) & ~d.partial_sess].copy()
on["dir"] = np.sign(on.close - on.open) * on.volume
on["tick"] = np.sign(on.close - on.close.shift()) * on.volume
g = on.groupby("sess").agg(true=("delta", "sum"), dir=("dir", "sum"), tick=("tick", "sum"), src=("src", "first"))
for col in ("dir", "tick"):
    agree = (np.sign(g[col]) == np.sign(g.true))
    print(f"{col:5}: sign agrees with true overnight delta in {100 * agree.mean():.1f}% of {len(g)} sessions "
          f"(aggressor-data sessions {100 * agree[g.src == 'csv'].mean():.1f}%) · correlation {g[col].corr(g.true):.2f}")
