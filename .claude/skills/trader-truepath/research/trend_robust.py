"""Trend-following robustness grid (Dec 1 2026) on MES / MNQ / MBT, hourly Jul 2024 - Nov 2026
(in-sample before 2026, out-of-sample 2026). Grid fixed before running.

Families (3 settings each), entry on the bar AFTER the signal flips (next open):
  EMA cross        fast/slow 9/21 | 20/50 | 50/200
  Donchian         close beyond the prior N-bar high / low, N = 10 | 20 | 55
  MTF alignment    1h close vs EMA20, "4h" (EMA80 on 1h), daily close vs its 20-day EMA (completed
                   days only) all agree; trigger = the bar they start to agree. EMA lengths x 0.5 | 1 | 2
  TS momentum      sign of the L-bar return flips, L = 6 | 12 | 24
  Supertrend       ATR 10 x 2 | 10 x 3 | 14 x 3, trigger = direction flip
  Double ST        fast ST (10 x 1.5 | 10 x 2 | 14 x 2) and slow ST (x 3); trigger = both agree
Stops   : 1 ATR | 2 ATR | 5-bar swing
Exits   : 2R | 3R | opposite signal (next open) | 3-ATR chandelier trail | end of day
Windows : RTH (entries 10:00-15:00, flat 15:55) | full session (entries 18:00-16:30, flat 16:55)
Costs, flat rules, 3 trades a day and conservative intrabar order as in vwap_robust.py."""
import itertools
import sys
import vwap_lab as L
from vwap_robust import COMM, SLIP, WINDOWS, rel, add_atr, pf, spearman, med


def ema(vals, n):
    out, k, e = [], 2 / (n + 1), None
    for v in vals:
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out


def supertrend(B, n, mult):
    trs, st, d = [], [], 1
    fu = fl = None
    for i, b in enumerate(B):
        pc = B[i - 1]["c"] if i else b["c"]
        trs.append(max(b["h"] - b["l"], abs(b["h"] - pc), abs(b["l"] - pc)))
        atr = sum(trs[-n:]) / len(trs[-n:])
        mid = (b["h"] + b["l"]) / 2
        ub, lb = mid + mult * atr, mid - mult * atr
        fu = ub if fu is None or ub < fu or pc > fu else fu
        fl = lb if fl is None or lb > fl or pc < fl else fl
        if d == 1 and b["c"] < fl:
            d = -1
        elif d == -1 and b["c"] > fu:
            d = 1
        st.append(d)
    return st


def states(B):
    """{family: {setting: [state per bar]}}; state is +1 / -1 (or 0 = no alignment)."""
    c = [b["c"] for b in B]
    S = {}
    S["EMA cross"] = {}
    for f, s in ((9, 21), (20, 50), (50, 200)):
        ef, es = ema(c, f), ema(c, s)
        S["EMA cross"][f"{f}/{s}"] = [1 if a > b else -1 for a, b in zip(ef, es)]
    S["Donchian"] = {}
    for n in (10, 20, 55):
        st, cur = [], 0
        for i, b in enumerate(B):
            if i >= n:
                hi = max(x["h"] for x in B[i - n:i])
                lo = min(x["l"] for x in B[i - n:i])
                cur = 1 if b["c"] > hi else -1 if b["c"] < lo else cur
            st.append(cur)
        S["Donchian"][f"N{n}"] = st
    # daily closes from completed sessions only
    last = {}
    for b in B:
        last[b["sid"]] = b["c"]
    sids = sorted(last)
    S["MTF alignment"] = {}
    for k in (0.5, 1, 2):
        e1, e4 = ema(c, max(2, int(20 * k))), ema(c, max(2, int(80 * k)))
        de = dict(zip(sids, ema([last[s] for s in sids], max(2, int(20 * k)))))
        prev_day = {s: (last[sids[j - 1]], de[sids[j - 1]]) for j, s in enumerate(sids) if j}
        st = []
        for i, b in enumerate(B):
            pdv = prev_day.get(b["sid"])
            if pdv is None:
                st.append(0)
                continue
            dd = 1 if pdv[0] > pdv[1] else -1
            a1, a4 = (1 if b["c"] > e1[i] else -1), (1 if b["c"] > e4[i] else -1)
            st.append(dd if a1 == a4 == dd else 0)
        S["MTF alignment"][f"x{k}"] = st
    S["TS momentum"] = {}
    for n in (6, 12, 24):
        S["TS momentum"][f"L{n}"] = [0 if i < n else (1 if c[i] > c[i - n] else -1 if c[i] < c[i - n] else 0) for i in range(len(B))]
    S["Supertrend"] = {f"{n}x{m}": supertrend(B, n, m) for n, m in ((10, 2), (10, 3), (14, 3))}
    S["Double ST"] = {}
    slow = {10: supertrend(B, 10, 3), 14: supertrend(B, 14, 3)}
    for n, m in ((10, 1.5), (10, 2), (14, 2)):
        fast = supertrend(B, n, m)
        S["Double ST"][f"{n}x{m}+x3"] = [a if a == b else 0 for a, b in zip(fast, slow[n])]
    return S


def run(B, st, P, win, stop, exit_):
    e0, e1, flat = WINDOWS[win]
    out, per_day = [], {}
    i, n = 5, len(B)
    while i < n - 1:
        d = st[i]
        nb = B[i + 1]
        if d == 0 or st[i - 1] == d or nb["sid"] != B[i]["sid"] or not (e0 <= rel(nb["t"]) < e1) or per_day.get(nb["sid"], 0) >= 3:
            i += 1
            continue
        e, b = nb["o"], B[i]
        if stop == "swing5":
            s = (min(x["l"] for x in B[i - 4:i + 1]) if d == 1 else max(x["h"] for x in B[i - 4:i + 1])) - d * P["tick"]
        else:
            s = e - d * float(stop[3:]) * b["atr"]
        risk = d * (e - s)
        if risk <= P["tick"]:
            i += 1
            continue
        tgt = e + d * float(exit_[:-1]) * risk if exit_.endswith("R") else None
        ext = e
        j, x = i + 1, None
        while j < n and B[j]["sid"] == nb["sid"]:
            c = B[j]
            if rel(c["t"]) + P["bar"] > flat:
                x, j = B[j - 1]["c"], j - 1
                break
            if (c["l"] <= s) if d == 1 else (c["h"] >= s):
                x = min(s, c["o"]) if d == 1 else max(s, c["o"])
                break
            if tgt is not None and ((c["h"] >= tgt) if d == 1 else (c["l"] <= tgt)):
                x = tgt
                break
            if exit_ == "opp" and st[j] == -d:
                if j + 1 < n and B[j + 1]["sid"] == nb["sid"] and rel(B[j + 1]["t"]) + P["bar"] <= flat:
                    x, j = B[j + 1]["o"], j + 1
                else:
                    x = c["c"]
                break
            if exit_ == "trail":
                ext = max(ext, c["h"]) if d == 1 else min(ext, c["l"])
                s = max(s, ext - 3 * c["atr"]) if d == 1 else min(s, ext + 3 * c["atr"])
            j += 1
        if x is None:
            j = min(j, n - 1)
            x = B[j]["c"]
        out.append((nb["sid"], d, d * (x - e) - P["cost"]))
        per_day[nb["sid"]] = per_day.get(nb["sid"], 0) + 1
        i = max(j, i + 1)
    return out


def main():
    STOPS, EXITS = ["atr1", "atr2", "swing5"], ["2R", "3R", "opp", "trail", "eod"]
    for sym in sys.argv[1].split(","):
        B = L.annotate(L.T.fetch_bars(L.YAHOO[sym] if sym in L.YAHOO else "BTC=F", "60m", "730d"))
        add_atr(B)
        P = {"tick": {"MBT": 5.0}.get(sym, 0.25), "bar": 60,
             "cost": 2 * (COMM[sym] / {"MES": 5.0, "MNQ": 2.0, "MBT": 0.1}[sym] + SLIP[sym] * {"MBT": 5.0}.get(sym, 0.25))}
        S = states(B)
        print(f"\n{sym} · 1h · {B[0]['t']:%Y-%m-%d} – {B[-1]['t']:%Y-%m-%d}")
        print(f"  {'family':<14} {'window':<5} {'configs':>7} {'IS>1':>6} {'IS med':>7} {'OOS>1':>6} {'OOS med':>8} {'rank r':>7}  best-IS config → OOS · median PF by side")
        for fam, sets in S.items():
            for win in WINDOWS:
                rows = []
                for (lab, st), stop, ex in itertools.product(sets.items(), STOPS, EXITS):
                    tr = run(B, st, P, win, stop, ex)
                    is_ = [p for dd, s_, p in tr if dd.year < 2026]
                    oos = [p for dd, s_, p in tr if dd.year == 2026]
                    if len(is_) >= 30 and len(oos) >= 10:
                        rows.append((f"{lab}/{stop}/{ex}", pf(is_), pf(oos), len(is_), len(oos),
                                     pf([p for dd, s_, p in tr if dd.year == 2026 and s_ == 1]),
                                     pf([p for dd, s_, p in tr if dd.year == 2026 and s_ == -1]),
                                     pf([p for dd, s_, p in tr if dd.year < 2026 and s_ == 1]),
                                     pf([p for dd, s_, p in tr if dd.year < 2026 and s_ == -1])))
                if not rows:
                    print(f"  {fam:<14} {win:<5} too few trades")
                    continue
                ip, op = [r[1] for r in rows], [r[2] for r in rows]
                best = max(rows, key=lambda r: r[1])
                print(f"  {fam:<14} {win:<5} {len(rows):7d} {100 * sum(v > 1 for v in ip) / len(rows):5.0f}% {med(ip):7.2f} "
                      f"{100 * sum(v > 1 for v in op) / len(rows):5.0f}% {med(op):8.2f} {spearman(ip, op):+7.2f}  "
                      f"{best[0]} IS {best[1]:.2f} ({best[3]}) → OOS {best[2]:.2f} ({best[4]}) · IS L {med([r[7] for r in rows]):.2f} S {med([r[8] for r in rows]):.2f} · OOS L {med([r[5] for r in rows]):.2f} S {med([r[6] for r in rows]):.2f}")


if __name__ == "__main__":
    main()
