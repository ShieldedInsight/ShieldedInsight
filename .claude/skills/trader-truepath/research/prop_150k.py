"""150K account test across drawdown sizes ($9K target; EOD trailing DD $4.5K / $5K / $6K / $7.5K), risk scaled up.
Requirements as prop_fit.py. Candidates' daily P&L from sharpe_books_daily.csv (all at $400 per component).
Fixed risk, halved when the cushion is below half the drawdown. Usage: python prop_150k.py"""
import os, sys, random, statistics
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "smc_day"))
import prop_fit as P  # noqa: E402
src = open(os.path.join(HERE, "prop_fit3.py")).read(); exec(src[src.index("def mc("):src.index("data = sys.argv[1]")])

M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
cands = {"ORB v2.0": M["MNQ ORB v2.0"], "v2.0 + NR4 ORB": M["MNQ ORB v2.0"] + M["MNQ NR4 ORB"], "Williams breakout": M["MNQ Williams"],
         "8-edge book (equal)": M["book equal weight"] / 8, "8-edge book (max-Sharpe)": M["book max-Sharpe (2018-21)"] / 8}
# slippage proxy: 1 extra tick per side on ~3 MNQ contracts per $400 trade-day (= $3 per active component-day)
slipcost = {"ORB v2.0": 3.0, "v2.0 + NR4 ORB": 3.0, "Williams breakout": 3.0, "8-edge book (equal)": 3.0, "8-edge book (max-Sharpe)": 3.0}
RISKS = (400, 600, 800, 1000, 1200, 1500, 1800, 2200, 2600, 3000)
fits = []
for dd in (4500, 5000, 6000, 7500):
    acct = dict(target=9000, dd=dd, win=250, cap=150)
    print(f"\n==== 150K · $9,000 target · ${dd:,} EOD trailing drawdown (target / DD = {9000 / dd:.2f}) ====")
    for lab, s in cands.items():
        b = list(s[s.index.year >= 2022]); a = list(s[s.index.year <= 2021])
        bs = [x - slipcost[lab] if x != 0 else 0.0 for x in b]
        row = []
        for R in RISKS:
            m = mc(b, acct, R, dd / 2)
            row.append((R, m))
            okb = (m["med"] <= 30 or m["medpay"] <= 30) and m["pass_"] >= 0.60 and m["fail"] <= 0.40 and m["ev"] > 0
            if not okb:
                continue
            sa = mc(a, acct, R, dd / 2, seed=11); sb = mc(bs, acct, R, dd / 2, seed=13)
            ok = sa["pass_"] >= 0.5 and sa["med"] <= 40 and sb["pass_"] >= 0.5 and sb["med"] <= 40
            print(f"  {lab:<26} ${R:>5}: base {P.fmt(m)}\n  {'':<34}2018-21 {P.fmt(sa)}\n  {'':<34}+1 tick {P.fmt(sb)}  -> {'FIT' if ok else 'fails stress'}")
            if ok: fits.append((dd, lab, R, m, sa, sb))
        print(f"  {lab:<26} grid (pass/fail/median d): " + " · ".join(f"${R}: {100*m['pass_']:.0f}/{100*m['fail']:.0f}/{m['med']:.0f}" for R, m in row))
print("\nRESULT · configurations meeting every requirement:")
print("  none" if not fits else "")
for dd, lab, R, m, sa, sb in sorted(fits, key=lambda f: (f[0], f[3]["med"])):
    print(f"  DD ${dd:,} · {lab} · ${R} risk · base {P.fmt(m)}\n     2018-21 {P.fmt(sa)} · +1 tick {P.fmt(sb)}")
