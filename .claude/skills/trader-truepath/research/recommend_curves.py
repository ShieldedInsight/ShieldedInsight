"""Equity curve, drawdown, PF, Sharpe for the ORB variants that held up (MNQ, walk-forward ML, after costs).
Usage: python recommend_curves.py <data_dir> <png>"""
import sys, math, statistics
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import exit_lab as E, ml_audit as A, ml_orb as MO, wide_lab as W
from payout_lab import load_days

data, png = sys.argv[1], sys.argv[2]
df = A.build(data, "nq"); D = {dd["date"]: dd for dd in load_days(data, "nq")}; df = df[df.index.isin(D.keys())]
disp = df.body.abs() * df.or_atr
is_disp = (disp >= disp.expanding(min_periods=250).quantile(0.67).shift(1)).fillna(False)
base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
win = (base > 0).astype(float).where(base != 0)
X = MO.side_adjust(df)
p, t60 = MO.walk(X, win, range(2012, 2027), "clf", keep=0.60); _, t40 = MO.walk(X, win, range(2012, 2027), "clf", keep=0.40)
k60, k40 = (p >= t60).fillna(False), (p >= t40).fillna(False)
tr = {}
for r in (400.0, 600.0):
    E.RISK = r; tr[r] = pd.Series({d: (E.trade(D[d], "V1") or 0.0) for d in df.index})
S = {"A  ORB v1.8 rules, $400 (no ML)": tr[400.0],
     "B  v1.9: ML top 60%, $400": tr[400.0].where(k60, 0.0),
     "C  v2.0: ML top 40%, $600 displacement / $400": tr[600.0].where(k40 & is_disp, 0.0) + tr[400.0].where(k40 & ~is_disp, 0.0),
     "D  ML top 40%, displacement days only, $400": tr[400.0].where(k40 & is_disp, 0.0)}
def st(s, a, b):
    x = s[s.index.map(lambda d: a <= d.year <= b)]; t = x[x != 0]
    eq = x.cumsum(); dd = (eq - eq.cummax()).min()
    g, l = t[t > 0].sum(), -t[t < 0].sum(); yrs = len(x) / 252
    sh = x.mean() / x.std() * math.sqrt(252) if x.std() else float("nan")
    return dict(n=len(t), tpy=len(t) / yrs, win=100 * (t > 0).mean(), pf=g / l if l else float("nan"), net=x.sum(), dd=dd,
                rdd=x.sum() / -dd if dd < 0 else float("nan"), sh=sh, yr_pos=sum(x.groupby([d.year for d in x.index]).sum() > 0), yrs=len(set(d.year for d in x.index)))
for name, s in S.items():
    print(name)
    for a, b in ((2012, 2017), (2018, 2021), (2022, 2026), (2018, 2026)):
        r = st(s, a, b)
        print(f"   {a}-{b}: {r['n']:4d} trades ({r['tpy']:4.0f}/yr) · win {r['win']:3.0f}% · PF {r['pf']:.2f} · net ${r['net']:+8,.0f} · max DD ${r['dd']:,.0f} · "
              f"net/DD {r['rdd']:.1f} · Sharpe {r['sh']:.2f} · positive years {r['yr_pos']}/{r['yrs']}")
fig, ax = plt.subplots(2, 1, figsize=(13, 8), dpi=130, gridspec_kw=dict(height_ratios=[3, 1]), sharex=True)
cols = ["#8a8f98", "#6aa6ea", "#2a78d6", "#e08a1e"]
for (name, s), c in zip(S.items(), cols):
    x = s[s.index.map(lambda d: d.year >= 2018)]; eq = x.cumsum()
    ax[0].plot(pd.to_datetime(list(x.index)), eq.values, color=c, lw=2.2 if name.startswith("C") else 1.3, label=name.replace("$", "\\$"))
    ax[0].text(pd.to_datetime(x.index[-1]), eq.values[-1], "  +\\$" + f"{eq.values[-1]/1000:.0f}K", color=c, fontsize=8, va="center")
    if name.startswith("C"):
        dd = eq - eq.cummax(); ax[1].fill_between(pd.to_datetime(list(x.index)), dd.values, 0, color=c, alpha=0.35)
ax[0].axvline(pd.Timestamp("2022-01-01"), color="#c9ccd1", lw=0.8, ls=":")
ax[0].text(pd.Timestamp("2022-01-20"), ax[0].get_ylim()[1] * 0.92, "2022+: out-of-sample check period", fontsize=8, color="#6e7781")
ax[0].set_title("MNQ opening-range breakout variants, 2018–2026, after costs (walk-forward ML scores)", fontsize=11, loc="left")
ax[0].set_ylabel("Cumulative P&L in \\$", fontsize=9); ax[0].legend(fontsize=8, frameon=False, loc="upper left")
ax[1].set_ylabel("v2.0 drawdown \\$", fontsize=8)
for a in ax:
    a.grid(axis="y", color="#eceef1"); a.tick_params(labelsize=8)
    for sp in ("top", "right"): a.spines[sp].set_visible(False)
fig.tight_layout(); fig.savefig(png)

# export daily P&L per variant (for portfolio tests)
pd.DataFrame({k.split()[0]: v for k, v in S.items()}).rename_axis("day").to_csv("orb_variants_daily.csv")
