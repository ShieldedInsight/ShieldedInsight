"""Round 3: full backtests of the round-2 leaders (Williams volatility breakout, NR-n + ORB, Keltner breakout) on MNQ and MES.
  1) settings grids, chosen on 2018-21 (best net/DD with PF > 1), checked once on 2022-26; plateau = share of cells profitable
  2) sizing: fixed $ risk 400/600/900/1350, fixed 1/2/5 micros, 1% of equity compounding from $50K
  3) MNQ portfolio with ORB v2.0 (daily P&L from recommend_curves.py) + prop-account Monte Carlo (Tradeify 50K / 150K)
Usage: python tourney3.py <data15_dir>"""
import math
import os
import random
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import tourney as T  # noqa: E402
import tourney2 as T2  # noqa: E402


def williams(k, stop_mode):
    def f(B, D, sp, ctx):
        if D.prev is None:
            return None
        r = D.prev.h - D.prev.l
        up, dn = D.o + k * r, D.o - k * r
        stop = (lambda s: D.o) if stop_mode == "open" else (lambda s: (up - 0.5 * k * r) if s == 1 else (dn + 0.5 * k * r))
        return T2.stop_entry(B, D, sp, up, dn, 575, 900, stop)
    return f


def nr_orb(n, R, mins=30):
    def f(B, D, sp, ctx):
        return T.orb_break(B, D, sp, 570, 570 + mins, 900, R) if ctx["nr"].get(D.d, {}).get(n) else None
    return f


def keltner(mult, exit_mode):
    def f(B, D, sp, ctx):
        e20, a15, is15 = ctx["e20"], ctx["atr15"], ctx["is15"]
        for i in T2.rth_between(B, D, 600, 900):
            if not is15[i] or i + 1 >= B.n:
                continue
            s = 1 if B.C[i] > e20[i] + mult * a15[i] else -1 if B.C[i] < e20[i] - mult * a15[i] else 0
            if s == 0:
                continue
            e = B.O[i + 1]
            stop = e20[i]
            if (e - stop) * s <= 0:
                return None
            tgt = None if exit_mode == "close" else e + s * 2 * abs(e - stop)
            return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i + 1, s, e, stop, tgt))
        return None
    return f


FAMILIES = {
    "Williams volatility breakout": {f"k {k} · stop {sm}": williams(k, sm) for k in (0.3, 0.4, 0.5, 0.6, 0.7) for sm in ("open", "half-k")},
    "NR-n + 30-min ORB": {f"NR{n} · {R}R": nr_orb(n, R) for n in (3, 4, 5, 7) for R in (2.0, 3.0, 4.0)},
    "Keltner breakout": {f"{m} ATR · exit {ex}": keltner(m, ex) for m in (1.5, 2.0, 2.5) for ex in ("close", "2R")},
}


def resize(rows, sp, mode, val):
    out = []
    for r in rows:
        if mode == "risk":
            q = int(val // (r["riskpts"] * sp["pv"] + sp["base"]))
        else:
            q = int(val)
        if q >= 1:
            out.append(dict(day=r["day"], pnl=q * (r["pts"] * sp["pv"] - sp["base"]), pnls=q * (r["pts"] * sp["pv"] - sp["stress"]), q=q, r=r))
    return out


def compounding(rows, sp, start=50000.0, pct=0.01, a=2018):
    eq, pk, mdd, cap = start, start, 0.0, 0
    for r in rows:
        if r["day"].year < a:
            continue
        q = int(eq * pct // (r["riskpts"] * sp["pv"] + sp["base"]))
        q = min(q, 150)
        cap += q == 150
        if q < 1:
            continue
        eq += q * (r["pts"] * sp["pv"] - sp["base"])
        pk = max(pk, eq)
        mdd = min(mdd, eq / pk - 1)
    yrs = 2026.9 - a
    return eq, (eq / start) ** (1 / yrs) - 1, mdd, cap


def prop(daily, target, dd, runs=5000, seed=3, horizon=250):
    rnd = random.Random(seed)
    p = f_ = o = 0
    dtp = []
    for _ in range(runs):
        bal = peak = 0.0
        floor, res = -dd, None
        for k in range(horizon):
            bal += rnd.choice(daily)
            peak = max(peak, bal)
            if bal <= floor:
                res = False
                break
            floor = min(peak - dd, 0.0)
            if bal >= target:
                res = True
                break
        if res is True:
            p += 1
            dtp.append(k + 1)
        elif res is False:
            f_ += 1
        else:
            o += 1
    return f"pass {100 * p / runs:3.0f}% · fail {100 * f_ / runs:3.0f}% · open {100 * o / runs:3.0f}% · median {statistics.median(dtp) if dtp else float('nan'):.0f} days"


def line(s):
    return (f"n {s['n']:4d} ({s['tpy']:3.0f}/yr) win {s['win']:3.0f}% PF {s['pf']:.2f} (stress {s['pfs']:.2f}) net ${s['net']:+9,.0f} "
            f"DD ${s['dd']:+8,.0f} net/DD {s['rdd']:5.1f} Sharpe {s['sh']:.2f} yrs+ {s['pos']}/{s['yrs']}")


def main():
    data = sys.argv[1]
    chosen_daily = {}
    for name in ("NQ", "ES"):
        B, days, ctx, sp = T2.build(data, name)
        print(f"\n################################ {name} -> {sp['micro']}")
        for fam, cells in FAMILIES.items():
            res = {}
            for lab, fn in cells.items():
                rows = [r for D in days if D.full for r in [fn(B, D, sp, ctx)] if r]
                res[lab] = rows
            a = {k: T.stats(v, 2018, 2021) for k, v in res.items()}
            b = {k: T.stats(v, 2022, 2026) for k, v in res.items()}
            plat_a = sum(1 for v in a.values() if v and v["pf"] > 1) / len(a)
            plat_b = sum(1 for v in b.values() if v and v["pf"] > 1) / len(b)
            elig = {k: v for k, v in a.items() if v and v["pf"] > 1 and v["n"] >= 60}
            print(f"\n  == {fam} · {len(cells)} settings · profitable in 2018-21: {100 * plat_a:.0f}% · in 2022-26: {100 * plat_b:.0f}%")
            if not elig:
                print("     no setting profitable in 2018-21")
                continue
            best = max(elig, key=lambda k: elig[k]["rdd"])
            print(f"     chosen on 2018-21: {best}")
            for pl, x, y in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26 check", 2022, 2026), ("2018-26", 2018, 2026)):
                s = T.stats(res[best], x, y)
                if s:
                    print(f"       {pl:<14} {line(s)}")
            rows = [r for r in res[best] if r["day"].year >= 2018]
            print("     sizing, 2018-26:")
            for mode, val, lab in (("risk", 400, "$400 risk"), ("risk", 600, "$600 risk"), ("risk", 900, "$900 risk"), ("risk", 1350, "$1,350 risk"),
                                   ("fixed", 1, "1 micro"), ("fixed", 2, "2 micros"), ("fixed", 5, "5 micros")):
                rr = resize(rows, sp, mode, val)
                s = T.stats(rr, 2018, 2026)
                if s:
                    print(f"       {lab:<12} PF {s['pf']:.2f} · net ${s['net']:+9,.0f} · max DD ${s['dd']:+8,.0f} · net/DD {s['rdd']:5.1f} · "
                          f"avg contracts {statistics.mean(r['q'] for r in rr):.1f}")
            eq, cagr, mdd, cap = compounding(res[best], sp)
            print(f"       1% equity  $50,000 -> ${eq:,.0f} (2018-26) · {100 * cagr:+.1f}%/yr · max DD {100 * mdd:.1f}% · trades at the 150-micro cap: {cap}")
            if name == "NQ":
                d = defaultdict(float)
                for r in res[best]:
                    d[r["day"]] += r["pnl"]
                chosen_daily[fam] = d
    # ---------------- portfolio on MNQ ----------------
    p = os.path.join(HERE, "orb_variants_daily.csv")
    if not os.path.exists(p):
        print("\n(ORB v2.0 daily series not found - portfolio skipped)")
        return
    orb = pd.read_csv(p, parse_dates=["day"]).set_index("day")
    v2 = orb["C"]
    v2.index = [d.date() for d in v2.index]
    cal = [d for d in v2.index if d.year >= 2018]
    comp = {"ORB v2.0": {d: v2[d] for d in cal}}
    for fam, d in chosen_daily.items():
        comp[fam] = {x: d.get(x, 0.0) for x in cal}
    M = pd.DataFrame(comp, index=cal).fillna(0.0)
    print("\n################################ MNQ portfolio, 2018-26 (each component at $400 risk; v2.0 $600 on displacement days)")
    print("  daily P&L correlation:")
    print("   " + M.corr().round(2).to_string().replace("\n", "\n   "))

    def show(lab, s):
        x = s[[d.year >= 2018 for d in s.index]]
        eq = x.cumsum()
        dd = (eq - eq.cummax()).min()
        t = x[x != 0]
        g, l = t[t > 0].sum(), -t[t < 0].sum()
        a1 = x[[2018 <= d.year <= 2021 for d in x.index]]
        a2 = x[[d.year >= 2022 for d in x.index]]
        yp = sum(v > 0 for v in x.groupby([d.year for d in x.index]).sum())
        print(f"  {lab:<44} net ${x.sum():+9,.0f} · max DD ${dd:+8,.0f} · net/DD {x.sum() / -dd:5.1f} · day-PF {g / l:.2f} · "
              f"Sharpe {x.mean() / x.std() * math.sqrt(252):.2f} · 2018-21 ${a1.sum():+,.0f} · 2022-26 ${a2.sum():+,.0f} · yrs+ {yp}/9")
        return x
    show("ORB v2.0 alone", M["ORB v2.0"])
    for fam in chosen_daily:
        show(f"{fam} alone", M[fam])
    allp = show("PORTFOLIO: v2.0 + all three", M.sum(axis=1))
    best2 = max(chosen_daily, key=lambda f: M[f].sum() / -(M[f].cumsum() - M[f].cumsum().cummax()).min())
    two = show(f"PORTFOLIO: v2.0 + {best2}", M["ORB v2.0"] + M[best2])
    print("\n  prop Monte Carlo (resampling 2022-26 days; risk scaled from $400; no consistency rule):")
    for lab, s in (("ORB v2.0 alone", M["ORB v2.0"]), (f"v2.0 + {best2}", M["ORB v2.0"] + M[best2]), ("v2.0 + all three", M.sum(axis=1))):
        pool = [v for d, v in s.items() if d.year >= 2022]
        for scale, rl in ((1.0, "$400"), (1.5, "$600"), (2.25, "$900")):
            print(f"    {lab:<36} {rl:>5}: 50K ($3K target, $2K DD) {prop([v * scale for v in pool], 3000, 2000)}  |  "
                  f"150K ($9K, $4.5K) {prop([v * scale for v in pool], 9000, 4500)}")


if __name__ == "__main__":
    main()
