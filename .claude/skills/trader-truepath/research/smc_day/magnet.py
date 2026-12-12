"""Is the swept level a magnet? After the reclaim, wait until price is >= X ATR away from the swept level; then does price
touch the level again before moving another X ATR away? A random walk says 50%. Random NY price points as a control.
Usage: python magnet.py <data15_dir>"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

def test(B, lvl, start, day, X, a):
    k = start; side = 0; ref = None
    while k < B.n and B.day[k] == day and B.m[k] < 955:
        if side == 0:
            if B.H[k] >= lvl + X * a: side, ref = 1, lvl + X * a
            elif B.L[k] <= lvl - X * a: side, ref = -1, lvl - X * a
            k += 1; continue
        far = lvl + side * 2 * X * a
        back = B.L[k] <= lvl if side == 1 else B.H[k] >= lvl
        away = B.H[k] >= far if side == 1 else B.L[k] <= far
        if back and away: return None
        if back: return True
        if away: return False
        k += 1
    return None

for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    sp = V.MKTS[name]; B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), sp)
    ev = [e for e in V.key_levels(B) if any(a <= B.m[e["tr"]] < b for a, b in sp["ny"])]
    rng = np.random.default_rng(9)
    nyb = np.where([any(a <= m < b for a, b in sp["ny"]) for m in B.m])[0]
    print(f"\n######## {name}")
    for X in (0.5, 1.0, 1.5):
        res = {"swept level": [], "random NY price": []}
        for e in ev:
            r = test(B, e["level"], e["tr"] + 1, B.day[e["tr"]], X, B.atr[e["tr"]])
            if r is not None: res["swept level"].append((B.day[e["tr"]].year, r))
        for i in rng.choice(nyb, 6000, replace=False):
            r = test(B, B.C[i], i + 1, B.day[i], X, B.atr[i])
            if r is not None: res["random NY price"].append((B.day[i].year, r))
        line = []
        for k, v in res.items():
            a1 = [r for y, r in v if y <= 2021]; a2 = [r for y, r in v if y >= 2022]
            line.append(f"{k}: back first {100*np.mean([r for _, r in v]):.1f}% (2012-21 {100*np.mean(a1):.1f}% · 2022-26 {100*np.mean(a2):.1f}%, n {len(v)})")
        print(f"  {X} ATR away -> back to level before another {X} ATR: " + "  |  ".join(line))
