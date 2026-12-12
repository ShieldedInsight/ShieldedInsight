"""One follow-up test (fixed before running): instead of skipping v2.0 days without room, size them down.
Room >= 1R days x1.25, blocked days x0.75 (about the same total risk). Justified on 2018-21 (room PF 1.36 vs blocked 1.21).
Plus the NR4 ORB unchanged. Same prop simulation as level_prop.py."""
import pandas as pd
import level_prop as L
import prop_payout as P
import os

M = pd.read_csv(os.path.join(L.HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
F = pd.read_csv(os.path.join(L.HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
room = F["room"].reindex(M.index).fillna(False).astype(bool)
v2, nr4 = M["MNQ ORB v2.0"], M["MNQ NR4 ORB"]
tilt = v2 * room.map({True: 1.25, False: 0.75})
S = {"KEY-LEVEL TILT v2.0": tilt, "KEY-LEVEL TILT v2.0 + NR4": tilt + nr4, "ORB v2.0 + NR4 (reference)": v2 + nr4}
for k, s in S.items():
    print(f"\n  {k}")
    for lab, a, b in (("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
        print(f"    {lab}: {L.stats(s, a, b)}")
for an in ("Tradeify 50K", "Lucid 150K"):
    acct = P.ACCTS[an]; size = "150K" if "150K" in an else "50K"
    print(f"\n== {an}")
    for lab, s in S.items():
        b = list(s[s.index.year >= 2022]); a = list(s[(s.index.year >= 2018) & (s.index.year <= 2021)])
        grid = [(R, hv, P.sim(b, acct, R, hv)) for R in P.RISK[size] for hv in (False, True)]
        fast = [g for g in grid if g[2]["med"] <= 30 and g[2]["pass_"] > 0.5]
        rob = [g for g in grid if g[2]["pass_"] > 0.5]
        for rule, g in (("FAST", max(fast, key=lambda g: (g[2]["pass_"], g[2]["ev"])) if fast else None),
                        ("ROBUST", max(rob, key=lambda g: (g[2]["pass_"] - g[2]["fail"], g[2]["ev"])) if rob else None)):
            if g is None: continue
            R, hv, m = g; st = P.sim(a, acct, R, hv, seed=11)
            print(f"  {lab:<28} {rule:<7} ${R:>5} halve {'yes' if hv else 'no ':3} pass {100*m['pass_']:3.0f}% fail {100*m['fail']:3.0f}% med {m['med']:4.0f}d paid {100*m['paid']:3.0f}% E ${m['ev']:,.0f} | stress {100*st['pass_']:.0f}%/{100*st['fail']:.0f}%")
