"""Search for a Sharpe > 2 day-trading book by combining the qualified edges (pre-registered Dec 12 2026).
Components (daily P&L at $400 risk, after costs): MNQ ORB v2.0, NR4 ORB, Williams, Keltner, opening drive, wide first
15-min bar, inside day + NR4; MES inside day + NR4. Weights fitted on 2018-21 only: equal, inverse-vol, max-Sharpe
(long-only, each <= 35%). Judged on 2022-26 Sharpe (target >= 2.0), then the prop requirements of prop_fit.py.
Usage: python sharpe_search.py <data15_dir>"""
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import prop_fit as P  # noqa: E402
import tourney2 as T2  # noqa: E402

src = open(os.path.join(HERE, "prop_fit3.py")).read()
exec(src[src.index("def mc("):src.index("data = sys.argv[1]")])   # hybrid-sizing Monte Carlo (mc)


def sharpe(x):
    x = np.asarray(x, float)
    return x.mean() / x.std() * math.sqrt(252) if x.std() else float("nan")


def maxdd(x):
    eq = np.cumsum(x)
    return (eq - np.maximum.accumulate(eq)).min()


def main():
    data = sys.argv[1]
    orb = pd.read_csv(os.path.join(HERE, "orb_variants_daily.csv"), parse_dates=["day"]).set_index("day")["C"]
    orb.index = [d.date() for d in orb.index]
    cal = [d for d in orb.index if d.year >= 2018]
    comp = {"MNQ ORB v2.0": [orb[d] for d in cal]}
    strat_nq = {"MNQ NR4 ORB": P.OLD["NR4 + 30-min ORB (2R)"], "MNQ Williams": P.OLD["Williams breakout (k 0.4)"],
                "MNQ Keltner": P.OLD["Keltner breakout (2.5 ATR)"], "MNQ opening drive": P.n2_drive,
                "MNQ wide first bar": P.n4_widebar, "MNQ inside day + NR4": P.n3_idnr4}
    for mk, strats in (("NQ", strat_nq), ("ES", {"MES inside day + NR4": P.n3_idnr4})):
        B, days, ctx, sp = T2.build(data, mk)
        for lab, fn in strats.items():
            rows = [r for D in days if D.full for r in [fn(B, D, sp, ctx)] if r]
            comp[lab] = P.daily_at(rows, sp, 400, 150, cal)
            comp[lab + " ·slip"] = P.daily_at(rows, sp, 400, 150, cal, 1)
    M = pd.DataFrame({k: v for k, v in comp.items() if "·slip" not in k}, index=cal)
    Mslip = pd.DataFrame({k.replace(" ·slip", ""): v for k, v in comp.items() if "·slip" in k}, index=cal)
    Mslip["MNQ ORB v2.0"] = [x - (3.0 if x != 0 else 0.0) for x in M["MNQ ORB v2.0"]]
    Mslip = Mslip[M.columns]
    A = M[[d.year <= 2021 for d in M.index]]
    Bk = M[[d.year >= 2022 for d in M.index]]
    print("Components (daily P&L at $400 risk, after costs):")
    for c in M.columns:
        print(f"  {c:<24} Sharpe 2018-21 {sharpe(A[c]):5.2f} · 2022-26 {sharpe(Bk[c]):5.2f} · net 2018-26 ${M[c].sum():+9,.0f} · maxDD ${maxdd(M[c]):+8,.0f}")
    print("\nDaily correlation, 2018-21:")
    print("  " + A.corr().round(2).to_string().replace("\n", "\n  "))
    # weights from 2018-21 only
    k = len(M.columns)
    w_eq = np.ones(k) / k
    vol = A.std().to_numpy()
    w_iv = (1 / vol) / (1 / vol).sum()
    mu, cov = A.mean().to_numpy(), A.cov().to_numpy()
    rng = np.random.default_rng(0)
    best, w_ms = -9, None
    for _ in range(60000):                                  # long-only random search, each weight <= 35%
        w = rng.dirichlet(np.ones(k) * 0.7)
        if w.max() > 0.35:
            continue
        s = (w @ mu) / math.sqrt(w @ cov @ w)
        if s > best:
            best, w_ms = s, w
    books = {"equal weight": w_eq, "inverse volatility": w_iv, "max-Sharpe (2018-21)": w_ms}
    print("\nPortfolios (weights fitted on 2018-21; scaled so the average component risk is $400 x weight x components):")
    results = {}
    for lab, w in books.items():
        w = w * k                                           # keep the scale comparable: weights sum to the number of components
        p = M.to_numpy() @ w
        ps = Mslip.to_numpy() @ w
        pa, pb = p[:len(A)], p[len(A):]
        results[lab] = (p, ps, w)
        print(f"  {lab:<22} Sharpe 2018-21 {sharpe(pa):5.2f} · 2022-26 {sharpe(pb):5.2f} · net 2018-26 ${p.sum():+10,.0f} · "
              f"maxDD ${maxdd(p):+9,.0f} · net/DD {p.sum() / -maxdd(p):5.1f} · years positive "
              f"{sum(pd.Series(p, index=M.index).groupby([d.year for d in M.index]).sum() > 0)}/9")
        print("      weights: " + " · ".join(f"{c.replace('MNQ ', '').replace('MES ', 'ES ')} {x / k:.0%}" for c, x in zip(M.columns, w)))
    print("\nProp requirements (Tradeify 50K / 150K; risk scale multiplies every component; halve below cushion threshold):")
    fits = []
    for lab, (p, ps, w) in results.items():
        pool_b = list(p[len(A):])
        pool_a = list(p[:len(A)])
        pool_s = list(ps[len(A):])
        if sharpe(pool_b) < 1.5:
            print(f"  {lab}: 2022-26 Sharpe {sharpe(pool_b):.2f} -> skipped")
            continue
        for an, acct in P.ACCTS.items():
            line = []
            for scale in (0.25, 0.35, 0.5, 0.65, 0.8, 1.0, 1.3, 1.6, 2.0):
                for thr_k in (0.5, 0.6):
                    thr = thr_k * acct["dd"]
                    # mc() scales by risk / 400, so pass R = 400 * scale
                    m = mc(pool_b, acct, 400 * scale, thr)
                    ok_b = (m["med"] <= 30 or m["medpay"] <= 30) and m["pass_"] >= 0.6 and m["fail"] <= 0.4 and m["ev"] > 0
                    line.append((scale, thr, m))
                    if not ok_b:
                        continue
                    sa = mc(pool_a, acct, 400 * scale, thr, seed=11)
                    sb = mc(pool_s, acct, 400 * scale, thr, seed=13)
                    ok = sa["pass_"] >= 0.5 and sa["med"] <= 40 and sb["pass_"] >= 0.5 and sb["med"] <= 40
                    print(f"  {an} {lab} scale {scale} halve<${thr:,.0f}: base {P.fmt(m)}\n      2018-21 {P.fmt(sa)}\n      +1 tick {P.fmt(sb)} -> {'FIT' if ok else 'fails stress'}")
                    if ok:
                        fits.append((an, lab, scale, thr, m, sa, sb))
            near = sorted(line, key=lambda r: (r[2]["med"] > 30, -(r[2]["pass_"] - r[2]["fail"])))[:3]
            print(f"  {an} {lab:<22} closest: " + " | ".join(f"x{r[0]} halve<${r[1]:,.0f}: {100 * r[2]['pass_']:.0f}%/{100 * r[2]['fail']:.0f}%/{r[2]['med']:.0f}d EV ${r[2]['ev']:+,.0f}" for r in near))
    print("\nRESULT:")
    print("  none" if not fits else "")
    for f in sorted(fits, key=lambda x: (x[4]["med"], -x[4]["pass_"])):
        print(f"  {f[0]} {f[1]} scale {f[2]} halve<${f[3]:,.0f} · base {P.fmt(f[4])}\n     2018-21 {P.fmt(f[5])} · +1 tick {P.fmt(f[6])}")
    M.assign(**{f"book {k}": v[0] for k, v in results.items()}).to_csv(os.path.join(HERE, "sharpe_books_daily.csv"))


if __name__ == "__main__":
    main()
