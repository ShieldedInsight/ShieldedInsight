"""Level-to-level behaviour after New York sweeps (ES / NQ 5-min, 2012-2026) + annotated charts.
For every reclaimed NY sweep: from the reclaim close, which fresh key level is touched first (before 15:55):
  A = nearest level in the REVERSAL direction, Bk = nearest level in the BREAKOUT direction (beyond the swept level).
Benchmark: a random walk reaches A first with probability dist(Bk) / (dist(A) + dist(Bk)). An edge = actual above that.
Usage: python level_to_level.py <data15_dir> <chart_out_dir>"""
import os
import random
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

UP, DN, INK, MUTED = "#089981", "#F23645", "#1f2328", "#6e7781"


def race(B, e):
    i, s = e["tr"], e["dir"]
    c0, a = B.C[i], B.atr[i]
    rev = [p for p in (e["opp"] or []) if (p - c0) * s > 0]
    brk = [p for p in (e["same"] or []) if (p - c0) * s < 0]
    if not rev or not brk or np.isnan(a) or a <= 0:
        return None
    A = min(rev) if s == 1 else max(rev)
    Bk = max(brk) if s == 1 else min(brk)
    dA, dB = abs(A - c0) / a, abs(Bk - c0) / a
    first, k = "neither", i + 1
    while k < B.n and B.day[k] == B.day[i] and B.m[k] < 955:
        hitA = B.H[k] >= A if s == 1 else B.L[k] <= A
        hitB = B.L[k] <= Bk if s == 1 else B.H[k] >= Bk
        if hitA and hitB:
            first = "same bar"
            break
        if hitA:
            first = "reversal level"
            break
        if hitB:
            first = "breakout level"
            break
        k += 1
    return dict(A=A, Bk=Bk, dA=dA, dB=dB, p_rw=dB / (dA + dB), first=first, kend=k, yr=B.day[i].year,
                mins=B.m[i], lvl=e["name"][:2], s=s, c0=c0, atr=a)


def summarize(d, title):
    dec = d[d["first"].isin(["reversal level", "breakout level"])]
    act = (dec["first"] == "reversal level").mean() if len(dec) else float("nan")
    exp = dec.p_rw.mean() if len(dec) else float("nan")
    print(f"  {title:<34} n {len(d):5d} decided {len(dec):5d} · reversal level first {100 * act:5.1f}% vs random walk "
          f"{100 * exp:5.1f}% → edge {100 * (act - exp):+5.1f} pts · neither {100 * (d['first'] == 'neither').mean():3.0f}%")


def chart(B, e, r, path, k):
    i = e["tr"]
    a, b = max(0, e["t0"] - 18), min(B.n, max(r["kend"] + 4, i + 30))
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=110)
    for x, j in enumerate(range(a, b)):
        o, h, l_, c = B.O[j], B.H[j], B.L[j], B.C[j]
        col = UP if c >= o else DN
        ax.plot([x, x], [l_, h], color=col, lw=0.8, zorder=2)
        ax.add_patch(Rectangle((x - 0.32, min(o, c)), 0.64, max(abs(c - o), 1e-4), color=col, zorder=3))
    X = lambda j: j - a  # noqa: E731
    lo_y, hi_y = B.L[a:b].min(), B.H[a:b].max()
    pad = (hi_y - lo_y) * 0.15
    for p, nm in (e["lv_all"] or []):
        if lo_y - pad <= p <= hi_y + pad:
            ax.axhline(p, color="#c9ccd1", lw=0.8, ls=":", zorder=1)
            ax.text(b - a + 0.3, p, nm, fontsize=7, color=MUTED, va="center")
    ax.axhline(e["level"], color="#2157f3", lw=1.2, ls="--")
    ax.text(b - a + 0.3, e["level"], f"swept {e['name']}", fontsize=8, color="#2157f3", va="center")
    ax.axvspan(X(e["t0"]) - 0.5, X(i) + 0.5, color="#f5a623", alpha=0.2)
    c0, at = r["c0"], r["atr"]
    ax.fill_between([X(i), b - a - 1], c0 - at, c0 + at, color="#8957e5", alpha=0.07)
    ax.text(X(i) + 0.5, c0 + at, "±1 ATR from reclaim", fontsize=7, color="#8957e5", va="bottom")
    ax.axhline(r["A"], color=UP, lw=1.4)
    ax.text(0, r["A"], f" reversal target {r['A']:.2f} ({r['dA']:.1f} ATR)", fontsize=8, color=UP, va="bottom")
    ax.axhline(r["Bk"], color=DN, lw=1.4)
    ax.text(0, r["Bk"], f" breakout target {r['Bk']:.2f} ({r['dB']:.1f} ATR)", fontsize=8, color=DN, va="bottom")
    if r["first"] in ("reversal level", "breakout level", "same bar"):
        ax.axvline(X(r["kend"]), color=INK, lw=0.8, ls=":")
    xs = list(range(0, b - a, max(1, (b - a) // 10)))
    ax.set_xticks(xs)
    ax.set_xticklabels([B.t.iloc[a + x].strftime("%H:%M") for x in xs], fontsize=8, color=MUTED)
    ax.tick_params(axis="y", labelsize=8, colors=MUTED)
    for sp_ in ("top", "right"):
        ax.spines[sp_].set_visible(False)
    side = "sell-side (low)" if e["dir"] == 1 else "buy-side (high)"
    ax.set_title(f"Sweep {k} · {B.t.iloc[i]:%a %Y-%m-%d %H:%M} · ES 5-min · {side} sweep of {e['name']}\n"
                 f"First level reached: {r['first'].upper()} · random-walk odds of the reversal level first: {100 * r['p_rw']:.0f}%",
                 fontsize=10.5, loc="left", color=INK)
    fig.subplots_adjust(right=0.88, top=0.88)
    fig.savefig(path)
    plt.close(fig)


def main():
    data, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(data, f)), sp)
        ev = [e for e in V.key_levels(B) if any(a <= B.m[e["tr"]] < b for a, b in sp["ny"])]
        rows, keep = [], []
        for e in ev:
            r = race(B, e)
            if r:
                rows.append(r)
                keep.append((e, r))
        d = pd.DataFrame(rows)
        print(f"\n######## {name} · NY sweeps with a fresh level on both sides: {len(d):,}")
        print(f"  median distance: reversal level {d.dA.median():.2f} ATR · breakout level {d.dB.median():.2f} ATR")
        summarize(d, "ALL")
        for lab, a_, b_ in (("2012-21", 2012, 2021), ("2022-26", 2022, 2026)):
            summarize(d[(d.yr >= a_) & (d.yr <= b_)], lab)
        for lab, cond in (("09:30-10:30", (d.mins < 630)), ("10:30-11:30", (d.mins >= 630) & (d.mins < 690)), ("13:30-15:00", d.mins >= 810)):
            summarize(d[cond], "time " + lab)
        for lab, cond in (("reversal level <= 1 ATR", d.dA <= 1), ("reversal level 1-2 ATR", (d.dA > 1) & (d.dA <= 2)),
                          ("reversal level > 2 ATR", d.dA > 2), ("both levels within 2 ATR", (d.dA <= 2) & (d.dB <= 2))):
            summarize(d[cond], lab)
        for lv in sorted(d.lvl.unique()):
            summarize(d[d.lvl == lv], "swept level " + lv)
        summarize(d[d.s == 1], "low swept (reversal = long)")
        summarize(d[d.s == -1], "high swept (reversal = short)")
        if name == "ES":
            rnd = random.Random(12)
            recent = [(e, r) for e, r in keep if r["yr"] >= 2025]
            for k, (e, r) in enumerate(sorted(rnd.sample(recent, 8), key=lambda x: x[0]["tr"]), 1):
                chart(B, e, r, os.path.join(out, f"sweep_{k}.png"), k)
                print(f"  chart sweep_{k}: {B.t.iloc[e['tr']]} {e['name']} -> {r['first']} (random-walk {100 * r['p_rw']:.0f}%)")


if __name__ == "__main__":
    main()
