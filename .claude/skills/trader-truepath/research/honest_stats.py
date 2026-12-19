"""T2 (Dec 19 2026): honest statistics for the walk-forward phase book, following Jansen ch.16 notebooks 11-12
(Bailey & Lopez de Prado 2014; Mertens 2002). PSR vs 0, minimum track record length (95%), and the deflated Sharpe
ratio for N = 100 / 300 / 1000 trials (our search since Nov 2026 is several hundred variants; trials are correlated,
so the effective N is lower). Daily P&L series from run_wf_phases.py (account rules off)."""
import os
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis

HERE = os.path.dirname(os.path.abspath(__file__))
EG = 0.5772156649


def stats(x):
    x = np.asarray(x, float)
    T = len(x)
    sr = x.mean() / x.std(ddof=1)
    g3, g4 = skew(x), kurtosis(x, fisher=False)
    var = (1 - g3 * sr + (g4 - 1) / 4 * sr ** 2) / (T - 1)
    psr0 = norm.cdf(sr / np.sqrt(var))
    mintrl = 1 + (1 - g3 * sr + (g4 - 1) / 4 * sr ** 2) * (norm.ppf(0.95) / sr) ** 2
    out = dict(T=T, SR_ann=sr * np.sqrt(252), PSR0=psr0, MinTRL_days=mintrl, skew=g3, kurt=g4)
    for N in (100, 300, 1000):
        sd0 = np.sqrt(1.0 / (T - 1))                     # null s.d. of a per-period Sharpe estimate
        sr_star = sd0 * ((1 - EG) * norm.ppf(1 - 1 / N) + EG * norm.ppf(1 - 1 / (N * np.e)))
        out[f"DSR_N{N}"] = norm.cdf((sr - sr_star) / np.sqrt(var))
        out[f"SR*_N{N}_ann"] = sr_star * np.sqrt(252)
    return out


for f in ("wf_daily_phases_default.csv", "wf_daily_phases_honest.csv", "wf_daily_always-on_default.csv"):
    s = pd.read_csv(os.path.join(HERE, f), index_col=0, parse_dates=True).iloc[:, 0]
    s = s[s.index.day_of_week < 5]
    print(f"\n### {f}")
    for lab, a, b in (("2018-21", 2018, 2021), ("2022-26", 2022, 2026), ("2018-26", 2018, 2026), ("2012-26 (incl. losing 2012-17)", 2012, 2026)):
        x = s[(s.index.year >= a) & (s.index.year <= b)].values
        r = stats(x)
        print(f"  {lab}: days {r['T']}, Sharpe {r['SR_ann']:.2f}, PSR(SR>0) {r['PSR0']:.4f}, min track record {r['MinTRL_days']:.0f} days "
              f"({r['MinTRL_days']/252:.1f} yrs), skew {r['skew']:+.2f}, kurt {r['kurt']:.1f} | deflated Sharpe: "
              f"N=100 {r['DSR_N100']:.3f} (bar {r['SR*_N100_ann']:.2f}), N=300 {r['DSR_N300']:.3f} (bar {r['SR*_N300_ann']:.2f}), "
              f"N=1000 {r['DSR_N1000']:.3f} (bar {r['SR*_N1000_ann']:.2f})")
