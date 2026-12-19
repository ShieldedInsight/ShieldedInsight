"""NR4 setup B target, pre-registered (Dec 19 2026): 1.5R / 2R (current) / 2.5R / 3R, chosen on 2018-21, checked once
on 2022-26, in the full walk-forward phase book (account rules off). PASS for a change: the 2018-21 winner also beats
2R on 2022-26 for setup B's own PF and for the book's Sharpe."""
import os, sys, subprocess
import numpy as np
data = sys.argv[1]
os.environ["ML_MODE"] = "wf"
import importlib
rows = {}
for R in ("1.5", "2.0", "2.5", "3.0"):
    os.environ["B_R"] = R
    import phases_backtest as P
    importlib.reload(P)
    dd = os.path.join(P.HERE, "data_days")
    rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
    cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
    P.run.last_book = {}
    T, Dd, acc = P.run("NQ", P.PLAYBOOKS["Phases v2.0 (as built)"], "OFF", data, cal)
    T["yr"] = [d.year for d in T.day]
    import pandas as pd
    Dd.index = pd.to_datetime(Dd.index)
    out = []
    for a, b in ((2012, 2017), (2018, 2021), (2022, 2026)):
        t = T[(T.yr >= a) & (T.yr <= b) & (T.k == "B")]
        gl = -t.pnl[t.pnl < 0].sum()
        d = Dd[(Dd.index.year >= a) & (Dd.index.year <= b)]
        out.append((t.pnl[t.pnl > 0].sum() / gl if gl else np.nan, len(t), d.mean() / d.std() * np.sqrt(252)))
    rows[R] = out
    print(f"B target {R}R: " + " | ".join(f"{p}: B PF {o[0]:.2f} (n {o[1]}), book Sharpe {o[2]:.2f}" for p, o in zip(("2012-17", "2018-21", "2022-26"), out)), flush=True)
win = max(rows, key=lambda r: rows[r][1][0])
ok = win != "2.0" and rows[win][2][0] > rows["2.0"][2][0] and rows[win][2][2] > rows["2.0"][2][2]
print(f"Chosen on 2018-21: {win}R -> {'ADOPT' if ok else 'KEEP 2R'} (2022-26 B PF {rows[win][2][0]:.2f} vs 2R {rows['2.0'][2][0]:.2f}; book Sharpe {rows[win][2][2]:.2f} vs {rows['2.0'][2][2]:.2f})")
