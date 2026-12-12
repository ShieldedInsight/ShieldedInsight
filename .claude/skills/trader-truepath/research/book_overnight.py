"""Does the NQ overnight long (ON-A, 18:00->09:30, chosen on 2018-21 in the ORB regime) improve the prop book?
Book = KL-ORB v2.0 tilt + NR4 (+ ON-A at weight w). Sharpe by period, then the 50K / 150K prop simulation."""
import os
import numpy as np
import pandas as pd
import pass_engine as E
import prop_payout as P

HERE = os.path.dirname(os.path.abspath(__file__))
M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
ON = pd.read_csv(os.path.join(HERE, "overnight_daily.csv"), index_col=0, parse_dates=True)
Fl = pd.read_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
idx = M.index.union(ON.index)
M, ON = M.reindex(idx).fillna(0.0), ON.reindex(idx).fillna(0.0)
room = Fl["room"].reindex(idx).fillna(False).astype(bool)
base = M["MNQ ORB v2.0"] * room.map({True: 1.25, False: 0.75}) + M["MNQ NR4 ORB"]
on = ON["MNQ ON-A"]
sh = lambda s: s.mean() / s.std() * np.sqrt(252)
m18, m22 = (idx.year >= 2018) & (idx.year <= 2021), idx.year >= 2022
print(f"corr(ON-A, ORB book) 2018-26: {np.corrcoef(on[idx.year>=2018], base[idx.year>=2018])[0,1]:+.2f}")
for w in (0.0, 0.25, 0.5, 0.75, 1.0):
    s = base + w * on
    print(f"  ORB book + {w:.2f} x ON-A: Sharpe 2018-21 {sh(s[m18]):.2f} · 2022-26 {sh(s[m22]):.2f} · net 2022-26 ${s[m22].sum():+,.0f}")
for an, acct in P.ACCTS.items():
    if "Lucid" in an:
        continue
    size = "150K" if "150K" in an else "50K"
    print(f"\n== {an}")
    for w in (0.0, 0.5):
        s = base + w * on
        b, a = list(s[m22]), list(s[m18])
        grid = [(R, hv, P.sim(b, acct, R, hv)) for R in P.RISK[size] for hv in (False, True)]
        fast = [g for g in grid if g[2]["med"] <= 30 and g[2]["pass_"] > 0.5]
        rob = [g for g in grid if g[2]["pass_"] > 0.5]
        for rule, g in (("FAST", max(fast, key=lambda g: (g[2]["pass_"], g[2]["ev"])) if fast else None),
                        ("ROBUST", max(rob, key=lambda g: (g[2]["pass_"] - g[2]["fail"], g[2]["ev"])) if rob else None)):
            if g is None:
                print(f"  w {w}: {rule} none"); continue
            R, hv, mm = g; st = P.sim(a, acct, R, hv, seed=11)
            print(f"  w {w:.1f} {rule:<6} ${R:>5} halve {'yes' if hv else 'no ':3} pass {100*mm['pass_']:3.0f}% fail {100*mm['fail']:3.0f}% med {mm['med']:3.0f}d paid {100*mm['paid']:3.0f}% E ${mm['ev']:,.0f} | stress {100*st['pass_']:.0f}%/{100*st['fail']:.0f}%")
