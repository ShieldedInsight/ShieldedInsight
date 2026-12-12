"""Finer grid for the ORB book + NQ overnight long on the 50K (searched with seed 7, confirmed with seed 99 at 5,000 runs,
2018-21 replay and an extra $1 per contract per trade)."""
import numpy as np
import pandas as pd
import prop_payout as P
from book_overnight import base, on, idx, m18, m22

acct = P.ACCTS["Tradeify 50K"]
rows = []
for w in (0.5, 0.75, 1.0):
    s = base + w * on
    b = list(s[m22])
    for R in (450, 500, 550, 600, 650, 700, 750):
        for hv in (False, True):
            m = P.sim(b, acct, R, hv, runs=2000)
            rows.append((w, R, hv, m))
cand = sorted([r for r in rows if r[3]["med"] <= 30], key=lambda r: (r[3]["pass_"], -r[3]["fail"]), reverse=True)[:6]
ntr = ((base != 0).astype(int) + (on != 0).astype(int))
for w, R, hv, _ in cand:
    s = base + w * on
    c = P.sim(list(s[m22]), acct, R, hv, runs=5000, seed=99)
    st = P.sim(list(s[m18]), acct, R, hv, runs=3000, seed=11)
    sc = (s - ntr * 1.0 * (R / 400.0))  # +$1/contract/trade approx at this risk
    tk = P.sim(list(sc[m22]), acct, R, hv, runs=3000, seed=13)
    print(f"ON weight {w:.2f} risk ${R} halve {'yes' if hv else 'no '}: pass {100*c['pass_']:.0f}% fail {100*c['fail']:.0f}% med {c['med']:.0f}d "
          f"paid {100*c['paid']:.0f}% E ${c['ev']:,.0f} | 2018-21 {100*st['pass_']:.0f}%/{100*st['fail']:.0f}% med {st['med']:.0f}d | +costs {100*tk['pass_']:.0f}%/{100*tk['fail']:.0f}% med {tk['med']:.0f}d")
