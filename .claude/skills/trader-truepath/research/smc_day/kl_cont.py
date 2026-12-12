"""Key Level Continuation (KLC) v1 - pre-registered Dec 12 2026 from the level studies.
Side = 09:00-10:00 candle. Levels = prior-day RTH high/low + overnight high/low still unbroken (no close beyond) at 10:00.
Trigger 10:00-14:00 ET: first 5-min close beyond a level in the side's direction -> enter next bar open.
Stop 1.0 x ATR(14) of 1-hour bars, target 1.5 x 1-hour ATR, flat 15:55, one trade a day, $400 risk (MES / MNQ).
Variants reported for information only: no side filter; target 1.0 / 2.0 x ATR.
Usage: python kl_cont.py <data15_dir> <out_dir>"""
import math
import os
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

RISK = 400.0


def hourly_atr(B):
    """ATR(14) of completed 1-hour bars, aligned to each 5-min bar (uses only hours finished before the bar)."""
    t = B.t
    hr = t.dt.floor("h")
    g = pd.DataFrame({"h": B.H, "l": B.L, "c": B.C, "hr": hr}).groupby("hr").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    pc = g.c.shift(1)
    tr = np.maximum(g.h - g.l, np.maximum((g.h - pc).abs(), (g.l - pc).abs()))
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    atr_prev = atr.shift(1)                       # last COMPLETED hour
    return atr_prev.reindex(hr).to_numpy()


def run(B, sp, side_filter=True, tgt_k=1.5, stop_k=1.0):
    atr60 = hourly_atr(B)
    m, day = B.m, B.day
    idx_by_day = defaultdict(list)
    for i in range(B.n):
        idx_by_day[day[i]].append(i)
    days = sorted(idx_by_day)
    trades = []
    prev_rth = None
    for d in days:
        ix = idx_by_day[d]
        rth = [i for i in ix if 570 <= m[i] < 960]
        on = [i for i in ix if m[i] >= 1080 or m[i] < 570]
        h9 = [i for i in ix if 540 <= m[i] < 600]
        cur_rth = (max(B.H[i] for i in rth), min(B.L[i] for i in rth)) if rth else None
        if d in B.full and prev_rth and on and len(h9) >= 10:
            side = 1 if B.C[h9[-1]] > B.O[h9[0]] else -1 if B.C[h9[-1]] < B.O[h9[0]] else 0
            levels = [prev_rth[0], max(B.H[i] for i in on)] if side >= 0 else []
            levels_s = [prev_rth[1], min(B.L[i] for i in on)] if side <= 0 else []
            if not side_filter:
                levels = [prev_rth[0], max(B.H[i] for i in on)]
                levels_s = [prev_rth[1], min(B.L[i] for i in on)]
            pre = [i for i in ix if m[i] < 600 and (i >= ix[0])]
            # unbroken at 10:00: no close beyond since the level formed (PD: whole day so far; ON: RTH 09:30-10:00)
            closes_pre = B.C[[i for i in pre if m[i] >= 570 or m[i] < 570]] if pre else np.array([])
            longs = [L for L in levels if not (closes_pre > L).any()]
            shorts = [S for S in levels_s if not (closes_pre < S).any()]
            win = [i for i in ix if 600 <= m[i] < 840]
            entry_bar, dirn = None, 0
            for i in win:
                if any(B.C[i] > L for L in longs):
                    entry_bar, dirn = i + 1, 1
                    break
                if any(B.C[i] < S for S in shorts):
                    entry_bar, dirn = i + 1, -1
                    break
            if entry_bar is not None and entry_bar < B.n and day[entry_bar] == d and not np.isnan(atr60[entry_bar - 1]):
                a = atr60[entry_bar - 1]
                e = B.O[entry_bar]
                stop, tgt = e - dirn * stop_k * a, e + dirn * tgt_k * a
                x = None
                for j in range(entry_bar, B.n):
                    if day[j] != d or m[j] + B.step > 955:
                        x = B.O[j] if day[j] == d else B.C[j - 1]
                        break
                    hs = B.L[j] <= stop if dirn == 1 else B.H[j] >= stop
                    ht = B.H[j] >= tgt if dirn == 1 else B.L[j] <= tgt
                    if hs:
                        x = min(stop, B.O[j]) if dirn == 1 else max(stop, B.O[j])
                        break
                    if ht:
                        x = tgt
                        break
                risk_pts = stop_k * a
                q = int(RISK // (risk_pts * sp["pv"] + sp["base"]))
                if q >= 1 and x is not None:
                    trades.append(dict(day=d, dir=dirn, pts=dirn * (x - e), risk=risk_pts, q=q, entry=e, exit=x, eb=entry_bar))
        if cur_rth:
            prev_rth = cur_rth
    return trades


def summary(trs, sp, lab):
    out = {}
    for plab, a, b in (("2012-21", 2012, 2021), ("2022-26", 2022, 2026)):
        x = [t for t in trs if a <= t["day"].year <= b]
        pn = [t["q"] * (t["pts"] * sp["pv"] - sp["base"]) for t in x]
        ps = [t["q"] * (t["pts"] * sp["pv"] - sp["stress"]) for t in x]
        r = [(t["pts"] * sp["pv"] - sp["base"]) / (t["risk"] * sp["pv"] + sp["base"]) for t in x]
        g, lo = sum(v for v in pn if v > 0), -sum(v for v in pn if v < 0)
        gs, los = sum(v for v in ps if v > 0), -sum(v for v in ps if v < 0)
        eq = pk = dd = 0.0
        for v in pn:
            eq += v
            pk = max(pk, eq)
            dd = min(dd, eq - pk)
        out[plab] = dict(n=len(x), pf=g / lo if lo else float("nan"), pfs=gs / los if los else float("nan"),
                         net=sum(pn), dd=dd, win=100 * np.mean([v > 0 for v in pn]) if pn else float("nan"),
                         avgR=statistics.mean(r) if r else float("nan"))
    a, b = out["2012-21"], out["2022-26"]
    print(f"  {lab:<34} 2012-21: n {a['n']:4d} win {a['win']:3.0f}% avg {a['avgR']:+.2f}R PF {a['pf']:.2f} (stress {a['pfs']:.2f}) "
          f"net ${a['net']:+9,.0f} maxDD ${a['dd']:,.0f}  |  2022-26: n {b['n']:4d} win {b['win']:3.0f}% avg {b['avgR']:+.2f}R "
          f"PF {b['pf']:.2f} (stress {b['pfs']:.2f}) net ${b['net']:+9,.0f} maxDD ${b['dd']:,.0f}")
    return out


def main():
    data, out = sys.argv[1], sys.argv[2]
    curves = {}
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(data, f)), sp)
        print(f"\n######## {name} -> {sp['micro']} · $400 risk per trade · 2012-2026")
        main_tr = [t for t in run(B, sp) if t["day"].year >= 2012]
        r = summary(main_tr, sp, "KLC v1 (side filter, TP 1.5 ATR)")
        ok = all(r[k]["pf"] >= 1.2 and r[k]["pfs"] > 1 for k in r)
        print(f"  VERDICT KLC v1 {name}: {'PASS' if ok else 'FAIL'}")
        print("  -- information only --")
        summary([t for t in run(B, sp, side_filter=False) if t["day"].year >= 2012], sp, "no side filter")
        for k in (1.0, 2.0):
            summary([t for t in run(B, sp, tgt_k=k) if t["day"].year >= 2012], sp, f"side filter, TP {k} ATR")
        yrs = defaultdict(float)
        for t in main_tr:
            yrs[t["day"].year] += t["q"] * (t["pts"] * sp["pv"] - sp["base"])
        print("  KLC v1 by year: " + " · ".join(f"{y} {v:+,.0f}" for y, v in sorted(yrs.items())))
        curves[name] = [(t["day"], t["q"] * (t["pts"] * sp["pv"] - sp["base"])) for t in main_tr]
    pd.DataFrame([(k, d, v) for k, lst in curves.items() for d, v in lst], columns=["mkt", "day", "pnl"]).to_csv(
        os.path.join(out, "kl_cont_trades.csv"), index=False)


if __name__ == "__main__":
    main()
