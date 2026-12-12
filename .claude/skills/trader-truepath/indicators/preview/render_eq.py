"""Preview of 'TruePath MSB + Equilibrium Zones' drawn from a Python replica of the Pine logic (defaults).
Usage: python render_eq.py <bars_dir> <out_dir>"""
import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

PIV, Z, MAJ, PROJ, HPCT, KEEP = 7, 0.5, 21, 10, 10.0, 5
BG, GRID, TXT = "#131722", "#2a2e39", "#d1d4dc"
UP, DN = "#089981", "#f23645"

def compute(df):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close")); n = len(c)
    chg = pd.Series(np.r_[np.nan, np.diff(c)])
    z = ((chg - chg.rolling(50).mean()) / chg.rolling(50).std(ddof=0)).to_numpy()
    msb, piv, zones = [], [], []
    lph = lpl = np.nan; lphi = lpli = 0; lmh = lml = np.nan; cur = None
    for i in range(n):
        k = i - PIV
        if k - PIV >= 0:
            if h[k] > h[k - PIV:k].max() and h[k] >= h[k + 1:i + 1].max(): lph, lphi = h[k], k
            if l[k] < l[k - PIV:k].min() and l[k] <= l[k + 1:i + 1].min(): lpl, lpli = l[k], k
        if not np.isnan(z[i]):
            if not np.isnan(lph) and c[i] > lph and c[i - 1] <= lph and z[i] > Z: msb.append((lphi, i, lph, 1)); lph = np.nan
            if not np.isnan(lpl) and c[i] < lpl and c[i - 1] >= lpl and z[i] < -Z: msb.append((lpli, i, lpl, -1)); lpl = np.nan
        m = i - MAJ
        if m - MAJ >= 0:
            mph = h[m] if h[m] > h[m - MAJ:m].max() and h[m] >= h[m + 1:i + 1].max() else np.nan
            mpl = l[m] if l[m] < l[m - MAJ:m].min() and l[m] <= l[m + 1:i + 1].min() else np.nan
            for p, other, side in ((mph, lml, 1), (mpl, lmh, -1)):
                if np.isnan(p): continue
                piv.append((m, p, side))
                if not np.isnan(other):
                    if cur: cur["right"] = i
                    eq = (p + other) / 2; half = abs(p - other) * HPCT / 200
                    cur = dict(left=i, right=None, top=eq + half, bot=eq - half, eq=eq, touched=None)
                    zones.append(cur)
                if side == 1: lmh = p
                else: lml = p
        if cur and cur["touched"] is None and h[i] >= cur["bot"] and l[i] <= cur["top"]:
            cur["touched"] = i
    if cur: cur["right"] = n - 1 + PROJ
    return msb, piv, zones

def compute_pd(df):
    """MSB as in compute(); zone = 50% of the prior CME trading day (18:00-17:00) range, height 10% of that range."""
    msb, _, _ = compute(df)
    h, l = df.high.to_numpy(float), df.low.to_numpy(float)
    t = df.ts
    day = (t + pd.to_timedelta(np.where(t.dt.hour >= 18, 1, 0), unit="D")).dt.date.to_numpy()
    zones, cur, hi, lo, prev = [], None, None, None, None
    for i in range(len(h)):
        if i == 0 or day[i] != day[i - 1]:
            if hi is not None:
                prev = (hi, lo)
            hi, lo = h[i], l[i]
            if prev:
                if cur: cur["right"] = i
                eq = (prev[0] + prev[1]) / 2; half = (prev[0] - prev[1]) * HPCT / 200
                cur = dict(left=i, right=None, top=eq + half, bot=eq - half, eq=eq, touched=None, pdh=prev[0], pdl=prev[1])
                zones.append(cur)
        else:
            hi, lo = max(hi, h[i]), min(lo, l[i])
        if cur and cur["touched"] is None and h[i] >= cur["bot"] and l[i] <= cur["top"]:
            cur["touched"] = i
    if cur: cur["right"] = len(h) - 1 + PROJ
    return msb, [], zones

MODE = "pd"

def draw(df, a, b, title, path):
    msb, piv, zones = compute_pd(df) if MODE == "pd" else compute(df)
    zones = [z_ for z_ in zones if z_["left"] < b and (z_["right"] or b) > a][-KEEP:]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close")); t = df.ts
    fig, ax = plt.subplots(figsize=(14, 7), dpi=130); fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
    for x, i in enumerate(range(a, b)):
        col = UP if c[i] >= o[i] else DN
        ax.plot([x, x], [l[i], h[i]], color=col, lw=0.8, zorder=3)
        ax.add_patch(Rectangle((x - 0.33, min(o[i], c[i])), 0.66, max(abs(c[i] - o[i]), 1e-4), color=col, zorder=4))
    X = lambda i: i - a
    last = b - 1
    for zz in zones:
        right = min(zz["right"] if zz["right"] is not None else last + PROJ, last + PROJ)
        ready = zz["touched"] is not None and zz["touched"] <= last
        fc = (1, 0.92, 0.23, 0.30) if ready else (0.5, 0.5, 0.5, 0.25)
        ec = "#ffeb3b" if ready else "#787b86"
        ax.add_patch(Rectangle((X(max(zz["left"], a)), zz["bot"]), right - max(zz["left"], a), zz["top"] - zz["bot"],
                               facecolor=fc, edgecolor=ec, ls="--", lw=1, zorder=2))
        ax.text(X(right) + 0.5, zz["eq"], "READY 2 Look for MSB" if ready else ("PD 50%" if MODE == "pd" else "EQ 50%"),
                color="#ffeb3b" if ready else "#9598a1", fontsize=8, va="center", zorder=6)
        if MODE == "pd" and ready:
            tx = X(max(zz["touched"], a))
            ax.annotate("first touch", (tx, zz["eq"]), xytext=(tx, zz["top"] + (zz["top"] - zz["bot"]) * 2.5), color="#ffeb3b",
                        fontsize=7, ha="center", arrowprops=dict(arrowstyle="->", color="#ffeb3b", lw=0.8), zorder=7)
    for li, i, p, d in msb:
        if a <= i < b:
            col = UP if d == 1 else DN
            ax.plot([X(max(li, a)), X(i)], [p, p], color=col, lw=1.1, zorder=5)
            ax.text(X((max(li, a) + i) / 2), p, "MSB", color=col, fontsize=8, ha="center", va="bottom" if d == 1 else "top", zorder=6)
    rng_ = h[a:b].max() - l[a:b].min()
    for m, p, side in piv:
        if a <= m < b:
            ax.text(X(m), p + side * rng_ * 0.015, "SH" if side == 1 else "SL", color="#9598a1", fontsize=7, ha="center",
                    va="bottom" if side == 1 else "top", zorder=6)
    ax.set_xlim(-1, b - a + PROJ + 14)
    ax.set_ylim(l[a:b].min() - rng_ * 0.05, h[a:b].max() + rng_ * 0.06)
    xs = list(range(0, b - a, max(1, (b - a) // 12)))
    ax.set_xticks(xs); ax.set_xticklabels([t.iloc[a + x].strftime("%m-%d %H:%M") for x in xs], fontsize=7, color=TXT)
    ax.tick_params(axis="y", colors=TXT, labelsize=8); ax.yaxis.tick_right()
    for s in ax.spines.values(): s.set_color(GRID)
    ax.grid(color=GRID, lw=0.5)
    ax.set_title(title, color=TXT, fontsize=11, loc="left")
    fig.tight_layout(); fig.savefig(path, facecolor=BG); plt.close(fig)

data, out = sys.argv[1], sys.argv[2]
for f, nm in (("es_5m.parquet", "ES1!"), ("nq_5m.parquet", "NQ1!")):
    df = pd.read_parquet(os.path.join(data, f)).reset_index(drop=True)
    df["ts"] = df.ts.dt.tz_convert("America/New_York").dt.tz_localize(None)
    n = len(df)
    for k, span in enumerate((560, 280), 1):
        b = n - 1 - (k - 1) * 30; a = b - span
        draw(df, a, b, f"{nm} · 5-min · TruePath MSB + Equilibrium (zone = PRIOR-DAY 50%, height 10% of prior-day range)",
             os.path.join(out, f"{nm[:2].lower()}_pd50_{k}.png"))
        print(nm, k, df.ts.iloc[a], "->", df.ts.iloc[b - 1])
