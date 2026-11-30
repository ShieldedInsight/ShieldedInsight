"""VWAP strategy lab for MES / MNQ (True Path Collective research, Nov 30 2026).

Rules were fixed before any result was seen. Every variant is reported; nothing is tuned.
Data: Yahoo continuous futures (ES=F, NQ=F) with volume; 60-minute bars Jul 2024 - now
(in-sample before 2026, out-of-sample 2026) and 5-minute bars for the last 60 days.

Common to all variants:
- VWAP = session VWAP (CME session from 18:00 ET), typical price x volume; bands use the
  volume-weighted standard deviation. Weekly / monthly VWAPs are anchored at the first
  session of the week / month.
- Signals on a bar's close; entry at the NEXT bar's open, only if it opens 10:00-15:00 ET.
- Stop / target checked bar by bar from the entry bar; a bar touching both = stop (conservative).
- Flat at the close of the last bar ending by 16:00 (1h) / 15:55 (5m). No position crosses the
  16:59-17:59 break or a weekend. At most 3 trades a day per variant, never overlapping.
- Costs: $1.55 commission per side and 1 tick slippage per side.

Usage: python3 vwap_lab.py [--symbols MES,MNQ] [--only 5m|1h]
"""
import argparse
import datetime as dt
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import truepath as T  # noqa: E402

TICK = {"MES": 0.25, "MNQ": 0.25}
PV = {"MES": 5.0, "MNQ": 2.0}
YAHOO = {"MES": "ES=F", "MNQ": "NQ=F"}


def session_id(t):
    d = t.date()
    return d + dt.timedelta(days=1) if t.hour >= 18 else d


def annotate(bars):
    """Add session / weekly / monthly VWAP and sigma to each bar."""
    out = []
    acc = {}
    for b in bars:
        t, o, h, l, c, v = b
        sid = session_id(t)
        wk = sid - dt.timedelta(days=sid.weekday())
        mo = (sid.year, sid.month)
        tp = (h + l + c) / 3.0
        vv = max(v, 1)
        row = {"t": t, "o": o, "h": h, "l": l, "c": c, "v": v, "sid": sid}
        for key, k in (("s", sid), ("w", wk), ("m", mo)):
            a = acc.get(key)
            if a is None or a[0] != k:
                a = [k, 0.0, 0.0, 0.0]
                acc[key] = a
            a[1] += vv
            a[2] += vv * tp
            a[3] += vv * tp * tp
            vw = a[2] / a[1]
            row[key + "vwap"] = vw
            if key == "s":
                row["sd"] = math.sqrt(max(a[3] / a[1] - vw * vw, 0.0))
        out.append(row)
    return out


def mins(t):
    return t.hour * 60 + t.minute


# ── signals: each returns (direction, stop, target_kind, target_value) or None ─────────
def sig_pullback(B, i, P, mtf=False, tgt="2R"):
    b = B[i]
    if i < 4 or B[i - 4]["sid"] != b["sid"]:
        return None
    for d in (1, -1):
        trend = all(d * (B[j]["c"] - B[j]["svwap"]) > 0 for j in range(i - 3, i)) and d * (b["svwap"] - B[i - 3]["svwap"]) > 0
        touch = (b["l"] <= b["svwap"]) if d == 1 else (b["h"] >= b["svwap"])
        hold = d * (b["c"] - b["svwap"]) > 0 and d * (b["c"] - b["o"]) > 0
        if trend and touch and hold:
            if mtf and not (d * (b["c"] - b["wvwap"]) > 0 and d * (b["c"] - b["mvwap"]) > 0):
                continue
            swing = min(B[j]["l"] for j in range(i - 2, i + 1)) if d == 1 else max(B[j]["h"] for j in range(i - 2, i + 1))
            stop = swing - d * P["tick"]
            if tgt == "HOD":
                day = [B[j] for j in range(i, -1, -1) if B[j]["sid"] == b["sid"]]
                ext = max(x["h"] for x in day) if d == 1 else min(x["l"] for x in day)
                return (d, stop, "level", ext)
            return (d, stop, "R", 2.0)
    return None


def sig_flip(B, i, P, state):
    """Breakout on volume (close crosses VWAP, volume >= 1.5x the last 20 bars), then a retest
    that holds within the next N bars."""
    b = B[i]
    sid = b["sid"]
    st = state.get(sid)
    # retest check first (for an armed breakout)
    if st and st["armed"]:
        d = st["d"]
        if i - st["i"] > P["flip_n"]:
            st["armed"] = False
        elif d * (b["c"] - b["svwap"]) <= 0:
            st["armed"] = False                       # closed back through: breakout failed
        else:
            touch = (b["l"] <= b["svwap"]) if d == 1 else (b["h"] >= b["svwap"])
            if touch:
                st["armed"] = False
                stop = (b["l"] if d == 1 else b["h"]) - d * P["tick"]
                return (d, stop, "R", 2.0)
    if i >= 21 and B[i - 1]["sid"] == sid:
        avgv = sum(B[j]["v"] for j in range(i - 20, i)) / 20.0
        for d in (1, -1):
            cross = d * (B[i - 1]["c"] - B[i - 1]["svwap"]) < 0 and d * (b["c"] - b["svwap"]) > 0
            if cross and b["v"] >= 1.5 * avgv and avgv > 0:
                state[sid] = {"armed": True, "d": d, "i": i}
    return None


def sig_trap(B, i, P, mtf=False):
    """Failed breakdown / breakout on closes: above, one close below, back above (long)."""
    if i < 2 or B[i - 2]["sid"] != B[i]["sid"]:
        return None
    a, m, b = B[i - 2], B[i - 1], B[i]
    for d in (1, -1):
        if d * (a["c"] - a["svwap"]) > 0 and d * (m["c"] - m["svwap"]) < 0 and d * (b["c"] - b["svwap"]) > 0:
            if mtf and not (d * (b["c"] - b["wvwap"]) > 0 and d * (b["c"] - b["mvwap"]) > 0):
                continue
            ext = min(m["l"], b["l"]) if d == 1 else max(m["h"], b["h"])
            return (d, ext - d * P["tick"], "R", 2.0)
    return None


def sig_band(B, i, P, k=2.0, rng=False):
    """Fade a close beyond VWAP +/- k sigma; stop one sigma beyond that band; target = VWAP."""
    b = B[i]
    if b["sd"] <= 0 or i < 6 or B[i - 6]["sid"] != b["sid"]:
        return None
    if rng and abs(b["svwap"] - B[i - 6]["svwap"]) > 0.5 * b["sd"]:
        return None
    for d in (1, -1):                                  # d = trade direction
        beyond = (b["c"] < b["svwap"] - k * b["sd"]) if d == 1 else (b["c"] > b["svwap"] + k * b["sd"])
        if beyond:
            stop = b["svwap"] - d * (k + 1) * b["sd"]
            return (d, stop, "level", b["svwap"])
    return None


VARIANTS = [
    ("1 Pullback · 2R", lambda B, i, P, s: sig_pullback(B, i, P)),
    ("1 Pullback · day high/low", lambda B, i, P, s: sig_pullback(B, i, P, tgt="HOD")),
    ("2 Breakout & flip · 2R", lambda B, i, P, s: sig_flip(B, i, P, s)),
    ("3 Reclaim / trap · 2R", lambda B, i, P, s: sig_trap(B, i, P)),
    ("4 Band fade 2SD", lambda B, i, P, s: sig_band(B, i, P, 2.0)),
    ("4 Band fade 3SD", lambda B, i, P, s: sig_band(B, i, P, 3.0)),
    ("4 Band fade 2SD · flat VWAP", lambda B, i, P, s: sig_band(B, i, P, 2.0, True)),
    ("4 Band fade 3SD · flat VWAP", lambda B, i, P, s: sig_band(B, i, P, 3.0, True)),
    ("5 Pullback + weekly & monthly VWAP", lambda B, i, P, s: sig_pullback(B, i, P, mtf=True)),
    ("5 Trap + weekly & monthly VWAP", lambda B, i, P, s: sig_trap(B, i, P, mtf=True)),
]


def run(B, P, sig, max_day=3):
    trades, state = [], {}
    i, n = 0, len(B)
    per_day = {}
    while i < n - 1:
        s = sig(B, i, P, state)
        nb = B[i + 1]
        if not s or nb["sid"] != B[i]["sid"] or not (10 * 60 <= mins(nb["t"]) < 15 * 60) or per_day.get(nb["sid"], 0) >= max_day:
            i += 1
            continue
        d, stop, kind, val = s
        e = nb["o"]
        risk = d * (e - stop)
        if risk <= P["tick"]:
            i += 1
            continue
        tgt = e + d * val * risk if kind == "R" else val
        if d * (tgt - e) <= 0:
            i += 1
            continue
        j = i + 1
        x = None
        while j < n and B[j]["sid"] == nb["sid"]:
            c = B[j]
            if mins(c["t"]) + P["bar"] > P["flat"]:
                x = B[j - 1]["c"]
                j -= 1
                break
            hit_s = c["l"] <= stop if d == 1 else c["h"] >= stop
            hit_t = c["h"] >= tgt if d == 1 else c["l"] <= tgt
            if hit_s:
                x = stop if j > i + 1 or d * (c["o"] - stop) > 0 else c["o"]
                x = min(x, c["o"]) if d == 1 else max(x, c["o"])
                break
            if hit_t:
                x = tgt
                break
            j += 1
        if x is None:
            j = min(j, n - 1)
            x = B[j]["c"]
        pts = d * (x - e) - P["cost_pts"]
        trades.append({"date": nb["sid"], "d": d, "pts": pts, "R": pts / risk})
        per_day[nb["sid"]] = per_day.get(nb["sid"], 0) + 1
        i = max(j, i + 1)
    return trades


def summary(tr):
    n = len(tr)
    if n == 0:
        return "   0 trades"
    p = [t["pts"] for t in tr]
    m = sum(p) / n
    sdv = math.sqrt(sum((x - m) ** 2 for x in p) / (n - 1)) if n > 1 else 0
    tstat = m / (sdv / math.sqrt(n)) if sdv else 0
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    pf = g / lo if lo else float("inf")
    win = 100 * sum(x > 0 for x in p) / n
    return f"{n:4d} tr · {m:+6.2f} pts · {sum(t['R'] for t in tr) / n:+.3f} R · PF {pf:4.2f} · t {tstat:+5.2f} · win {win:3.0f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="MES,MNQ")
    ap.add_argument("--only", choices=["1h", "5m"])
    a = ap.parse_args()
    for sym in a.symbols.split(","):
        for tf, rng, bar, flat, flip_n in (("1h", "730d", 60, 16 * 60, 3), ("5m", "60d", 5, 15 * 60 + 55, 6)):
            if a.only and a.only != tf:
                continue
            raw = T.fetch_bars(YAHOO[sym], "60m" if tf == "1h" else "5m", rng)
            B = annotate(raw)
            cost = 2 * (1.55 / PV[sym] + TICK[sym])
            P = {"tick": TICK[sym], "bar": bar, "flat": flat, "cost_pts": cost, "flip_n": flip_n}
            print(f"\n{sym} · {tf} · {B[0]['t']:%Y-%m-%d} – {B[-1]['t']:%Y-%m-%d} · costs {cost:.2f} pts a trade")
            for name, sig in VARIANTS:
                tr = run(B, P, sig)
                print(f"  {name:<36} all  {summary(tr)}")
                if tf == "1h":
                    for lab, f in (("2024", lambda t: t["date"].year == 2024), ("2025", lambda t: t["date"].year == 2025),
                                   ("2026 OOS", lambda t: t["date"].year == 2026)):
                        print(f"  {'':<36} {lab:<8} {summary([t for t in tr if f(t)])}")


if __name__ == "__main__":
    main()
