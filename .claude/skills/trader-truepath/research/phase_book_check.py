"""Out-of-sample check of the user's phase-playbook design (Dec 18 2026), before building it.
Rule fixed in advance: in each phase (VOLATILE / TRENDING / CHOPPY, thresholds fixed on 2012-21, known before the open),
trade a setup only if its 2018-21 PF in that phase is >= 1.15 with >= 30 trades. Chosen on 2018-21 ONLY, then tested
once on 2022-26 against the always-on book (ORB v2.0 + NR4 + overnight). $400 risk per setup, after costs.
Also reports the assignment that uses both periods (the one a TradingView backtest of 2018-26 would show, in-sample).
Usage: python phase_book_check.py <data15_dir>"""
import os, sys
import numpy as np, pandas as pd
from regime_study import daily_rth, regimes

HERE = os.path.dirname(os.path.abspath(__file__))


def pf(x):
    x = x[x != 0]
    l = -x[x < 0].sum()
    return (x[x > 0].sum() / l if l else np.nan), len(x)


def rep(x):
    eq = x.cumsum()
    return x.mean() / x.std() * np.sqrt(252), x.sum(), (eq - eq.cummax()).min()


def main():
    data = sys.argv[1]
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    ON = pd.read_csv(os.path.join(HERE, "overnight_daily.csv"), index_col=0, parse_dates=True)
    T = pd.read_csv(os.path.join(HERE, "tourney_trades.csv"), parse_dates=["day"])
    for mk in ("NQ", "ES"):
        R, _ = regimes(daily_rth(os.path.join(data, f"{mk.lower()}_5m.parquet")), vix)
        S = {}
        if mk == "NQ":
            for c in ("MNQ ORB v2.0", "MNQ NR4 ORB", "MNQ opening drive", "MNQ wide first bar", "MNQ Keltner", "MNQ Williams"):
                S[c] = M[c]
            S["MNQ overnight long"] = ON["MNQ ON-A"]
        for st, g in T[T.mkt == mk].groupby("strategy"):
            S[f"{'MNQ' if mk == 'NQ' else 'MES'} {st}"] = g.groupby("day").pnl.sum()
        idx = pd.DatetimeIndex(sorted(set().union(*[s.index for s in S.values()])))
        idx = idx[(idx.year >= 2018) & (idx.dayofweek < 5)]
        X = pd.DataFrame({k: v.reindex(idx).fillna(0.0) for k, v in S.items()})
        ph = R.reg.reindex(idx).fillna("CHOPPY")
        tr, te = idx.year <= 2021, idx.year >= 2022
        print(f"\n########## {mk}")
        for lab, sel_periods in (("chosen on 2018-21 only (honest)", [tr]), ("chosen on 2018-21 AND 2022-26 (in-sample)", [tr, te])):
            pick = {}
            for p in ("VOLATILE", "TRENDING", "CHOPPY"):
                pick[p] = [c for c in X if all((lambda r: r[0] >= 1.15 and r[1] >= 30)(pf(X[c][s & (ph == p)].values)) for s in sel_periods)]
            book = sum(X[c].where(ph == p, 0.0) for p in pick for c in pick[p]) if any(pick.values()) else pd.Series(0.0, index=idx)
            print(f"  Assignment {lab}:")
            for p in pick:
                print(f"    {p:<9} {', '.join(pick[p]) or 'stand aside'}")
            s, n, dd = rep(book[te])
            print(f"    -> 2022-26 phase book: Sharpe {s:.2f}, net ${n:+,.0f}, max DD ${dd:,.0f}")
        if mk == "NQ":
            base = X["MNQ ORB v2.0"] + X["MNQ NR4 ORB"] + X["MNQ overnight long"]
            s, n, dd = rep(base[te])
            print(f"  Always-on book (ORB v2.0 + NR4 + overnight) 2022-26: Sharpe {s:.2f}, net ${n:+,.0f}, max DD ${dd:,.0f}")
            s, n, dd = rep(base[tr])
            print(f"  Always-on book 2018-21: Sharpe {s:.2f}, net ${n:+,.0f}, max DD ${dd:,.0f}")


if __name__ == "__main__":
    main()
