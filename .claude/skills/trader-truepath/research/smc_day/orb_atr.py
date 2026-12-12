"""TruePath ORB with ATR-based take profit (pre-registered Dec 12 2026): range 09:00-10:00 ET, side = that candle, entry
stop at the range edge 10:00-15:00, first break must be on the side, stop = other edge, flat 15:55, $400 risk.
Target: 1.5 x ATR(14) of completed 1-hour bars (1.0 / 2.0 x reported for information) vs the current 3R.
Usage: python orb_atr.py <data15_dir> <out_dir>"""
import os
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402
from kl_cont import hourly_atr  # noqa: E402

RISK = 400.0


def run(B, sp, tgt):
    atr60 = hourly_atr(B)
    m, day = B.m, B.day
    by = defaultdict(list)
    for i in range(B.n):
        by[day[i]].append(i)
    out = []
    for d in sorted(by):
        if d not in B.full:
            continue
        ix = by[d]
        rng = [i for i in ix if 540 <= m[i] < 600]
        aft = [i for i in ix if 600 <= m[i] < 955]
        if len(rng) < 12 or not aft:
            continue
        hi, lo = max(B.H[i] for i in rng), min(B.L[i] for i in rng)
        side = 1 if B.C[rng[-1]] > B.O[rng[0]] else -1 if B.C[rng[-1]] < B.O[rng[0]] else 0
        if side == 0 or hi <= lo:
            continue
        fill = None
        for i in aft:
            if m[i] >= 900:
                break
            up, dn = B.H[i] >= hi, B.L[i] <= lo
            if up and dn:
                break
            if not (up or dn):
                continue
            if (1 if up else -1) != side:
                break
            e = max(hi, B.O[i]) if side == 1 else min(lo, B.O[i])
            fill = (i, e)
            break
        if fill is None:
            continue
        i0, e = fill
        stop = lo if side == 1 else hi
        risk = abs(e - stop)
        a = atr60[i0 - 1]
        if risk <= 0 or np.isnan(a):
            continue
        t_pts = 3 * risk if tgt == "3R" else float(tgt) * a
        tp = e + side * t_pts
        x = None
        for j in range(i0, B.n):
            if day[j] != d or m[j] + B.step > 955:
                x = B.O[j] if day[j] == d else B.C[j - 1]
                break
            hs = B.L[j] <= stop if side == 1 else B.H[j] >= stop
            ht = (B.H[j] >= tp if side == 1 else B.L[j] <= tp) and j > i0
            if hs:
                x = (min(stop, B.O[j]) if side == 1 else max(stop, B.O[j])) if j > i0 else stop
                break
            if ht:
                x = tp
                break
        q = int(RISK // (risk * sp["pv"] + sp["base"]))
        if q >= 1 and x is not None:
            out.append(dict(day=d, pnl=q * (side * (x - e) * sp["pv"] - sp["base"]), pnls=q * (side * (x - e) * sp["pv"] - sp["stress"]),
                            R=(side * (x - e) * sp["pv"] - sp["base"]) / (risk * sp["pv"] + sp["base"]), tr=t_pts / risk))
    return out


def summ(tr, a, b):
    x = [t for t in tr if a <= t["day"].year <= b]
    p = [t["pnl"] for t in x]
    ps = [t["pnls"] for t in x]
    g, lo = sum(v for v in p if v > 0), -sum(v for v in p if v < 0)
    gs, ls = sum(v for v in ps if v > 0), -sum(v for v in ps if v < 0)
    eq = pk = dd = 0.0
    for v in p:
        eq += v
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    daily = defaultdict(float)
    for t in x:
        daily[t["day"]] += t["pnl"]
    yrs = max(1e-9, b - a + 1 if b < 2026 else 2026 - a + 0.9)
    sh = (statistics.mean(p) / statistics.pstdev(p) * np.sqrt(len(p) / yrs)) if len(p) > 2 and statistics.pstdev(p) else float("nan")
    return dict(n=len(x), win=100 * np.mean([v > 0 for v in p]) if p else 0, pf=g / lo if lo else float("nan"),
                pfs=gs / ls if ls else float("nan"), net=sum(p), dd=dd, avgR=statistics.mean([t["R"] for t in x]) if x else 0,
                sharpe=sh, tr=statistics.median([t["tr"] for t in x]) if x else 0)


def main():
    data, out = sys.argv[1], sys.argv[2]
    rows = []
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(data, f)), sp)
        print(f"\n######## TruePath ORB on {name} -> {sp['micro']} · $400 risk · flat 15:55")
        for tg in ("1.5", "1.0", "2.0", "3R"):
            tr = [t for t in run(B, sp, tg) if t["day"].year >= 2012]
            lab = {"1.5": "TP 1.5 x 1h ATR (pre-registered)", "1.0": "TP 1.0 x 1h ATR (info)", "2.0": "TP 2.0 x 1h ATR (info)",
                   "3R": "TP 3R (current bot)"}[tg]
            cells = []
            for pl, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
                s = summ(tr, a, b)
                cells.append(f"{pl}: n {s['n']:4d} win {s['win']:3.0f}% avg {s['avgR']:+.2f}R PF {s['pf']:.2f} (str {s['pfs']:.2f}) "
                             f"net ${s['net']:+8,.0f} DD ${s['dd']:,.0f} Sh {s['sharpe']:.2f}")
            print(f"  {lab:<34} target ≈ {summ(tr, 2012, 2026)['tr']:.1f}R (median)")
            for c in cells:
                print(f"      {c}")
            for t in tr:
                rows.append((name, tg, t["day"], t["pnl"]))
    pd.DataFrame(rows, columns=["mkt", "tgt", "day", "pnl"]).to_csv(os.path.join(out, "orb_atr_trades.csv"), index=False)


if __name__ == "__main__":
    main()
