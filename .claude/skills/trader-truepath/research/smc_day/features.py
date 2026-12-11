"""What separates winning from losing logic-clean SMC Day trades (v1.1 engine)? In-sample 2022-2024 ONLY.
Pools NQ and ES 5-min, FVG and IFVG, 2R. Outcome = net R per trade (after costs). Each feature split into buckets
(terciles for numbers). Out-of-sample 2025-26 is NOT looked at here.
Usage: python features.py <bars_dir>"""
import os
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import smc_day as D  # noqa: E402
import smc_lab  # noqa: E402


def vwap(B, path):
    v = pd.read_parquet(path).volume.to_numpy(float)
    tp = (B.H + B.L + B.C) / 3
    out = np.full(B.n, np.nan)
    cpv = cv = 0.0
    for i in range(B.n):
        if B.m[i] == 570 or (i > 0 and B.day[i] != B.day[i - 1]):
            cpv = cv = 0.0
        if B.m[i] >= 570:
            cpv += tp[i] * v[i]
            cv += v[i]
            out[i] = cpv / cv if cv else np.nan
    return out


def daily_dir(B):
    """Prior RTH session direction (+1 up close, -1 down) for each trading day."""
    o, c = {}, {}
    for i in range(B.n):
        if 570 <= B.m[i] < 960:
            o.setdefault(B.day[i], B.O[i])
            c[B.day[i]] = B.C[i]
    days = sorted(o)
    return {d: (1 if c[p] > o[p] else -1) for p, d in zip(days, days[1:])}


rows = []
data = sys.argv[1]
for f, mk in (("nq", "MNQ"), ("es", "MES")):
    path = os.path.join(data, f"{f}_5m.parquet")
    B = D.Bars(path)
    ev = D.key_levels(B)
    S = smc_lab.smc(B.O, B.H, B.L, B.C)
    vw = vwap(B, path)
    pdir = daily_dir(B)
    M = D.MKT[mk]
    for entry in ("FVG", "IFVG"):
        for t in D.simulate(B, D.setups(B, ev, entry, False, S["brk"]), 2.0, M):
            if t["day"] > D.IS_END:
                continue
            s = t["setup"]
            a, tr, t0 = s["arm"], s["tr"], s["t0"]
            atr = B.atr[a]
            rng = B.H[tr] - B.L[tr]
            pos = (B.C[tr] - B.L[tr]) / rng if rng > 0 else 0.5            # reclaim close position in its candle
            rej = pos if t["dir"] == 1 else 1 - pos                           # 1 = closed at the reversal extreme
            lo, hi = sorted((s["limit"], s["inval"]))
            rows.append(dict(
                mkt=mk, entry=entry, side="long" if t["dir"] == 1 else "short",
                level={"OR": "opening range", "ON": "overnight", "PD": "prior day", "LO": "London", "AS": "Asia",
                       "PW": "prior week"}[s["name"][:2]],
                time="09:30-10:00" if B.m[t["eb"]] < 600 else "10:00-11:30" if B.m[t["eb"]] < 690 else "13:30-15:00",
                stop_atr=t["risk"] / atr, depth_atr=abs(s["ext"] - s["level"]) / atr, gap_atr=(hi - lo) / atr,
                reject=rej, bars_to_fill=t["eb"] - tr,
                swing_agree="agrees" if S["sbias"][a] == t["dir"] else "against",
                internal_agree="agrees" if S["ibias"][a] == t["dir"] else "against",
                prior_day="with prior day" if pdir.get(t["day"]) == t["dir"] else "against prior day",
                vwap_side=("entry on discount side of VWAP" if (t["entry"] - vw[t["eb"]]) * t["dir"] < 0
                           else "entry on premium side of VWAP") if not np.isnan(vw[t["eb"]]) else "n/a",
                R=(t["pts"] * M["pv"] - M["base"]) / (t["risk"] * M["pv"] + M["base"]),
            ))

df = pd.DataFrame(rows)
print(f"Logic-clean trades, in-sample Dec 2021-2024, 5-min, NQ+ES, FVG+IFVG, 2R: {len(df)} · avg {df.R.mean():+.3f} R · "
      f"win {100 * (df.R > 0).mean():.0f}%")


def show(col, buckets=None):
    print(f"\n{col}:")
    if buckets:
        q = df[col].quantile([1 / 3, 2 / 3]).to_list()
        lab = df[col].apply(lambda x: f"low (< {q[0]:.2f})" if x < q[0] else f"mid" if x < q[1] else f"high (>= {q[1]:.2f})")
    else:
        lab = df[col]
    g = df.groupby(lab).R
    for k, v in g:
        se = v.std() / np.sqrt(len(v)) if len(v) > 1 else float("nan")
        print(f"  {str(k):<34} n {len(v):4d} · avg {v.mean():+.3f} R (±{se:.3f}) · win {100 * (v > 0).mean():3.0f}%")


for c in ("mkt", "entry", "side", "level", "time", "swing_agree", "internal_agree", "prior_day", "vwap_side"):
    show(c)
for c in ("stop_atr", "depth_atr", "gap_atr", "reject", "bars_to_fill"):
    show(c, buckets=True)
df.to_csv(os.path.join(HERE, "features_is.csv"), index=False)
