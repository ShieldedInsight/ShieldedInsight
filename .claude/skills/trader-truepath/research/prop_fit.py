"""Prop-firm fitment search (pre-registered Dec 12 2026).
Requirements (all must hold):
  base   (2022-26 days, 5-day block bootstrap): median days to pass <= 30 (or to first payout <= 30), pass >= 60%, fail <= 40%,
         EV per $80 evaluation > 0
  stress A (2018-21 days only):           pass >= 50%, median <= 40 days
  stress B (+1 tick slippage per side):   pass >= 50%, median <= 40 days
Accounts: Tradeify 50K ($3K target, $2K EOD trailing, locks at start) and 150K ($9K, $4.5K); no consistency rule; min 3
trading days; funded first payout after 5 winning days >= $150 (50K) / $250 (150K), 50% of profit, min $250.
Candidates: ORB v2.0, NR4 ORB, Williams breakout, Keltner breakout, portfolios, and five new strategies (N1-N5) that must
first show PF >= 1.1 in both 2018-21 and 2022-26. Usage: python prop_fit.py <data15_dir>"""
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
import tourney3 as T3  # noqa: E402

ACCTS = {"50K": dict(target=3000, dd=2000, win=150, cap=50), "150K": dict(target=9000, dd=4500, win=250, cap=150)}
RISKS = (300, 400, 500, 600, 800, 1000, 1200, 1500, 2000)


# ---------------- five new strategies ----------------
def n1_london(B, D, sp, ctx):
    rg = [i for i in D.ix if 120 <= B.m[i] < 180]
    if len(rg) < 10:
        return None
    hi, lo = max(B.H[i] for i in rg), min(B.L[i] for i in rg)
    for i in [i for i in D.ix if 180 <= B.m[i] < 360]:
        up, dn = B.H[i] >= hi, B.L[i] <= lo
        if up and dn:
            return None
        if not (up or dn):
            continue
        s = 1 if up else -1
        e = max(hi, B.O[i]) if s == 1 else min(lo, B.O[i])
        stop = lo if s == 1 else hi
        return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i, s, e, stop, e + s * 2 * abs(e - stop)))
    return None


def n2_drive(B, D, sp, ctx):
    rg = T2.rth_between(B, D, 570, 600)
    nxt = T2.rth_between(B, D, 600, 605)
    if len(rg) < 6 or not nxt or D.adr is None:
        return None
    mv = B.C[rg[-1]] - D.o
    if abs(mv) < 0.4 * D.adr:
        return None
    s = 1 if mv > 0 else -1
    hi, lo = max(B.H[i] for i in rg), min(B.L[i] for i in rg)
    e = B.O[nxt[0]]
    stop = (hi + lo) / 2
    if (e - stop) * s <= 0:
        return None
    return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, nxt[0], s, e, stop, None))


def n3_idnr4(B, D, sp, ctx):
    p = D.prev
    if p is None or p.prev is None or not ctx["nr"].get(D.d, {}).get(4):
        return None
    if not (p.h < p.prev.h and p.l > p.prev.l):
        return None
    return T.orb_break(B, D, sp, 570, 600, 900, 2.0)


def n4_widebar(B, D, sp, ctx):
    rg = T2.rth_between(B, D, 570, 585)
    nxt = T2.rth_between(B, D, 585, 590)
    if len(rg) < 3 or not nxt or D.adr is None:
        return None
    hi, lo = max(B.H[i] for i in rg), min(B.L[i] for i in rg)
    if hi - lo < 0.3 * D.adr:
        return None
    pos = (B.C[rg[-1]] - lo) / (hi - lo)
    s = 1 if pos >= 0.75 else -1 if pos <= 0.25 else 0
    if s == 0:
        return None
    e = B.O[nxt[0]]
    stop = lo if s == 1 else hi
    if (e - stop) * s <= 0:
        return None
    return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, nxt[0], s, e, stop, e + s * 1.5 * abs(e - stop)))


def n5_compressed(B, D, sp, ctx):
    on = [i for i in D.ix if B.m[i] >= 1080 or B.m[i] < 570]
    if len(on) < 50 or D.adr is None:
        return None
    if max(B.H[i] for i in on) - min(B.L[i] for i in on) >= 0.5 * D.adr:
        return None
    return T.orb_break(B, D, sp, 570, 600, 900, 3.0)


NEW = {"N1 London ORB": n1_london, "N2 Opening drive": n2_drive, "N3 Inside day + NR4 ORB": n3_idnr4,
       "N4 Wide first 15-min bar": n4_widebar, "N5 Compressed-overnight ORB": n5_compressed}
OLD = {"Williams breakout (k 0.4)": T3.williams(0.4, "open"), "NR4 + 30-min ORB (2R)": T3.nr_orb(4, 2.0),
       "Keltner breakout (2.5 ATR)": T3.keltner(2.5, "close")}


# ---------------- daily P&L at a given risk ----------------
def daily_at(rows, sp, risk, cap, cal, slip_ticks=0):
    d = defaultdict(float)
    extra = 2 * slip_ticks * sp["tick"] * sp["pv"]
    for r in rows:
        q = min(cap, int(risk // (r["riskpts"] * sp["pv"] + sp["base"])))
        if q >= 1:
            d[r["day"]] += q * (r["pts"] * sp["pv"] - sp["base"] - extra)
    return [d.get(x, 0.0) for x in cal]


def mc(daily, acct, runs=4000, seed=7, horizon=150, block=5):
    """Block bootstrap: evaluation then funded phase to the first payout. Returns dict."""
    rnd = random.Random(seed)
    n = len(daily)
    res = dict(p=0, f=0, o=0, dtp=[], paid=0, dpay=[], usd=0.0)
    for _ in range(runs):
        seq = []
        while len(seq) < 2 * horizon:
            j = rnd.randrange(0, n - block)
            seq += daily[j:j + block]
        bal = peak = 0.0
        floor, ok, k, traded = -acct["dd"], None, 0, 0
        for k in range(horizon):
            x = seq[k]
            bal += x
            traded += x != 0
            peak = max(peak, bal)
            if bal <= floor:
                ok = False
                break
            floor = min(peak - acct["dd"], 0.0)
            if bal >= acct["target"] and traded >= 3:
                ok = True
                break
        if ok is None:
            res["o"] += 1
            continue
        if not ok:
            res["f"] += 1
            continue
        res["p"] += 1
        res["dtp"].append(k + 1)
        bal = peak = 0.0
        floor, wins = -acct["dd"], 0
        for k2 in range(k + 1, 2 * horizon):
            x = seq[k2]
            bal += x
            if bal <= floor:
                break
            wins += x >= acct["win"]
            peak = max(peak, bal)
            floor = min(peak - acct["dd"], 0.0)
            if wins >= 5 and bal > 0 and 0.5 * bal >= 250:
                res["paid"] += 1
                res["dpay"].append(k2 + 1)
                res["usd"] += min(0.5 * bal, 5000)
                break
    r = runs
    return dict(pass_=res["p"] / r, fail=res["f"] / r, open=res["o"] / r,
                med=statistics.median(res["dtp"]) if res["dtp"] else float("inf"),
                paid=res["paid"] / r, medpay=statistics.median(res["dpay"]) if res["dpay"] else float("inf"),
                ev=res["usd"] / r - 80.0)


def fmt(m):
    return (f"pass {100 * m['pass_']:3.0f}% fail {100 * m['fail']:3.0f}% · median {m['med']:4.0f} d to pass · payout {100 * m['paid']:3.0f}% "
            f"(median {m['medpay']:4.0f} d) · EV/eval ${m['ev']:+,.0f}")


def main():
    data = sys.argv[1]
    print("=" * 110)
    print("STEP 1 · five new strategies (PF after costs; must be >= 1.1 in BOTH 2018-21 and 2022-26 to continue)")
    rows_all = {}
    built = {}
    for name in ("NQ", "ES"):
        B, days, ctx, sp = T2.build(data, name)
        built[name] = (B, days, ctx, sp)
        for lab, fn in {**NEW, **OLD}.items():
            rows = [r for D in days if D.full for r in [fn(B, D, sp, ctx)] if r]
            rows_all[(name, lab)] = rows
            if lab in NEW:
                a, b, c = T.stats(rows, 2012, 2017), T.stats(rows, 2018, 2021), T.stats(rows, 2022, 2026)
                ok = a is not None and b and c and b["pf"] >= 1.1 and c["pf"] >= 1.1
                f = lambda s: f"PF {s['pf']:.2f} n {s['n']:4d}" if s else "n/a"  # noqa: E731
                print(f"  {sp['micro']} {lab:<30} 2012-17 {f(a):<16} 2018-21 {f(b):<16} 2022-26 {f(c):<16} -> {'QUALIFIES' if ok else 'out'}")
    # ---------------- candidate daily series ----------------
    orb = pd.read_csv(os.path.join(HERE, "orb_variants_daily.csv"), parse_dates=["day"]).set_index("day")["C"]
    orb.index = [d.date() for d in orb.index]
    cal = [d for d in orb.index if d.year >= 2018]
    cal_b = [d for d in cal if d.year >= 2022]
    cal_a = [d for d in cal if d.year <= 2021]
    sp_nq = built["NQ"][3]
    cands = {}

    def v2(risk, cal_, slip=0):
        # v2.0 daily P&L is stored at $400 / $600 (displacement); scale linearly; slippage ~ 3 contracts per $400 trade
        base = [orb[d] * risk / 400.0 for d in cal_]
        if slip:
            base = [x - (slip * 2 * 0.25 * 2.0) * 3 * risk / 400.0 if x != 0 else 0.0 for x in base]
        return base
    cands["ORB v2.0"] = lambda risk, cal_, slip=0: v2(risk, cal_, slip)
    for lab in OLD:
        cands[lab] = (lambda lab: lambda risk, cal_, slip=0: daily_at(rows_all[("NQ", lab)], sp_nq, risk, 150, cal_, slip))(lab)
    for (mk, lab), rows in rows_all.items():
        if lab in NEW and mk == "NQ":
            b, c = T.stats(rows, 2018, 2021), T.stats(rows, 2022, 2026)
            if b and c and b["pf"] >= 1.1 and c["pf"] >= 1.1:
                cands[lab] = (lambda rows: lambda risk, cal_, slip=0: daily_at(rows, sp_nq, risk, 150, cal_, slip))(rows)
    cands["v2.0 + NR4 ORB"] = lambda risk, cal_, slip=0: [x + y for x, y in zip(cands["ORB v2.0"](risk, cal_, slip), cands["NR4 + 30-min ORB (2R)"](risk, cal_, slip))]
    cands["v2.0 + Williams"] = lambda risk, cal_, slip=0: [x + y for x, y in zip(cands["ORB v2.0"](risk, cal_, slip), cands["Williams breakout (k 0.4)"](risk, cal_, slip))]
    cands["All four (v2.0, NR4, Williams, Keltner)"] = lambda risk, cal_, slip=0: [sum(t) for t in zip(*(cands[k](risk, cal_, slip) for k in ("ORB v2.0", "NR4 + 30-min ORB (2R)", "Williams breakout (k 0.4)", "Keltner breakout (2.5 ATR)")))]
    print("\n" + "=" * 110)
    print("STEP 2 · prop Monte Carlo on 2022-26 days (block bootstrap), risk grid; marked FIT when every requirement holds")
    fits = []
    for acct_name, acct in ACCTS.items():
        print(f"\n  ---- Tradeify {acct_name}: ${acct['target']:,} target · ${acct['dd']:,} trailing ----")
        for lab, fn in cands.items():
            best = None
            for risk in RISKS:
                base = mc(fn(risk, cal_b), acct)
                ok_base = (base["med"] <= 30 or base["medpay"] <= 30) and base["pass_"] >= 0.60 and base["fail"] <= 0.40 and base["ev"] > 0
                if not ok_base:
                    continue
                sa = mc(fn(risk, cal_a), acct, seed=11)
                sb = mc(fn(risk, cal_b, 1), acct, seed=13)
                ok = sa["pass_"] >= 0.5 and sa["med"] <= 40 and sb["pass_"] >= 0.5 and sb["med"] <= 40
                print(f"    {lab:<42} ${risk:>5}: {fmt(base)}")
                print(f"    {'':<42}        stress 2018-21: {fmt(sa)}")
                print(f"    {'':<42}        stress +1 tick: {fmt(sb)}   -> {'FIT' if ok else 'fails stress'}")
                if ok:
                    fits.append((acct_name, lab, risk, base, sa, sb))
            # also show the fastest risk level that keeps pass >= fail, even if it misses 30 d, for context
            ctxline = []
            for risk in RISKS:
                m = mc(fn(risk, cal_b), acct, runs=1500)
                ctxline.append(f"${risk}: {100 * m['pass_']:.0f}%/{100 * m['fail']:.0f}%/{m['med']:.0f}d")
            print(f"    {lab:<42} grid pass/fail/median: " + " · ".join(ctxline))
    print("\n" + "=" * 110)
    print("RESULT · configurations meeting every requirement:")
    if not fits:
        print("  none")
    for acct_name, lab, risk, base, sa, sb in sorted(fits, key=lambda x: (x[3]["med"], -x[3]["pass_"])):
        print(f"  {acct_name:<5} {lab:<42} ${risk:>5}  base: {fmt(base)}")
        print(f"  {'':<5} {'':<42}         2018-21: {fmt(sa)} · +1 tick: {fmt(sb)}")


if __name__ == "__main__":
    main()
