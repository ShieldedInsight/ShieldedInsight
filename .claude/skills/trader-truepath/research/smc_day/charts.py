"""Five audit charts of real TruePath SMC Day setups, drawn straight from the engine (smc_day.py).
Usage: python charts.py <bars_dir> <out_dir>"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import smc_day as D  # noqa: E402
import smc_lab  # noqa: E402

UP, DN, INK, MUTED = "#089981", "#F23645", "#1f2328", "#6e7781"


def candles(ax, B, a, b):
    for x, i in enumerate(range(a, b)):
        o, h, l_, c = B.O[i], B.H[i], B.L[i], B.C[i]
        col = UP if c >= o else DN
        ax.plot([x, x], [l_, h], color=col, lw=0.8, zorder=2)
        ax.add_patch(Rectangle((x - 0.32, min(o, c)), 0.64, max(abs(c - o), 0.0001), color=col, zorder=3))


def label_axis(ax, B, a, b):
    step = max(1, (b - a) // 10)
    xs = list(range(0, b - a, step))
    ax.set_xticks(xs)
    ax.set_xticklabels([B.t.iloc[a + x].strftime("%H:%M") for x in xs], fontsize=8, color=MUTED)
    ax.tick_params(axis="y", labelsize=8, colors=MUTED)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e6e8eb", lw=0.6)


def hline(ax, y, x0, x1, col, ls, text, side="right"):
    ax.plot([x0, x1], [y, y], color=col, ls=ls, lw=1.2, zorder=4)
    ax.text(x1 + 0.4 if side == "right" else x0 - 0.4, y, text, fontsize=8, color=col, va="center",
            ha="left" if side == "right" else "right", zorder=5)


def chart_trade(B, t, title, steps, path, tf):
    s = t["setup"]
    a = max(0, s["t0"] - 25)
    b = min(B.n, t["xb"] + 6)
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=110)
    candles(ax, B, a, b)
    X = lambda i: i - a  # noqa: E731
    # key level
    hline(ax, s["level"], X(a), X(b - 1), "#2157f3", "--", f"{s['name']} {s['level']:.2f}")
    # sweep bar(s)
    ax.axvspan(X(s["t0"]) - 0.5, X(s["tr"]) + 0.5, color="#f5a623", alpha=0.18, zorder=1)
    ax.annotate("sweep" + (" + reclaim" if s["t0"] == s["tr"] else ""), (X(s["t0"]), s["ext"]),
                xytext=(0, 18 if t["dir"] == -1 else -22), textcoords="offset points", ha="center", fontsize=8,
                color="#b26a00", arrowprops=dict(arrowstyle="-", color="#b26a00", lw=0.8))
    # gap box (FVG: candles gbar-2..gbar; IFVG: source gap)
    lo, hi = sorted(s["gap"]) if "gap" in s else sorted((s["limit"], s["inval"]))
    g = s["gbar"]
    gx0 = X(g - 2) - 0.4
    ax.add_patch(Rectangle((gx0, lo), X(t["eb"]) - gx0 + 0.4, hi - lo, color="#8957e5", alpha=0.22, zorder=1))
    ax.text(gx0, hi, (" " + ENTRY) + f" {lo:.2f}-{hi:.2f}", fontsize=8, color="#8957e5", va="bottom")
    # order and trade
    x_arm, x_e, x_x = X(s["arm"]), X(t["eb"]), X(t["xb"])
    ax.axvline(x_arm, color=MUTED, lw=0.6, ls=":", zorder=1)
    ax.text(x_arm, ax.get_ylim()[1] if False else hi, " armed", fontsize=7, color=MUTED, va="bottom")
    hline(ax, t["entry"], x_e, x_x, INK, "-", f"entry {t['entry']:.2f}")
    hline(ax, t["stop"], x_e, x_x, DN, "-", f"stop {t['stop']:.2f}")
    hline(ax, t["tgt"], x_e, x_x, UP, "-", f"target {t['R']:.0f}R {t['tgt']:.2f}")
    ax.scatter([x_e], [t["entry"]], marker="^" if t["dir"] == 1 else "v", s=70, color=INK, zorder=6)
    ax.scatter([x_x], [t["exit"]], marker="X", s=60, color=UP if t["pts"] > 0 else DN, zorder=6)
    label_axis(ax, B, a, b)
    pnl = t["qty"] * (t["pts"] * MK["pv"] - MK["base"])
    ax.set_title(f"{title}\n{B.t.iloc[s['t0']]:%a %Y-%m-%d} · {tf}-min · {'LONG' if t['dir'] == 1 else 'SHORT'} {t['qty']} "
                 f"{MK_NAME} · result {t['pts']:+.2f} pts = ${pnl:+,.0f} after costs", fontsize=10.5, loc="left", color=INK)
    fig.text(0.01, 0.01, "\n".join(steps), fontsize=8.2, color=INK, va="bottom", family="DejaVu Sans")
    fig.subplots_adjust(bottom=0.27, right=0.86, top=0.9, left=0.06)
    fig.savefig(path)
    plt.close(fig)


def steps_for(t, B):
    s = t["setup"]
    d = "LONG" if t["dir"] == 1 else "SHORT"
    side = "below" if t["dir"] == 1 else "above"
    back = "above" if t["dir"] == 1 else "below"
    ent = ENTRY
    out = [f"1  Sweep: {B.t.iloc[s['t0']]:%H:%M} trades {side} {s['name']} {s['level']:.2f} (extreme {s['ext']:.2f}); "
           f"{B.t.iloc[s['tr']]:%H:%M} closes back {back} it."]
    if ent == "FVG":
        out.append(f"2  Displacement {'bullish' if t['dir'] == 1 else 'bearish'} FVG completes at {B.t.iloc[s['gbar']]:%H:%M} "
                   f"(candles {B.t.iloc[s['gbar'] - 2]:%H:%M}-{B.t.iloc[s['gbar']]:%H:%M}); limit {d.lower()} at its near edge {s['limit']:.2f}.")
    else:
        out.append(f"2  {'Bearish' if t['dir'] == 1 else 'Bullish'} FVG from the run into the level ({B.t.iloc[s['gbar']]:%H:%M}) is closed "
                   f"through at {B.t.iloc[s['arm']]:%H:%M} -> inverted; limit {d.lower()} on the retest at {s['limit']:.2f}.")
    out.append(f"3  Filled {B.t.iloc[t['eb']]:%H:%M} at {t['entry']:.2f}. Stop {t['stop']:.2f} = beyond the sweep extreme "
               f"(min 0.5 ATR); risk {t['risk']:.2f} pts. Target {t['R']:.0f}R = {t['tgt']:.2f}.")
    how = "target" if abs(t["exit"] - t["tgt"]) < 1e-9 else "stop" if abs(t["exit"] - t["stop"]) < 1e-9 or \
        (t["dir"] * (t["exit"] - t["stop"]) <= 0) else "flat at 15:55"
    seg = slice(s["t0"], t["eb"])
    beyond = (B.H[seg].max() >= t["stop"]) if t["dir"] == -1 else (B.L[seg].min() <= t["stop"])
    if beyond:
        out.append(f"!  LOGIC ERROR: before the fill, price already traded {'above' if t['dir'] == -1 else 'below'} this stop "
                   f"({(B.H[seg].max() if t['dir'] == -1 else B.L[seg].min()):.2f}) - the sweep had failed, the order should have been cancelled.")
    out.append(f"4  Exit {B.t.iloc[t['xb']]:%H:%M} at {t['exit']:.2f} ({how}).")
    return out


def chart_rejected(B, e, path, tf, reason):
    a, b = max(0, e["t0"] - 25), min(B.n, e["tr"] + 14)
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=110)
    candles(ax, B, a, b)
    X = lambda i: i - a  # noqa: E731
    hline(ax, e["level"], 0, b - a - 1, "#2157f3", "--", f"{e['name']} {e['level']:.2f}")
    ax.axvspan(X(e["t0"]) - 0.5, X(e["tr"]) + 0.5, color="#f5a623", alpha=0.18)
    ax.axvspan(X(e["tr"]) + 0.5, X(min(e["tr"] + D.CONF_BARS, b - 1)) + 0.5, color="#8957e5", alpha=0.07)
    ax.text(X(e["tr"]) + 1, ax.get_ylim()[1], " 6-bar window for a displacement gap", fontsize=8, color="#8957e5", va="top")
    label_axis(ax, B, a, b)
    ax.set_title(f"5 · Sweep with NO trade (the 78% case)\n{B.t.iloc[e['t0']]:%a %Y-%m-%d} · {tf}-min · "
                 f"{'sell-side' if e['dir'] == 1 else 'buy-side'} sweep of {e['name']}", fontsize=10.5, loc="left", color=INK)
    fig.text(0.01, 0.01, "\n".join(reason), fontsize=8.2, color=INK, va="bottom")
    fig.subplots_adjust(bottom=0.24, right=0.86, top=0.9, left=0.06)
    fig.savefig(path)
    plt.close(fig)


def main():
    global MK, MK_NAME, ENTRY
    data, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    picks = []
    for f, tf, entry, mkn, R in (("nq", 5, "FVG", "MNQ", 2.0), ("es", 3, "IFVG", "MES", 3.0)):
        B = D.Bars(os.path.join(data, f"{f}_{tf}m.parquet"))
        ev = D.key_levels(B)
        S = smc_lab.smc(B.O, B.H, B.L, B.C)
        tr = D.simulate(B, D.setups(B, ev, entry, False, S["brk"]), R, D.MKT[mkn])
        recent = [t for t in tr if t["day"].year >= 2026]
        win = lambda t: abs(t["exit"] - t["tgt"]) < 1e-9  # noqa: E731
        lose = lambda t: abs(t["exit"] - t["stop"]) < 1e-9  # noqa: E731
        if f == "nq":
            picks.append((B, tf, mkn, next(t for t in reversed(recent) if t["dir"] == 1 and win(t)), "1 · LONG · FVG after a sell-side sweep (winner)"))
            picks.append((B, tf, mkn, next(t for t in reversed(recent) if t["dir"] == -1 and lose(t)), "2 · SHORT · FVG after a buy-side sweep (loser)"))
            # rejected sweep: inside a window, no qualifying gap
            armed = {s["t0"] for s in D.setups(B, ev, entry, False, S["brk"])}
            rej = next(e for e in reversed(ev) if D.in_win(B.m[e["tr"]]) and e["t0"] not in armed and B.day[e["tr"]].year == 2026
                       and e["tr"] + 10 < B.n)
            rej_B = B
        else:
            picks.append((B, tf, mkn, next(t for t in reversed(recent) if t["dir"] == 1 and win(t)), "3 · LONG · IFVG after a sell-side sweep (winner)"))
            picks.append((B, tf, mkn, next(t for t in reversed(recent) if t["dir"] == -1), "4 · SHORT · IFVG after a buy-side sweep"))
    for k, (B, tf, mkn, t, title) in enumerate(picks, 1):
        MK, MK_NAME = D.MKT[mkn], mkn
        ENTRY = "FVG" if mkn == "MNQ" else "IFVG"
        chart_trade(B, t, title, steps_for(t, B), os.path.join(out, f"setup{k}.png"), tf)
        print(f"setup{k}: {title} · {B.t.iloc[t['setup']['t0']]} · {t['name']} · entry {t['entry']} stop {t['stop']} tgt {t['tgt']} exit {t['exit']}")
    # explain the rejection with the actual candles in the window
    e = rej
    lines = [f"1  Sweep: {rej_B.t.iloc[e['t0']]:%H:%M} trades {'below' if e['dir'] == 1 else 'above'} {e['name']} {e['level']:.2f}; "
             f"{rej_B.t.iloc[e['tr']]:%H:%M} closes back inside -> valid sweep."]
    why = []
    for k in range(e["tr"], e["tr"] + D.CONF_BARS + 1):
        if k - 2 < e["t0"]:
            why.append(f"{rej_B.t.iloc[k]:%H:%M}: candle 1 would be before the sweep")
            continue
        H, L, O, C, A = rej_B.H, rej_B.L, rej_B.O, rej_B.C, rej_B.atr[k]
        s = e["dir"]
        gap = (L[k] - H[k - 2]) if s == 1 else (L[k - 2] - H[k])
        body = abs(C[k - 1] - O[k - 1]) / max(H[k - 1] - L[k - 1], 1e-9)
        dirok = (C[k - 1] > O[k - 1]) if s == 1 else (C[k - 1] < O[k - 1])
        why.append(f"{rej_B.t.iloc[k]:%H:%M}: gap {gap:+.2f} (need >= {0.25 * A:.2f}), body {100 * body:.0f}% (need 60%), "
                   f"middle candle {'with' if dirok else 'against'} the trade")
    lines.append("2  No displacement gap in the next 6 bars -> no order. Each candidate candle 3:")
    lines += ["     " + w for w in why[:7]]
    chart_rejected(rej_B, e, os.path.join(out, "setup5.png"), 5, lines)
    print("setup5: rejected sweep", rej_B.t.iloc[e["t0"]], e["name"])


if __name__ == "__main__":
    main()
