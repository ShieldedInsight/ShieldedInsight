"""ML for the MNQ ORB (Dec 4 2026), built properly and fixed before running.

1  ORB FILTER  logistic regression (C 0.5, standardised) predicts "today's ORB trade wins" from features known at 10:00,
   SIDE-ADJUSTED (directional features x the opening-candle side, so "with the trade" is always positive).
   Keep a FIXED share of days: trade only if p >= the 40th percentile of the model's own training predictions
   (keeps ~60%; 50% and 70% shown as a declared sensitivity check).
2  RANGE TARGET  linear regression predicts log(10:00-15:55 high-low / 14-day ATR); P = predicted range in points.
   Normal (not wide) days only, wide days keep the capped 1.5x rule:
     two-mode  target 3R if P >= 2.5 x the opening range, else 1.5R
     scaled    target = clamp(0.6 x P / opening range, 1, 3) R
Walk-forward by year (5-day embargo), predictions 2012-2026; DESIGN 2012-2021, CHECK 2022-2026.
Streams ($400 risk, v1.8 rules) are scored per contract-dollar and per $80 Tradeify Select 50K purchase
(deploy_stats.account: purchases on every trading day 2018-2026 and 2022-2026, and 3,000 bootstrap 2-year futures).
Ends by printing the deployable models (fit on all data) in Pine-ready form.
Usage: python ml_orb.py <data_dir>"""
import math
import random
import statistics
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import ml_audit as A
import wide_lab as W
from deploy_stats import account, FIRMS
from payout_lab import load_days

DIRECTIONAL = ["body", "pos", "m30", "gap", "on_mv", "flow", "pd_mv", "d5", "sma20", "vix_ch"]
NEUTRAL = ["or_atr", "or_med", "on_rng", "pd_rng", "atr_reg", "vix", "vix_ts", "dow", "tom"]
RANGE_FEATS = ["or_atr", "or_med", "on_rng", "pd_rng", "atr_reg", "vix", "vix_ts", "vix_ch", "gap", "m30", "on_mv", "dow", "tom"]


def side_adjust(df):
    s = np.sign(df.body).replace(0, np.nan)
    X = df[NEUTRAL].copy()
    for f in DIRECTIONAL:
        X[f + "_s"] = (df[f] - (0.5 if f == "pos" else 0.0)) * s
    X["side"] = s
    return X


def walk(X, y, years, kind, keep=None):
    out = pd.Series(np.nan, index=X.index)
    thr = pd.Series(np.nan, index=X.index)
    for yr in years:
        te = X.index[X.index.map(lambda d: d.year == yr)]
        if len(te) == 0:
            continue
        tr_idx = X.index[X.index < te[0]][:-5]
        tr = pd.concat([X.loc[tr_idx], y.loc[tr_idx]], axis=1).dropna()
        tt = X.loc[te].dropna()
        if len(tr) < 300 or len(tt) == 0:
            continue
        if kind == "clf":
            m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=0.5)).fit(tr.iloc[:, :-1].values, tr.iloc[:, -1].values)
            out.loc[tt.index] = m.predict_proba(tt.values)[:, 1]
            thr.loc[tt.index] = np.quantile(m.predict_proba(tr.iloc[:, :-1].values)[:, 1], 1 - keep)
        else:
            m = make_pipeline(StandardScaler(), LinearRegression()).fit(tr.iloc[:, :-1].values, tr.iloc[:, -1].values)
            out.loc[tt.index] = m.predict(tt.values)
    return out, thr


def pf(x):
    x = np.asarray(x)
    g, lo = x[x > 0].sum(), -x[x < 0].sum()
    return g / lo if lo else float("nan")


def line(s, a, b):
    x = s[(s.index.map(lambda d: a <= d.year <= b))]
    x = x[x != 0]
    if len(x) < 5:
        return f"{len(x)} trades"
    t = x.mean() / (x.std() / math.sqrt(len(x)))
    return f"{len(x):4d} tr · win {100 * (x > 0).mean():3.0f}% · {x.mean():+6.2f} $/tr · PF {pf(x):.2f} · t {t:+.2f} · net ${x.sum():+8,.0f}"


def purchases(stream, label):
    F = FIRMS["Tradeify"]
    dates = list(stream.index)
    pnl = list(stream.values)
    res = []
    for lo in (2018, 2022):
        idx = [i for i, d in enumerate(dates) if d.year >= lo]
        outs = [account(pnl, i, F) for i in idx]
        res.append(outs)
    i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
    base = pnl[i0:]
    rng = random.Random(4)
    bo = []
    for _ in range(3000):
        seq = []
        while len(seq) < 504:
            j = rng.randrange(0, len(base) - 20)
            seq += base[j:j + 20]
        bo.append(account(seq[:504], 0, F))
    res.append(bo)
    cells = []
    for outs in res:
        n = len(outs)
        pas = sum(o[0] == "pass" for o in outs)
        paid = [o for o in outs if o[1] is not None]
        cells.append(f"pass {100 * pas / n:3.0f}% · paid {100 * len(paid) / n:3.0f}% · 1st payout {statistics.median([o[1] for o in paid]) if paid else float('nan'):4.0f}d · ${statistics.mean(o[2] for o in outs):5,.0f}")
    print(f"  {label:<34} 2018-26: {cells[0]}  |  2022-26: {cells[1]}  |  bootstrap: {cells[2]}")


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    dl = sorted(D)
    closes = {d: D[d]["c"] for d in dl}
    mom = {}
    for i, d in enumerate(dl):
        if i >= 6:
            r5 = closes[dl[i - 1]] - closes[dl[i - 6]]
            mom[d] = 1 if r5 > 0 else -1 if r5 < 0 else 0
    df = df[df.index.isin(D.keys())]

    def stream(k_of_day, use_mom=True, keep_mask=None):
        out = {}
        for d in df.index:
            if keep_mask is not None and not keep_mask.get(d, False):
                out[d] = 0.0
                continue
            W.NORMAL_K = k_of_day(d)
            r = W.day_result(D[d], mom.get(d, 0) if use_mom else 0, "D")
            out[d] = r["pnl"] if r and r["taken"] else 0.0
        W.NORMAL_K = 3.0
        return pd.Series(out)

    base = stream(lambda d: 3.0)
    nohalf = stream(lambda d: 3.0, use_mom=False)
    years = range(2012, 2027)
    X = side_adjust(df)
    win = (base > 0).astype(float).where(base != 0)
    p60, t60 = walk(X, win, years, "clf", keep=0.60)
    _, t50 = walk(X, win, years, "clf", keep=0.50)
    _, t70 = walk(X, win, years, "clf", keep=0.70)
    keep = {k: (p60 >= t).to_dict() for k, t in (("60", t60), ("50", t50), ("70", t70))}
    rp, _ = walk(df[RANGE_FEATS], df["range"], years, "reg")
    P = np.exp(rp) * df.atr
    two = lambda d: (3.0 if P.get(d, np.nan) >= 2.5 * df.w[d] else 1.5) if not math.isnan(P.get(d, np.nan)) else 3.0
    scl = lambda d: float(np.clip(0.6 * P[d] / df.w[d], 1.0, 3.0)) if not math.isnan(P.get(d, np.nan)) else 3.0
    S = {
        "A  v1.8 (current)": base,
        "B  v1.8, no half size": nohalf,
        "C  A + ML filter (keep 60%)": base.where(pd.Series(keep["60"]).reindex(base.index).fillna(False), 0.0),
        "D  B + ML filter (keep 60%)": nohalf.where(pd.Series(keep["60"]).reindex(base.index).fillna(False), 0.0),
        "E  A + range target two-mode": stream(two),
        "F  A + range target scaled": stream(scl),
    }
    print("MNQ ORB · $400 risk · per contract-dollars after costs · walk-forward predictions from 2012")
    print(f"  ORB-win model AUC: design {auc(win, p60, 2012, 2021):.3f} · check {auc(win, p60, 2022, 2026):.3f}")
    for name, s in S.items():
        print(f"  {name:<34} design 2012-21: {line(s, 2012, 2021)}")
        print(f"  {'':<34} check  2022-26: {line(s, 2022, 2026)}")
    print("  declared sensitivity, filter keep share (on A):")
    for k in ("50", "70"):
        s = base.where(pd.Series(keep[k]).reindex(base.index).fillna(False), 0.0)
        print(f"    keep {k}%  design {line(s, 2012, 2021)}  ·  check {line(s, 2022, 2026)}")
    print("\nPER $80 TRADEIFY PURCHASE (pass %, ever paid %, median trading days to 1st payout, avg $ paid per purchase)")
    for name, s in S.items():
        purchases(s, name)
    # deployable models, fit on all data, Pine-ready
    tr = pd.concat([X, win.rename("y")], axis=1).dropna()
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=0.5)).fit(tr.iloc[:, :-1].values, tr.y.values)
    sc, lr = m[0], m[-1]
    thr = np.quantile(m.predict_proba(tr.iloc[:, :-1].values)[:, 1], 0.40)
    print("\nDEPLOYABLE ORB FILTER (fit on all days 2010-2026): z = intercept + sum(w x (x - mean) / std); p = 1 / (1 + e^-z); trade if p >= threshold")
    print(f"  intercept {lr.intercept_[0]:+.5f} · threshold {thr:.5f}")
    for f, mu, sd, w in zip(tr.columns[:-1], sc.mean_, sc.scale_, lr.coef_[0]):
        print(f"  {f:<10} mean {mu:+.5f}  std {sd:.5f}  w {w:+.5f}")


def auc(y, p, a, b):
    from sklearn.metrics import roc_auc_score
    m = y.index.map(lambda d: a <= d.year <= b) & y.notna() & p.notna()
    return roc_auc_score(y[m], p[m])


if __name__ == "__main__":
    main()
