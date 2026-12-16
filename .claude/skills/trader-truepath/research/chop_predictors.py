"""Which pre-open measures predict a choppy / range-bound session? (Dec 16 2026, playbook planning)
Target (the session itself, 09:30-16:00 ET RTH):
  dayER  = |close - open| / sum |5-min close changes|   (intraday efficiency; low = choppy, back-and-forth)
  CHOPPY day = dayER in the bottom third (threshold fixed on 2012-21);  RANGE day = RTH high and low both inside the
  prior RTH range (an inside day) OR the session closes back inside the prior range after breaking it.
Predictors (prior session and earlier only): ADX14 (Wilder), CHOP14 (Dreiss Choppiness Index), ER20 (Kaufman),
  VIX prior close, ATR14/ATR100, Bollinger width 20 (percentile vs 250 days), NR7, prior dayER.
Report, per predictor, the CHOPPY-day rate in its low / middle / high third (thirds fixed on 2012-21), for 2018-21
and 2022-26 separately, and the rank correlation with dayER. Usage: python chop_predictors.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd


def sessions(path):
    d = pd.read_parquet(path)
    ts = pd.to_datetime(d.ts)
    m = ts.dt.hour * 60 + ts.dt.minute
    r = d[(m >= 570) & (m < 960)].copy()
    r["day"] = pd.to_datetime(ts[(m >= 570) & (m < 960)].dt.date)
    g = r.groupby("day")
    out = g.agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"), n=("close", "size"))
    out["path"] = g.close.apply(lambda s: s.diff().abs().sum())
    return out.query("n >= 70")


def feats(D, vix):
    o, h, l, c = D.o, D.h, D.l, D.c
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    up, dn = h.diff(), -l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0); ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    rma = lambda s, n=14: pd.Series(s, index=D.index).ewm(alpha=1 / n, adjust=False).mean()
    atr = rma(tr)
    pdi, ndi = 100 * rma(pdm) / atr, 100 * rma(ndm) / atr
    adx = rma(100 * (pdi - ndi).abs() / (pdi + ndi))
    chop = 100 * np.log10(tr.rolling(14).sum() / (h.rolling(14).max() - l.rolling(14).min())) / np.log10(14)
    er20 = (c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()
    rng = h - l
    atrr = rng.rolling(14).mean() / rng.rolling(100).mean()
    bbw = (4 * c.rolling(20).std() / c.rolling(20).mean())
    bbwp = bbw.rolling(250).rank(pct=True)
    nr7 = (rng <= rng.rolling(7).min()).astype(float)
    dayer = (c - o).abs() / D.path
    F = pd.DataFrame({"ADX14": adx, "CHOP14": chop, "ER20": er20, "ATR14/100": atrr, "BBwidth pct": bbwp, "NR7": nr7,
                      "prior dayER": dayer}).shift(1)
    F["VIX"] = vix.reindex(D.index).ffill().shift(1)
    inside = (h <= h.shift(1)) & (l >= l.shift(1))
    back = ((h > h.shift(1)) | (l < l.shift(1))) & (c <= h.shift(1)) & (c >= l.shift(1))
    return F, dayer, (inside | back)


def main():
    data = sys.argv[1]
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close
    for mk, f in (("NQ", "nq_5m.parquet"), ("ES", "es_5m.parquet")):
        D = sessions(os.path.join(data, f))
        F, der, rngday = feats(D, vix)
        cal = (D.index.year >= 2012) & (D.index.year <= 2021)
        thr = der[cal].quantile(1 / 3)
        chopday = der <= thr
        print(f"\n######## {mk}: CHOPPY day = dayER <= {thr:.3f} (bottom third, 2012-21) · base rate 2018-21 "
              f"{100*chopday[(D.index.year>=2018)&(D.index.year<=2021)].mean():.0f}%, 2022-26 {100*chopday[D.index.year>=2022].mean():.0f}% · "
              f"RANGE-day base rate 2018-26 {100*rngday[D.index.year>=2018].mean():.0f}%")
        print(f"  {'predictor':<13} {'rank corr with dayER (18-21 / 22-26)':<38} CHOPPY-day rate in low / mid / high third of the predictor")
        for col in F.columns:
            x = F[col]
            if col == "NR7":
                bins = x
            else:
                q1, q2 = x[cal].quantile([1 / 3, 2 / 3])
                bins = pd.Series(np.where(x <= q1, 0, np.where(x <= q2, 1, 2)), index=x.index).where(x.notna())
            line = []
            cors = []
            for a, b in ((2018, 2021), (2022, 2026)):
                m = (D.index.year >= a) & (D.index.year <= b) & x.notna()
                cors.append(x[m].corr(der[m], method="spearman"))
                if col == "NR7":
                    line.append(f"{a}-{str(b)[2:]}: no NR7 {100*chopday[m & (bins == 0)].mean():.0f}% · NR7 {100*chopday[m & (bins == 1)].mean():.0f}%")
                else:
                    line.append(f"{a}-{str(b)[2:]}: " + " / ".join(f"{100*chopday[m & (bins == k)].mean():.0f}%" for k in (0, 1, 2)))
            print(f"  {col:<13} {cors[0]:+.3f} / {cors[1]:+.3f}{'':<22} " + "   ".join(line))


if __name__ == "__main__":
    main()
