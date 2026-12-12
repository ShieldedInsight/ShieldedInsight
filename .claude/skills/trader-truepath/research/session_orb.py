"""The ORB mechanism in other sessions (pre-registered Dec 12 2026). Same rules as the NY ORB: range, candle side, first
break must be on that side, stop at the other edge, 3R, flat by the session end; $400 risk; costs in.
  ASIA   range 18:00-19:00, entries to 01:00, flat 02:55
  LONDON range 03:00-04:00, entries to 08:00, flat 09:25
  PRE    range 08:00-09:00, entries to 09:25, flat 09:25 (too short? reported anyway)
  NY30   range 09:30-10:00, entries to 15:00, flat 15:55 (comparison)
  NY     range 09:00-10:00, entries to 15:00, flat 15:55 (the bot's rule, reference)
Chosen on 2018-21 (PF >= 1.15 and > 100 trades), checked once on 2022-26; correlation with the NY ORB reported.
Writes session_orb_daily.csv. Usage: python session_orb.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd

import overnight as O

HERE = os.path.dirname(os.path.abspath(__file__))
SESS = {"ASIA": (1080, 1140, 60, 175), "LONDON": (180, 240, 480, 565), "PRE": (480, 540, 565, 565),
        "NY30": (570, 600, 900, 955), "NY": (540, 600, 900, 955)}


def order(m, a):
    return (m - 1080) % 1440 - (a - 1080) % 1440   # minutes since `a` in session order (session starts 18:00)


def run(sp, data):
    df = pd.read_parquet(os.path.join(data, sp["f"]))
    S = O.sessions(df)
    rows = {k: [] for k in SESS}
    for d, g in S:
        m, o, h, l, c = g.m.values, g.open.values, g.high.values, g.low.values, g.close.values
        so = (m - 1080) % 1440
        for k, (r0, r1, e1, fl) in SESS.items():
            R0, R1, E1, FL = [(x - 1080) % 1440 for x in (r0, r1, e1, fl)]
            ri = np.where((so >= R0) & (so < R1))[0]
            if len(ri) < (R1 - R0) // 5 - 1:
                continue
            hi, lo = h[ri].max(), l[ri].min()
            side = 1 if c[ri[-1]] > o[ri[0]] else -1 if c[ri[-1]] < o[ri[0]] else 0
            if side == 0 or hi <= lo:
                continue
            risk = hi - lo
            q = int(400 // (risk * sp["pv"] + sp["cost"]))
            if q < 1:
                continue
            ai = np.where((so >= R1) & (so < FL))[0]
            fill = None
            for i in ai:
                if so[i] >= E1:
                    break
                up, dn = h[i] >= hi, l[i] <= lo
                if up and dn:
                    break
                if up or dn:
                    if (1 if up else -1) == side:
                        fill = (i, max(hi, o[i]) if side == 1 else min(lo, o[i]))
                    break
            if fill is None:
                continue
            i0, e = fill
            stop, tp = (lo, e + 3 * risk) if side == 1 else (hi, e - 3 * risk)
            x = None
            for j in ai[ai >= i0]:
                hs = l[j] <= stop if side == 1 else h[j] >= stop
                ht = (h[j] >= tp if side == 1 else l[j] <= tp) and j > i0
                if hs:
                    x = (min(stop, o[j]) if side == 1 else max(stop, o[j])) if j > i0 else stop
                    break
                if ht:
                    x = tp
                    break
            if x is None:
                last = ai[-1]
                x = c[last]
            rows[k].append((d, q * (side * (x - e) * sp["pv"] - sp["cost"]), side * (x - e) / risk, sp["cost"] / (risk * sp["pv"])))
    return rows


def main():
    data = sys.argv[1]
    daily = {}
    for name, sp in O.SPEC.items():
        rows = run(sp, data)
        print(f"\n######## {name} -> {sp['micro']} · session ORBs · $400 risk · after costs")
        for k in SESS:
            line = []
            for lab, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
                s = O.st(rows[k], a, b)
                cr = np.mean([r[3] for r in rows[k] if a <= r[0].year <= b] or [np.nan])
                line.append(f"{lab}: n {s['n']:4d} PF {s['pf']:.2f} net ${s['net']:+8,.0f} DD ${s['dd']:+7,.0f} (cost {100*cr:.0f}% of R)" if s else f"{lab}: n/a")
            print(f"  {k:<6} " + " | ".join(line))
            daily[f"{sp['micro']} {k}"] = pd.Series({pd.Timestamp(r[0]): r[1] for r in rows[k]})
        D = pd.DataFrame(daily).fillna(0.0)
        for k in ("ASIA", "LONDON", "PRE", "NY30"):
            a, b = D[f"{sp['micro']} {k}"], D[f"{sp['micro']} NY"]
            m = (D.index.year >= 2018)
            print(f"  corr {k} vs NY ORB (2018-26 daily): {np.corrcoef(a[m], b[m])[0, 1]:+.2f}")
        sel = {k: O.st(rows[k], 2018, 2021) for k in ("ASIA", "LONDON", "PRE", "NY30")}
        ok = {k: v for k, v in sel.items() if v and v["n"] > 100 and v["pf"] >= 1.15}
        for k, v in ok.items():
            c = O.st(rows[k], 2022, 2026)
            print(f"  PASSED 2018-21: {k} PF {v['pf']:.2f} -> 2022-26 PF {c['pf']:.2f} net ${c['net']:+,.0f} -> {'HOLDS' if c['pf'] >= 1.15 else 'FAILS'}")
        if not ok:
            print("  no new session passed 2018-21 (PF >= 1.15)")
    pd.DataFrame(daily).fillna(0.0).sort_index().to_csv(os.path.join(HERE, "session_orb_daily.csv"))


if __name__ == "__main__":
    main()
