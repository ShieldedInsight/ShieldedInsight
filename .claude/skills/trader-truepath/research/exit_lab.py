"""Exit and stop management for TruePath ML v1.9 (Dec 4 2026), motivated by the user's 2026 TradingView export:
37 of 46 losers never showed more than $200 open profit; winners closed at 15:55 kept $288 of an average $469 peak;
only 3 of 98 trades reached the 3R / 3x target; capped-stop days (PF 1.59) beat normal days (PF 0.90).
All variants trade the SAME days: v1.9 entries (candle side, first break, no half size, $400 risk) on days the
walk-forward ML filter keeps (ml_orb.py, keep 60%). Fixed before running:
  V0  as exported       normal days 3R; wide days capped stop, 3x target (the user's setting)
  V1  default v1.9      wide days 1.5x target
  V2  breakeven         V0, stop moves to entry (+ costs) once the trade is +1R
  V3  trail after 1R    V0, once +1R the stop trails 1R behind the best price since entry
  V4  time stop         V0, exit at 12:30 if the trade is not at least +0.25R
  V5  2R everywhere     normal days 2R, wide days 2x
  V6  one stop size     every day: 1 contract, stop = what $400 allows (capped), target 3x  (ignores the range for the stop)
  V7  one stop · 1.5x   as V6 with target 1.5x
Choose on 2012-2021, check 2022-2026; then Tradeify per-$80-purchase economics for the shortlist.
Usage: python exit_lab.py <data_dir>"""
import math
import random
import statistics
import sys

import numpy as np
import pandas as pd

import ml_audit as A
import ml_orb as MO
import wide_lab as W
from deploy_stats import account, FIRMS
from payout_lab import load_days

PV, TICK, RISK = 2.0, 0.25, 400.0
COST = 2 * (1.55 + TICK * PV)


def trade(dd, v):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return None
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    if not side:
        return None
    w = hi - lo
    edge = hi if side == 1 else lo
    for j, x in enumerate(after):
        if x[0] >= 15 * 60:
            return None
        up, dn = x[2] >= hi, x[3] <= lo
        if not (up or dn):
            continue
        if (up and dn) or (1 if up else -1) != side:
            return None
        e = max(edge, x[1]) if side == 1 else min(edge, x[1])
        cap = math.floor((RISK - COST) / PV / TICK) * TICK
        q = int(RISK // (w * PV + COST))
        if v in ("V6", "V7") or q < 1:
            q, sd = 1, cap
            k = {"V1": 1.5, "V5": 2.0, "V7": 1.5}.get(v, 3.0)
        else:
            sd = w
            k = 2.0 if v == "V5" else 3.0
        stop, tgt = e - side * sd, e + side * k * sd
        best = e
        for jj in range(j, len(after)):
            b = after[jj]
            if (b[3] <= stop) if side == 1 else (b[2] >= stop):
                px = stop if (jj == j or side * (b[1] - stop) > 0) else b[1]
                return q * (side * (px - e) * PV - COST)
            if jj > j and ((b[2] >= tgt) if side == 1 else (b[3] <= tgt)):
                return q * (side * (tgt - e) * PV - COST)
            if v == "V4" and b[0] + 5 > 12 * 60 + 30 and b[0] <= 12 * 60 + 30 and side * (b[4] - e) < 0.25 * sd:
                return q * (side * (b[4] - e) * PV - COST)
            best = max(best, b[2]) if side == 1 else min(best, b[3])
            if side * (best - e) >= sd:
                if v == "V2":
                    stop = e + side * COST / PV if side * (stop - e) < 0 else stop
                if v == "V3":
                    ns = best - side * sd
                    stop = max(stop, ns) if side == 1 else min(stop, ns)
        return q * (side * (after[-1][4] - e) * PV - COST)
    return None


def pf(x):
    x = np.asarray([v for v in x if v != 0])
    g, l_ = x[x > 0].sum(), -x[x < 0].sum()
    return g / l_ if l_ else float("nan")


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    Dl = load_days(data, "nq")
    D = {dd["date"]: dd for dd in Dl}
    df = df[df.index.isin(D.keys())]
    W.NORMAL_K = 3.0
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    X = MO.side_adjust(df)
    win = (base > 0).astype(float).where(base != 0)
    p, thr = MO.walk(X, win, range(2012, 2027), "clf", keep=0.60)
    keep = (p >= thr)
    S = {}
    for v in ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7"):
        S[v] = pd.Series({d: ((trade(D[d], v) or 0.0) if keep.get(d, False) else 0.0) for d in df.index})
    names = {"V0": "as exported (3R / cap 3x)", "V1": "cap 1.5x (v1.9 default)", "V2": "breakeven after +1R", "V3": "trail 1R after +1R",
             "V4": "time stop 12:30 (< +0.25R)", "V5": "2R everywhere", "V6": "one stop size · 3x", "V7": "one stop size · 1.5x"}
    print("TruePath ML v1.9 · exit / stop variants on the ML-kept days · $400 · after costs")
    for v, s in S.items():
        out = []
        for a, b in ((2012, 2021), (2022, 2026), (2026, 2026)):
            x = s[s.index.map(lambda d: a <= d.year <= b)]
            x = x[x != 0]
            eq = x.cumsum()
            dd = (eq - eq.cummax()).min()
            out.append(f"{len(x):4d} tr win {100 * (x > 0).mean():3.0f}% PF {pf(x):4.2f} net ${x.sum():+8,.0f} DD ${dd:,.0f}")
        print(f"  {v} {names[v]:<28} 2012-21: {out[0]} | 2022-26: {out[1]} | 2026: {out[2]}")
    print("\nPER $80 TRADEIFY 50K PURCHASE (pass · paid · median days to 1st payout · $ per purchase), starts 2018-26 / 2022-26 / bootstrap")
    F = FIRMS["Tradeify"]
    for v, s in S.items():
        dates, pnl = list(s.index), list(s.values)
        cells = []
        for lo in (2018, 2022):
            outs = [account(pnl, i, F) for i, d in enumerate(dates) if d.year >= lo]
            cells.append(outs)
        i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
        bs = pnl[i0:]
        rng = random.Random(4)
        bo = []
        for _ in range(2000):
            seq = []
            while len(seq) < 504:
                j = rng.randrange(0, len(bs) - 20)
                seq += bs[j:j + 20]
            bo.append(account(seq[:504], 0, F))
        cells.append(bo)
        txt = []
        for outs in cells:
            n = len(outs)
            paid = [o for o in outs if o[1] is not None]
            txt.append(f"{100 * sum(o[0] == 'pass' for o in outs) / n:3.0f}% · {100 * len(paid) / n:3.0f}% · {statistics.median([o[1] for o in paid]) if paid else float('nan'):4.0f}d · ${statistics.mean(o[2] for o in outs):5,.0f}")
        print(f"  {v} {names[v]:<28} {' | '.join(txt)}")


if __name__ == "__main__":
    main()
