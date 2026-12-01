"""VWAP robustness grid (Dec 1 2026): every setup across stops x targets x filters x session
windows, on MES / MNQ / MBT, hourly Jul 2024 - Nov 2026 (in-sample before 2026, out-of-sample 2026).

Grid fixed before running:
  trend setups (pullback, breakout & flip, reclaim / trap):
    stop   : signal bar extreme | 3-bar swing | 0.5 ATR | 1.0 ATR | VWAP -/+ 0.5 sigma | VWAP -/+ 1 sigma
    target : 1R | 1.5R | 2R | 3R | the 1-sigma band on the trade side | session high / low | none (end of day)
    filter : none | weekly VWAP agrees | weekly + monthly VWAP agree
  band fade:
    entry  : close beyond 1.5 | 2 | 2.5 | 3 sigma
    stop   : 0.5 sigma beyond the entry band | 1 sigma beyond | 1 ATR from entry
    target : VWAP | halfway to VWAP | the 1-sigma band
  window   : RTH (entries 10:00-15:00, flat 15:55) | full session (entries 18:00-16:30, flat 16:55)
Fills as in vwap_lab.py: signal on the close, entry at the next open, a bar touching stop and
target = stop, costs in, at most 3 trades a day, flat before the 16:59 break.

Reported per setup x market x window: the share of configurations profitable after costs, the
median profit factor in- and out-of-sample, and the rank correlation between a configuration's
in-sample and out-of-sample profit factor (does picking on the past help?)."""
import itertools
import math
import sys
import vwap_lab as L

L.YAHOO["MBT"], L.PV["MBT"], L.TICK["MBT"] = "BTC=F", 0.1, 5.0
COMM = {"MES": 1.55, "MNQ": 1.55, "MBT": 2.50}
SLIP = {"MES": 1, "MNQ": 1, "MBT": 2}
WINDOWS = {"RTH": (960, 1260, 1315), "full": (0, 1350, 1375)}   # minutes after 18:00: entry from, entry to, flat at


def rel(t):
    return (t.hour * 60 + t.minute - 1080) % 1440


def add_atr(B, n=14):
    trs = []
    for i, b in enumerate(B):
        pc = B[i - 1]["c"] if i else b["c"]
        trs.append(max(b["h"] - b["l"], abs(b["h"] - pc), abs(b["l"] - pc)))
        w = trs[-n:]
        b["atr"] = sum(w) / len(w)


# ── raw setup signals: (direction, structural extreme) ────────────────────────
def raw_pullback(B, i, st):
    b = B[i]
    if i < 4 or B[i - 4]["sid"] != b["sid"]:
        return None
    for d in (1, -1):
        trend = all(d * (B[j]["c"] - B[j]["svwap"]) > 0 for j in range(i - 3, i)) and d * (b["svwap"] - B[i - 3]["svwap"]) > 0
        touch = b["l"] <= b["svwap"] if d == 1 else b["h"] >= b["svwap"]
        if trend and touch and d * (b["c"] - b["svwap"]) > 0 and d * (b["c"] - b["o"]) > 0:
            return d, (b["l"] if d == 1 else b["h"])
    return None


def raw_trap(B, i, st):
    if i < 2 or B[i - 2]["sid"] != B[i]["sid"]:
        return None
    a, m, b = B[i - 2], B[i - 1], B[i]
    for d in (1, -1):
        if d * (a["c"] - a["svwap"]) > 0 and d * (m["c"] - m["svwap"]) < 0 and d * (b["c"] - b["svwap"]) > 0:
            return d, (min(m["l"], b["l"]) if d == 1 else max(m["h"], b["h"]))
    return None


def raw_flip(B, i, st):
    b = B[i]
    sid = b["sid"]
    s = st.get(sid)
    out = None
    if s and s["armed"]:
        d = s["d"]
        if i - s["i"] > s["n"] or d * (b["c"] - b["svwap"]) <= 0:
            s["armed"] = False
        elif (b["l"] <= b["svwap"]) if d == 1 else (b["h"] >= b["svwap"]):
            s["armed"] = False
            out = (d, b["l"] if d == 1 else b["h"])
    if i >= 21 and B[i - 1]["sid"] == sid:
        avgv = sum(B[j]["v"] for j in range(i - 20, i)) / 20.0
        for d in (1, -1):
            if avgv > 0 and b["v"] >= 1.5 * avgv and d * (B[i - 1]["c"] - B[i - 1]["svwap"]) < 0 and d * (b["c"] - b["svwap"]) > 0:
                st[sid] = {"armed": True, "d": d, "i": i, "n": st.get("_n", 3)}
    return out


RAW = {"Pullback": raw_pullback, "Breakout & flip": raw_flip, "Reclaim / trap": raw_trap}
STOPS = ["bar", "swing3", "atr0.5", "atr1", "vwap0.5s", "vwap1s"]
TARGETS = ["1R", "1.5R", "2R", "3R", "band1", "dayext", "eod"]
FILTERS = ["none", "w", "wm"]


def trend_signal(raw, stop, tgt, flt):
    def f(B, i, st):
        r = raw(B, i, st)
        if not r:
            return None
        d, ext = r
        b = B[i]
        if "w" in flt and d * (b["c"] - b["wvwap"]) <= 0:
            return None
        if "m" in flt and d * (b["c"] - b["mvwap"]) <= 0:
            return None
        tick = st["_tick"]
        if stop == "bar":
            s = ext - d * tick
        elif stop == "swing3":
            s = (min(B[j]["l"] for j in range(i - 2, i + 1)) if d == 1 else max(B[j]["h"] for j in range(i - 2, i + 1))) - d * tick
        elif stop.startswith("atr"):
            s = b["c"] - d * float(stop[3:]) * b["atr"]
        else:
            s = b["svwap"] - d * float(stop[4:-1]) * b["sd"]
        if tgt.endswith("R"):
            return (d, s, "R", float(tgt[:-1]))
        if tgt == "band1":
            return (d, s, "level", b["svwap"] + d * b["sd"])
        if tgt == "dayext":
            day = [B[j] for j in range(i, max(-1, i - 400), -1) if B[j]["sid"] == b["sid"]]
            return (d, s, "level", max(x["h"] for x in day) if d == 1 else min(x["l"] for x in day))
        return (d, s, "eod", None)
    return f


def band_signal(k, stop, tgt):
    def f(B, i, st):
        b = B[i]
        if b["sd"] <= 0 or i < 6 or B[i - 6]["sid"] != b["sid"]:
            return None
        for d in (1, -1):
            if (b["c"] < b["svwap"] - k * b["sd"]) if d == 1 else (b["c"] > b["svwap"] + k * b["sd"]):
                band = b["svwap"] - d * k * b["sd"]
                s = band - d * 0.5 * b["sd"] if stop == "0.5s" else band - d * b["sd"] if stop == "1s" else b["c"] - d * b["atr"]
                lvl = b["svwap"] if tgt == "vwap" else (b["c"] + b["svwap"]) / 2 if tgt == "half" else b["svwap"] - d * b["sd"]
                return (d, s, "level", lvl)
        return None
    return f


def run(B, sig, P, win):
    e0, e1, flat = WINDOWS[win]
    trades, st, per_day = [], {"_tick": P["tick"], "_n": 3}, {}
    i, n = 0, len(B)
    while i < n - 1:
        s = sig(B, i, st)
        nb = B[i + 1]
        if not s or nb["sid"] != B[i]["sid"] or not (e0 <= rel(nb["t"]) < e1) or per_day.get(nb["sid"], 0) >= 3:
            i += 1
            continue
        d, stop, kind, val = s
        e = nb["o"]
        risk = d * (e - stop)
        if risk <= P["tick"]:
            i += 1
            continue
        tgt = e + d * val * risk if kind == "R" else (val if kind == "level" else None)
        if tgt is not None and d * (tgt - e) <= 0:
            i += 1
            continue
        j, x = i + 1, None
        while j < n and B[j]["sid"] == nb["sid"]:
            c = B[j]
            if rel(c["t"]) + P["bar"] > flat:
                x, j = B[j - 1]["c"], j - 1
                break
            if (c["l"] <= stop) if d == 1 else (c["h"] >= stop):
                x = min(stop, c["o"]) if d == 1 else max(stop, c["o"])
                break
            if tgt is not None and ((c["h"] >= tgt) if d == 1 else (c["l"] <= tgt)):
                x = tgt
                break
            j += 1
        if x is None:
            j = min(j, n - 1)
            x = B[j]["c"]
        trades.append((nb["sid"], d * (x - e) - P["cost"]))
        per_day[nb["sid"]] = per_day.get(nb["sid"], 0) + 1
        i = max(j, i + 1)
    return trades


def pf(p):
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return g / lo if lo else (9.99 if g else 1.0)


def spearman(a, b):
    def rk(v):
        o = sorted(range(len(v)), key=lambda k: v[k])
        r = [0] * len(v)
        for pos, k in enumerate(o):
            r[k] = pos
        return r
    ra, rb = rk(a), rk(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va, vb = math.sqrt(sum((x - ma) ** 2 for x in ra)), math.sqrt(sum((y - mb) ** 2 for y in rb))
    return cov / (va * vb) if va and vb else 0.0


def med(v):
    v = sorted(v)
    return v[len(v) // 2] if v else float("nan")


def main():
    detail = {}
    for sym in sys.argv[1].split(","):
        B = L.annotate(L.T.fetch_bars(L.YAHOO[sym], "60m", "730d"))
        add_atr(B)
        P = {"tick": L.TICK[sym], "bar": 60, "cost": 2 * (COMM[sym] / L.PV[sym] + SLIP[sym] * L.TICK[sym])}
        print(f"\n{sym} · 1h · {B[0]['t']:%Y-%m-%d} – {B[-1]['t']:%Y-%m-%d}")
        print(f"  {'setup':<16} {'window':<5} {'configs':>7} {'IS>1':>6} {'IS med PF':>9} {'OOS>1':>6} {'OOS med PF':>10} {'IS→OOS rank r':>13}  best-IS config → its OOS")
        grids = {name: [(f"{s}/{t}/{f}", trend_signal(fn, s, t, f)) for s, t, f in itertools.product(STOPS, TARGETS, FILTERS)] for name, fn in RAW.items()}
        grids["Band fade"] = [(f"{k}s/{s}/{t}", band_signal(k, s, t)) for k, s, t in itertools.product([1.5, 2.0, 2.5, 3.0], ["0.5s", "1s", "atr"], ["vwap", "half", "band1"])]
        for name, cfgs in grids.items():
            for win in WINDOWS:
                rows = []
                for lab, sig in cfgs:
                    tr = run(B, sig, P, win)
                    is_ = [p for d, p in tr if d.year < 2026]
                    oos = [p for d, p in tr if d.year == 2026]
                    if len(is_) >= 30 and len(oos) >= 10:
                        rows.append((lab, pf(is_), pf(oos), len(is_), len(oos)))
                if not rows:
                    print(f"  {name:<16} {win:<5} too few trades")
                    continue
                ip, op = [r[1] for r in rows], [r[2] for r in rows]
                best = max(rows, key=lambda r: r[1])
                print(f"  {name:<16} {win:<5} {len(rows):7d} {100 * sum(x > 1 for x in ip) / len(rows):5.0f}% {med(ip):9.2f} "
                      f"{100 * sum(x > 1 for x in op) / len(rows):5.0f}% {med(op):10.2f} {spearman(ip, op):+13.2f}  "
                      f"{best[0]} IS {best[1]:.2f} ({best[3]}) → OOS {best[2]:.2f} ({best[4]})")
                detail[(sym, name, win)] = rows
    return detail


if __name__ == "__main__":
    D = main()
    # stop x target table for the trap (median over the three filters), RTH and full session
    for (sym, name, win), rows in D.items():
        if name != "Reclaim / trap":
            continue
        print(f"\n{sym} · Reclaim / trap · {win} · PF in-sample / out-of-sample (median over filters)")
        print("  stop \\ target " + "".join(f"{t:>13}" for t in TARGETS))
        for s in STOPS:
            line = f"  {s:<14}"
            for t in TARGETS:
                c = [r for r in rows if r[0].startswith(f"{s}/{t}/")]
                line += f"{med([r[1] for r in c]):6.2f}/{med([r[2] for r in c]):<6.2f}" if c else f"{'—':>13}"
            print(line)
