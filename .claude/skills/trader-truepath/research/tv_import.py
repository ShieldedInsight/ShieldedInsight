"""Analyse TradingView "List of trades" CSV exports (Strategy Tester -> Export) against the MNQ book.
Pre-registered pass rule for a new leg (Dec 13 2026):
  PF >= 1.20 in 2018-21 AND 2022-26 (TradingView costs as set in Properties), >= 100 trades in each period,
  daily correlation with the MNQ ORB book <= 0.30, and the book's Sharpe rises when the leg is added.
Usage: python tv_import.py <export1.csv> [export2.csv ...]
Each export becomes one leg named after its file. Export every leg at Risk per trade = $400 (the same base as the MNQ
legs) so the simulation can scale all legs together. Prints per-leg stats, correlations, the book with each passing leg,
and a Tradeify 150K simulation (official rules, see prop_pack/FIRM_RULES_OFFICIAL.md) for the best combination."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def read_tv(path):
    """Return a daily P&L Series (exit date -> net profit $) from a TradingView trade list export."""
    df = pd.read_csv(path)
    cols = {c.lower().strip(): c for c in df.columns}
    tcol = next((cols[c] for c in cols if c.startswith("type")), None)
    dcol = next((cols[c] for c in cols if "date" in c), None)
    pcol = next((cols[c] for c in cols if c.startswith("net p&l") or c.startswith("profit")), None)
    if not (tcol and dcol and pcol):
        raise SystemExit(f"{path}: could not find Type / Date / Profit columns in {list(df.columns)}")
    ex = df[df[tcol].astype(str).str.lower().str.startswith("exit")].copy()
    ex["d"] = pd.to_datetime(ex[dcol]).dt.normalize()
    ex["p"] = pd.to_numeric(ex[pcol].astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")
    return ex.groupby("d")["p"].sum()


def stats(s):
    t = s[s != 0]
    g, l = t[t > 0].sum(), -t[t < 0].sum()
    eq = s.cumsum()
    dd = (eq - eq.cummax()).min()
    return dict(n=len(t), pf=g / l if l else np.nan, net=s.sum(), dd=dd,
                sh=s.mean() / s.std() * np.sqrt(252) if s.std() > 0 else np.nan)


def main():
    from open_sizing import legs, PLANS, boot_index, sim
    L = legs()
    book = L.v2t + 0.5 * L.nr4 + 0.5 * L.on                 # MNQ book as tested
    new = {os.path.splitext(os.path.basename(p))[0]: read_tv(p) for p in sys.argv[1:]}
    idx = L.index
    passing = []
    for k, s in new.items():
        s = s.reindex(idx).fillna(0.0)
        a, b = s[idx.year <= 2021], s[idx.year >= 2022]
        sa, sb = stats(a), stats(b)
        c = np.corrcoef(s[idx.year >= 2018], book[idx.year >= 2018])[0, 1]
        ok = sa["pf"] >= 1.2 and sb["pf"] >= 1.2 and sa["n"] >= 100 and sb["n"] >= 100 and c <= 0.30
        print(f"{k:<28} 2018-21: n {sa['n']} PF {sa['pf']:.2f} net ${sa['net']:+,.0f} | 2022-26: n {sb['n']} PF {sb['pf']:.2f} net ${sb['net']:+,.0f}"
              f" | corr with MNQ book {c:+.2f} -> {'PASS' if ok else 'fail'}")
        if ok:
            passing.append((k, s))
    if not passing:
        print("\nNo leg passed the pre-registered rule; the MNQ book stays as is.")
        return
    comb = book.copy()
    for k, s in passing:
        comb = comb + s
        print(f"Book Sharpe 2018-21 / 2022-26: before {stats(book[idx.year<=2021])['sh']:.2f} / {stats(book[idx.year>=2022])['sh']:.2f}"
              f" -> with {k}: {stats(comb[idx.year<=2021])['sh']:.2f} / {stats(comb[idx.year>=2022])['sh']:.2f}")
    bvals = comb[idx.year >= 2022].values
    avals = comb[idx.year <= 2021].values
    for pn in ("Growth 150K (DLL $3,750, no consistency)", "Select 150K, consistency 50%"):
        plan = PLANS[pn]
        best = None
        for R in (600, 900, 1200, 1500, 1800, 2200):
            for hk in (None, 0.5):
                p, f, m = sim(bvals[boot_index(len(bvals), 2000, 200, 7)], plan, R, hk)
                if best is None or p - f > best[1] - best[2]:
                    best = ((R, hk), p, f, m)
        (R, hk), p, f, m = best
        ps, fs, ms = sim(avals[boot_index(len(avals), 2000, 200, 11)], plan, R, hk)
        print(f"Tradeify {pn}: risk ${R} per leg ($400 base scaled), halve {hk or 'off'} -> 2022-26 pass {100*p:.0f}% fail {100*f:.0f}% med {m:.0f}d"
              f" | 2018-21 pass {100*ps:.0f}% fail {100*fs:.0f}%")


if __name__ == "__main__":
    main()
