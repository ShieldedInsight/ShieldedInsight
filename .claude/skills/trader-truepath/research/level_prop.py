"""Key-Level ORB for prop accounts: ORB v2.0 traded only when the nearest key level ahead (PD RTH / ON / PW high-low)
is >= 1R away (L1, chosen on 2018-21 in level_orb.py). Compared with plain v2.0 and with the NR4 combo, then run through
the Tradeify / Lucid 50K and 150K payout simulation (EOD DD, no consistency) with the fast and robust rules.
Usage: python level_prop.py"""
import json
import os

import numpy as np
import pandas as pd

import prop_payout as P

HERE = os.path.dirname(os.path.abspath(__file__))


def stats(s, a, b):
    x = s[(s.index.year >= a) & (s.index.year <= b)]
    t = x[x != 0]
    g, l = t[t > 0].sum(), -t[t < 0].sum()
    eq = x.cumsum()
    dd = (eq - eq.cummax()).min()
    sh = x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else float("nan")
    return f"n {len(t):4d}  PF {g / l if l else float('nan'):.2f}  net ${x.sum():+8,.0f}  DD ${dd:+7,.0f}  net/DD {x.sum() / -dd if dd < 0 else float('nan'):4.1f}  Sharpe {sh:.2f}"


def main():
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    F = pd.read_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
    room = F["room"].reindex(M.index).fillna(False).astype(bool)
    v2, nr4 = M["MNQ ORB v2.0"], M["MNQ NR4 ORB"]
    S = {
        "ORB v2.0 (reference)": v2,
        "KEY-LEVEL ORB v2.0 (room >= 1R)": v2.where(room, 0.0),
        "ORB v2.0 + NR4 (reference)": v2 + nr4,
        "KEY-LEVEL ORB v2.0 + NR4": v2.where(room, 0.0) + nr4,
        "(info) v2.0 trades blocked by levels": v2.where(~room, 0.0),
    }
    print("MNQ, $400 base risk ($600 displacement days), after costs, daily P&L")
    for k, s in S.items():
        print(f"\n  {k}")
        for lab, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
            print(f"    {lab}: {stats(s, a, b)}")
    out = []
    keep = {k: v for k, v in S.items() if not k.startswith("(info)")}
    for an, acct in P.ACCTS.items():
        size = "150K" if "150K" in an else "50K"
        print(f"\n==================== {an}: ${acct['target']:,} target · ${acct['dd']:,} EOD DD · cap ${acct['cap']:,} ====================")
        print(f"  {'strategy':<34} {'rule':<7} {'risk':>6} {'halve':>6} {'pass':>5} {'fail':>5} {'med d':>6} {'paid':>5} {'E[payout]':>10} | 2018-21 stress pass/fail/E")
        for lab, s in keep.items():
            b, a = list(s[s.index.year >= 2022]), list(s[s.index.year <= 2021][s[s.index.year <= 2021].index.year >= 2018])
            grid = [(R, hv, P.sim(b, acct, R, hv)) for R in P.RISK[size] for hv in (False, True)]
            fast = [g for g in grid if g[2]["med"] <= 30 and g[2]["pass_"] > 0.5]
            fast = max(fast, key=lambda g: (g[2]["pass_"], g[2]["ev"])) if fast else None
            rob = [g for g in grid if g[2]["pass_"] > 0.5]
            rob = max(rob, key=lambda g: (g[2]["pass_"] - g[2]["fail"], g[2]["ev"])) if rob else None
            if not (fast or rob):
                best = max(grid, key=lambda g: g[2]["pass_"])
                R, hv, m = best
                print(f"  {lab:<34} {'(best)':<7} ${R:>5} {'yes' if hv else 'no':>6} {100*m['pass_']:4.0f}% {100*m['fail']:4.0f}% {m['med']:6.0f} {100*m['paid']:4.0f}% ${m['ev']:>9,.0f} | no config passes >50%")
            for rule, g in (("FAST", fast), ("ROBUST", rob)):
                if g is None:
                    continue
                R, hv, m = g
                st = P.sim(a, acct, R, hv, seed=11)
                print(f"  {lab:<34} {rule:<7} ${R:>5} {'yes' if hv else 'no':>6} {100*m['pass_']:4.0f}% {100*m['fail']:4.0f}% {m['med']:6.0f} "
                      f"{100*m['paid']:4.0f}% ${m['ev']:>9,.0f} | {100*st['pass_']:.0f}% / {100*st['fail']:.0f}% / ${st['ev']:,.0f}")
                out.append(dict(account=an, strategy=lab, rule=rule, risk=R, halve=hv, **{k: round(v, 3) for k, v in m.items()},
                                stress_pass=round(st["pass_"], 3), stress_fail=round(st["fail"], 3), stress_ev=round(st["ev"], 0)))
    with open(os.path.join(HERE, "level_prop_results.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
