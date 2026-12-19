"""T5 (Dec 19 2026): does a topological turbulence index add anything to our book? Pre-registered before running.

Index (Gidea & Katz 2018, Physica A 491): daily log returns of S&P 500, NASDAQ Composite, DJIA, Russell 2000 (Yahoo);
each day a point in R^4; sliding window w = 50 days; Vietoris-Rips H1 persistence (ripser); L1 norm of the persistence
landscape = sum over H1 points of (death - birth)^2 / 4 (the layers of a landscape sum to the sum of its tent functions).
The value for day t uses returns through t-1 (known before the open).

Questions and pass rules (book = walk-forward phase playbooks, daily P&L, account rules off; periods 2012-17 / 2018-21 /
2022-26):
  Q1 Redundancy: Spearman correlation of the TDA norm with prior VIX close and with NQ ATR14/ATR100.
  Q2 Crash filter: skip the day when the TDA norm is in the top 20% of its own trailing 252 days. Compared with the same
     filter built from VIX (Jansen rule: a new regime method must beat the plain VIX rule). PASS if the TDA filter
     improves Sharpe in all three periods AND beats the VIX filter in at least two.
  Q3 Phase information: book P&L per day by TDA tercile (cut points fixed on 2012-21), within VOLATILE days only.
     PASS if the same tercile is best in both 2018-21 and 2022-26 by a margin over 2 standard errors.
Usage: python tda_test.py <data15_dir> <yahoo_json_dir>"""
import json
import os
import sys

import numpy as np
import pandas as pd
from ripser import ripser
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
PER = (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026))


def yahoo(path):
    r = json.load(open(path))["chart"]["result"][0]
    ts = pd.to_datetime(r["timestamp"], unit="s").normalize()
    c = r["indicators"]["adjclose"][0]["adjclose"] if "adjclose" in r["indicators"] else r["indicators"]["quote"][0]["close"]
    return pd.Series(c, index=ts).dropna()


def tda_norm(R, w=50):
    out = {}
    X = R.values
    for i in range(w, len(R) + 1):
        pts = X[i - w:i]
        dg = ripser(pts, maxdim=1)["dgms"][1]
        out[R.index[i - 1]] = float(((dg[:, 1] - dg[:, 0]) ** 2).sum() / 4.0) if len(dg) else 0.0
    return pd.Series(out)


def sharpe(x):
    return x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else np.nan


def pf(x):
    l = -x[x < 0].sum()
    return x[x > 0].sum() / l if l else np.nan


def main():
    data, ydir = sys.argv[1], sys.argv[2]
    cl = pd.concat({k: yahoo(os.path.join(ydir, f"%5E{k}.json")) for k in ("GSPC", "IXIC", "DJI", "RUT")}, axis=1).dropna()
    R = np.log(cl).diff().dropna()
    norm_ = tda_norm(R)
    tda = norm_.shift(1)                                    # known before the open of day t
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close.shift(1)
    from regime_study import daily_rth, regimes
    reg, _ = regimes(daily_rth(os.path.join(data, "nq_5m.parquet")), vix.shift(-1))
    book = pd.read_csv(os.path.join(HERE, "wf_daily_phases_default.csv"), index_col=0, parse_dates=True).iloc[:, 0]
    book = book[book.index.day_of_week < 5]
    df = pd.DataFrame({"pnl": book}).join(tda.rename("tda")).join(vix.rename("vix")).join(reg[["atrr", "reg"]])
    df = df.dropna(subset=["tda", "vix"])
    print(f"TDA index: {len(norm_)} days ({norm_.index.min().date()} to {norm_.index.max().date()}); book days matched: {len(df)}")

    print("\nQ1 Redundancy (Spearman rho, by period):")
    for lab, a, b in PER:
        s = df[(df.index.year >= a) & (df.index.year <= b)]
        print(f"  {lab}: TDA vs VIX {spearmanr(s.tda, s.vix)[0]:+.2f} | TDA vs ATR14/100 {spearmanr(s.tda, s.atrr, nan_policy='omit')[0]:+.2f}")

    print("\nQ2 Crash filter: skip days in the top 20% of the trailing-252-day distribution (known before the open)")
    pct = lambda s: s.rolling(252).apply(lambda w: (w[-1] >= w).mean(), raw=True)
    df["tda_hi"] = pct(df.tda) > 0.80
    df["vix_hi"] = pct(df.vix) > 0.80
    res = {}
    for lab, a, b in PER:
        s = df[(df.index.year >= a) & (df.index.year <= b)]
        base, ft, fv = s.pnl, s.pnl.where(~s.tda_hi, 0.0), s.pnl.where(~s.vix_hi, 0.0)
        res[lab] = (sharpe(base), sharpe(ft), sharpe(fv))
        dd = lambda x: (x.cumsum() - x.cumsum().cummax()).min()
        print(f"  {lab}: book Sharpe {sharpe(base):.2f} PF {pf(base):.2f} DD ${dd(base):,.0f} | TDA filter Sharpe {sharpe(ft):.2f} "
              f"PF {pf(ft):.2f} DD ${dd(ft):,.0f} (skips {100*s.tda_hi.mean():.0f}%) | VIX filter Sharpe {sharpe(fv):.2f} PF {pf(fv):.2f} "
              f"DD ${dd(fv):,.0f} (skips {100*s.vix_hi.mean():.0f}%) | P&L on skipped TDA days ${s.pnl[s.tda_hi].sum():+,.0f}")
    improve = all(v[1] > v[0] for v in res.values())
    beats = sum(v[1] > v[2] for v in res.values())
    print(f"  Q2 verdict: {'PASS' if improve and beats >= 2 else 'FAIL'} (improves all periods: {improve}; beats VIX filter in {beats}/3)")

    print("\nQ3 VOLATILE days: book P&L per day by TDA tercile (cut points fixed on 2012-21)")
    cal = df[(df.index.year <= 2021)].tda
    q1, q2 = cal.quantile([1 / 3, 2 / 3])
    df["ter"] = np.where(df.tda <= q1, "low", np.where(df.tda <= q2, "mid", "high"))
    best = []
    for lab, a, b in PER:
        s = df[(df.index.year >= a) & (df.index.year <= b) & (df.reg == "VOLATILE")]
        parts = []
        m = {}
        for t in ("low", "mid", "high"):
            x = s.pnl[s.ter == t]
            m[t] = (x.mean(), x.std() / np.sqrt(max(1, len(x))))
            parts.append(f"{t} ${x.mean():+6.1f} ± {m[t][1]:.1f} (n {len(x)}, Sharpe {sharpe(x):.2f})")
        print(f"  {lab}: " + " | ".join(parts))
        bt = max(m, key=lambda k: m[k][0])
        others = [m[k] for k in m if k != bt]
        best.append((bt, all(m[bt][0] - o[0] > 2 * np.hypot(m[bt][1], o[1]) for o in others)))
    ok = best[1][0] == best[2][0] and best[1][1] and best[2][1]
    print(f"  Q3 verdict: {'PASS' if ok else 'FAIL'} (best tercile 2018-21: {best[1][0]}, 2022-26: {best[2][0]}; clear margin: {best[1][1]}, {best[2][1]})")
    norm_.to_csv(os.path.join(HERE, "tda_norm_daily.csv"), header=["tda_l1"])


if __name__ == "__main__":
    main()
