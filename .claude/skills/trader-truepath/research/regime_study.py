"""Do our strategies behave differently by market regime, known before the open? (Dec 16 2026, playbook planning)
Regime inputs (all from data up to the PRIOR session):
  ER20   Kaufman efficiency ratio of RTH closes over 20 sessions = |C[t-1]-C[t-21]| / sum |dC|  (high = trending)
  VIX    prior close;  ATRr = ATR14 / ATR100 of the RTH range (high = volatility expanding)
Regime (thresholds fixed on 2012-21 data, never refit):
  VOLATILE  VIX >= its 2012-21 70th percentile OR ATRr >= its 70th percentile
  TRENDING  otherwise, ER20 >= its 2012-21 median
  CHOPPY    otherwise
Each strategy's daily P&L ($400 risk, costs in) is split by regime; an effect counts only if it holds in BOTH 2018-21
and 2022-26. Usage: python regime_study.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def daily_rth(path):
    d = pd.read_parquet(path)
    ts = pd.to_datetime(d.ts)
    m = ts.dt.hour * 60 + ts.dt.minute
    r = d[(m >= 570) & (m < 960)].copy()
    r["day"] = pd.to_datetime(ts[(m >= 570) & (m < 960)].dt.date)
    return r.groupby("day").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"), n=("close", "size")).query("n >= 70")


def regimes(D, vix):
    c = D.c
    er = (c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()
    rng = D.h - D.l
    atrr = rng.rolling(14).mean() / rng.rolling(100).mean()
    f = pd.DataFrame({"er": er, "atrr": atrr}).shift(1)           # known before today's open
    v = vix.reindex(D.index).ffill().shift(1)
    f["vix"] = v
    cal = f[(f.index.year >= 2012) & (f.index.year <= 2021)]
    tv, ta, te = cal.vix.quantile(0.70), cal.atrr.quantile(0.70), cal.er.median()
    reg = np.where((f.vix >= tv) | (f.atrr >= ta), "VOLATILE", np.where(f.er >= te, "TRENDING", "CHOPPY"))
    f["reg"] = reg
    f.loc[f[["er", "atrr", "vix"]].isna().any(axis=1), "reg"] = None
    return f, dict(vix70=round(tv, 2), atrr70=round(ta, 3), er_median=round(te, 3))


def pf(x):
    x = x[x != 0]
    g, l = x[x > 0].sum(), -x[x < 0].sum()
    return (g / l if l else np.nan), len(x), x.mean() if len(x) else np.nan


def main():
    data = sys.argv[1]
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close
    R = {}
    for mk, f in (("NQ", "nq_5m.parquet"), ("ES", "es_5m.parquet")):
        R[mk], th = regimes(daily_rth(os.path.join(data, f)), vix)
        share = R[mk].reg[R[mk].index.year >= 2018].value_counts(normalize=True).round(2).to_dict()
        print(f"{mk} thresholds (2012-21): {th} · share of days 2018-26: {share}")
    S = {}
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    for c in ("MNQ ORB v2.0", "MNQ NR4 ORB", "MNQ Williams", "MNQ Keltner", "MNQ opening drive", "MNQ wide first bar"):
        S[c] = ("NQ", M[c])
    ON = pd.read_csv(os.path.join(HERE, "overnight_daily.csv"), index_col=0, parse_dates=True)
    S["MNQ overnight long"] = ("NQ", ON["MNQ ON-A"])
    T = pd.read_csv(os.path.join(HERE, "tourney_trades.csv"), parse_dates=["day"])
    for (mk, st), g in T.groupby(["mkt", "strategy"]):
        S[f"{'MNQ' if mk == 'NQ' else 'MES'} {st}"] = (mk, g.groupby("day").pnl.sum())
    rows = []
    for name, (mk, s) in S.items():
        reg = R[mk].reg
        for per, a, b in (("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
            x = s[(s.index.year >= a) & (s.index.year <= b)]
            for rg in ("TRENDING", "CHOPPY", "VOLATILE"):
                d = reg[reg == rg].index
                p, n, mean = pf(x[x.index.isin(d)])
                rows.append(dict(strategy=name, period=per, regime=rg, pf=p, n=n, avg=mean))
    df = pd.DataFrame(rows)
    pv = df.pivot_table(index="strategy", columns=["regime", "period"], values="pf")
    nn = df.pivot_table(index="strategy", columns=["regime", "period"], values="n")
    pd.set_option("display.width", 250)
    print("\nProfit factor by regime (thresholds fixed on 2012-21; regime known before the open):")
    print(pv.round(2).to_string())
    print("\nTrades by regime:")
    print(nn.astype("Int64").to_string())
    print("\nConsistent regime edges (PF >= 1.15 in BOTH periods, >= 40 trades each):")
    for name in pv.index:
        for rg in ("TRENDING", "CHOPPY", "VOLATILE"):
            a, b = pv.loc[name, (rg, "2018-21")], pv.loc[name, (rg, "2022-26")]
            na, nb = nn.loc[name, (rg, "2018-21")], nn.loc[name, (rg, "2022-26")]
            if a >= 1.15 and b >= 1.15 and na >= 40 and nb >= 40:
                print(f"  {name:<40} {rg:<9} PF {a:.2f} / {b:.2f}  (n {na} / {nb})")
    df.to_csv(os.path.join(HERE, "regime_study_table.csv"), index=False)


if __name__ == "__main__":
    main()
