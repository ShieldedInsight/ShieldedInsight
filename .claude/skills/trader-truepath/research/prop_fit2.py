"""Prop fitment, round 2: drawdown-aware (cushion) sizing. Same requirements as prop_fit.py.
Each day's risk = cushion / c (cushion = balance - trailing floor), optionally capped; daily P&L is the candidate's $400-risk
series scaled by risk / 400 (fixed-$ risk scales P&L almost linearly). Risk below $150 = no trade that day.
Usage: python prop_fit2.py <data15_dir>"""
import os
import random
import statistics
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import prop_fit as P  # noqa: E402
import tourney2 as T2  # noqa: E402

CS = (2.0, 2.5, 3.0, 4.0, 5.0, 6.0)
CAPS = (None, 600, 800, 1000, 1500)


def mc_cushion(base400, acct, c, cap, runs=4000, seed=7, horizon=150, block=5, min_risk=150.0):
    rnd = random.Random(seed)
    n = len(base400)
    res = dict(p=0, f=0, o=0, dtp=[], paid=0, dpay=[], usd=0.0)
    for _ in range(runs):
        seq = []
        while len(seq) < 2 * horizon:
            j = rnd.randrange(0, n - block)
            seq += base400[j:j + block]
        bal = peak = 0.0
        floor, ok, k, traded = -acct["dd"], None, 0, 0
        for k in range(horizon):
            risk = (bal - floor) / c
            if cap:
                risk = min(risk, cap)
            x = seq[k] * risk / 400.0 if risk >= min_risk else 0.0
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
            risk = (bal - floor) / c
            if cap:
                risk = min(risk, cap)
            x = seq[k2] * risk / 400.0 if risk >= min_risk else 0.0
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


def main():
    data = sys.argv[1]
    B, days, ctx, sp = T2.build(data, "NQ")
    rows = {lab: [r for D in days if D.full for r in [fn(B, D, sp, ctx)] if r] for lab, fn in {**P.OLD, "N2 Opening drive": P.n2_drive}.items()}
    orb = pd.read_csv(os.path.join(HERE, "orb_variants_daily.csv"), parse_dates=["day"]).set_index("day")["C"]
    orb.index = [d.date() for d in orb.index]
    cal = [d for d in orb.index if d.year >= 2018]
    pools = {"base": [d for d in cal if d.year >= 2022], "2018-21": [d for d in cal if d.year <= 2021]}

    def series(lab, cal_, slip=0):
        if lab == "ORB v2.0":
            return [orb[d] - ((1.0 * 3) if (slip and orb[d] != 0) else 0.0) for d in cal_]
        if lab == "v2.0 + NR4 ORB":
            return [a + b for a, b in zip(series("ORB v2.0", cal_, slip), series("NR4 + 30-min ORB (2R)", cal_, slip))]
        if lab == "v2.0 + N2 Opening drive":
            return [a + b for a, b in zip(series("ORB v2.0", cal_, slip), series("N2 Opening drive", cal_, slip))]
        return P.daily_at(rows[lab], sp, 400, 150, cal_, slip)

    labs = ["ORB v2.0", "v2.0 + NR4 ORB", "v2.0 + N2 Opening drive", "NR4 + 30-min ORB (2R)", "N2 Opening drive",
            "Williams breakout (k 0.4)", "Keltner breakout (2.5 ATR)"]
    fits = []
    for acct_name, acct in P.ACCTS.items():
        print(f"\n---- Tradeify {acct_name}: ${acct['target']:,} target · ${acct['dd']:,} trailing · cushion sizing ----")
        for lab in labs:
            b0 = series(lab, pools["base"])
            grid = []
            for c in CS:
                for cap in CAPS:
                    m = mc_cushion(b0, acct, c, cap)
                    grid.append((c, cap, m))
                    ok_base = (m["med"] <= 30 or m["medpay"] <= 30) and m["pass_"] >= 0.60 and m["fail"] <= 0.40 and m["ev"] > 0
                    if not ok_base:
                        continue
                    sa = mc_cushion(series(lab, pools["2018-21"]), acct, c, cap, seed=11)
                    sb = mc_cushion(series(lab, pools["base"], 1), acct, c, cap, seed=13)
                    ok = sa["pass_"] >= 0.5 and sa["med"] <= 40 and sb["pass_"] >= 0.5 and sb["med"] <= 40
                    capt = f"cap ${cap}" if cap else "no cap"
                    print(f"  {lab:<28} c {c} {capt:<10} base:    {P.fmt(m)}")
                    print(f"  {'':<28} {'':<15} 2018-21: {P.fmt(sa)}")
                    print(f"  {'':<28} {'':<15} +1 tick: {P.fmt(sb)}  -> {'FIT' if ok else 'fails stress'}")
                    if ok:
                        fits.append((acct_name, lab, c, cap, m, sa, sb))
            top = sorted(grid, key=lambda g: (g[2]["med"] > 30, -(g[2]["pass_"] - g[2]["fail"])))[:3]
            print(f"  {lab:<28} best of grid: " + " | ".join(
                f"c {g[0]} {('cap $' + str(g[1])) if g[1] else 'no cap'}: {100 * g[2]['pass_']:.0f}%/{100 * g[2]['fail']:.0f}%/{g[2]['med']:.0f}d" for g in top))
    print("\nRESULT · configurations meeting every requirement:")
    if not fits:
        print("  none")
    for acct_name, lab, c, cap, m, sa, sb in sorted(fits, key=lambda x: (x[4]["med"], -x[4]["pass_"])):
        print(f"  {acct_name:<5} {lab:<28} c {c} {('cap $' + str(cap)) if cap else 'no cap'} · base: {P.fmt(m)}")
        print(f"  {'':<5} {'':<28} 2018-21: {P.fmt(sa)} · +1 tick: {P.fmt(sb)}")


if __name__ == "__main__":
    main()
