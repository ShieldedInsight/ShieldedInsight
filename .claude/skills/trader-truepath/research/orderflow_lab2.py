"""Order-flow lab, batch 2 (Dec 2 2026): order flow as a separate strategy or as a different kind of confluence.
NQ research dataset (1-minute, aggressor delta), treated as MNQ. DESIGN to 2025-07-09, CHECK once after.
Grid fixed before running (16 configs; one trade a day; flat 15:55; costs $1.55 + 1 tick per side):
  O1 Overnight-flow side   ORB (09:00-10:00 range, first break on the side, stop order at the edge, stop at the
                           other edge) with side = sign of the OVERNIGHT net delta (18:00 -> 09:00) | candle AND
                           overnight delta agree; target {1.5, 3}R
  O2 Delta divergence      after 10:30, price makes a new RTH (09:30-) high but RTH cumulative delta is below its
                           value at the previous high -> short at the next open (mirror at lows); stop one tick
                           beyond the new extreme (min 8 ticks); target {RTH VWAP, 1.5R}
  O3 Flow trend day        at 11:00, RTH cumulative delta z-score (vs the same time on the prior 20 days) >= z and
                           price on the same side of RTH VWAP -> limit at VWAP until 14:30 (first touch); stop
                           0.5 x the RTH range so far beyond the entry; z {1, 1.5} x target {1, 1.5}R
  O4 Band exhaustion       5-minute close beyond RTH VWAP +/- 2 sigma with that bar's delta AGAINST the move -> fade
                           at the next open; stop one tick beyond the bar (min 8 ticks); target {VWAP +/- 1 sigma, VWAP}
  O5 Late continuation     at 14:00, price above RTH VWAP, RTH cumulative delta > 0 and price in the top quarter of
                           the day's range -> long at 14:00 (mirror short); stop at VWAP; target {1R, 15:55}
Usage: python -I orderflow_lab2.py <repo_dir>"""
import itertools
import math
import os
import statistics
import sys

import pandas as pd

PV, TICK = 2.0, 0.25
COST = 2 * (1.55 + TICK * PV) / PV
CUT = pd.Timestamp("2025-07-10").date()


def load(repo):
    d = pd.concat(pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                                  columns=["ts", "open", "high", "low", "close", "volume", "delta", "sess", "partial_sess"])
                  for s in ("dev", "oot"))
    d = d[~d.partial_sess].set_index("ts").sort_index()
    if os.environ.get("OF_PROXY") == "dir":     # 1-minute candle proxy: +volume up bar, -volume down bar
        d["delta"] = (d.close > d.open) * d.volume - (d.close < d.open) * d.volume
    b = d.resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                             "volume": "sum", "delta": "sum", "sess": "first"}).dropna(subset=["open"])
    S = {}
    for t, o, h, l_, c, v, dl, s in zip(b.index, b.open, b.high, b.low, b.close, b.volume, b.delta, b.sess):
        S.setdefault(pd.Timestamp(s).date(), []).append((t.hour * 60 + t.minute, o, h, l_, c, v, dl))
    out = {}
    for s, bars in sorted(S.items()):
        on = [x for x in bars if x[0] >= 18 * 60 or x[0] < 9 * 60]
        day = [x for x in bars if 9 * 60 <= x[0] < 16 * 60]
        if len(day) >= 80 and len(on) >= 100:
            out[s] = (on, day)
    return out


def vwap_series(rth):
    cv = cpv = cpv2 = cd = 0.0
    out = []
    for x in rth:
        tp = (x[2] + x[3] + x[4]) / 3
        v = max(x[5], 1)
        cv += v
        cpv += v * tp
        cpv2 += v * tp * tp
        cd += x[6]
        vw = cpv / cv
        out.append((vw, math.sqrt(max(cpv2 / cv - vw * vw, 0)), cd))
    return out


def finish(after, j0, d, e, s, t, stop_only_first):
    risk = d * (e - s)
    if risk <= TICK or (t is not None and d * (t - e) <= 0):
        return None
    for j in range(j0, len(after)):
        x = after[j]
        if (x[3] <= s) if d == 1 else (x[2] >= s):
            return (d, d * ((s if (j == j0 or d * (x[1] - s) > 0) else x[1]) - e) - COST, risk)
        if t is not None and not (stop_only_first and j == j0) and ((x[2] >= t) if d == 1 else (x[3] <= t)):
            return (d, d * (t - e) - COST, risk)
    return (d, d * (after[-1][4] - e) - COST, risk)


def o1(on, day, rule, k):
    orb = [x for x in day if x[0] < 10 * 60]
    after = [x for x in day if 10 * 60 <= x[0] < 15 * 60 + 55]
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    ond = sum(x[6] for x in on)
    cs = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    fs = 1 if ond > 0 else -1 if ond < 0 else 0
    side = fs if rule == "overnight" else (cs if cs == fs else 0)
    if not side:
        return None
    edge = hi if side == 1 else lo
    for j, x in enumerate(after):
        if x[0] >= 15 * 60:
            return None
        up, dn = x[2] >= hi, x[3] <= lo
        if up or dn:
            if (up and dn) or (1 if up else -1) != side:
                return None
            e = max(edge, x[1]) if side == 1 else min(edge, x[1])
            s = lo if side == 1 else hi
            return finish(after, j, side, e, s, e + side * k * abs(e - s), True)
    return None


def o2(day, tgt):
    rth = [x for x in day if x[0] >= 9 * 60 + 30 and x[0] < 15 * 60 + 55]
    vs = vwap_series(rth)
    hi = lo = None
    hi_cd = lo_cd = None
    for j, x in enumerate(rth[:-1]):
        vw, sd, cd = vs[j]
        if hi is None:
            hi, lo, hi_cd, lo_cd = x[2], x[3], cd, cd
            continue
        if x[0] >= 10 * 60 + 30 and x[0] < 15 * 60:
            for d, new, ref in ((-1, x[2] > hi, hi_cd), (1, x[3] < lo, lo_cd)):
                if new and ((d == -1 and cd < ref) or (d == 1 and cd > ref)):
                    e = rth[j + 1][1]
                    ext = x[2] if d == -1 else x[3]
                    s = ext - d * TICK
                    if d * (e - s) < 8 * TICK:
                        s = e - d * 8 * TICK
                    t = vw if tgt == "vwap" else e + d * 1.5 * abs(e - s)
                    return finish(rth, j + 1, d, e, s, t, False)
        if x[2] > hi:
            hi, hi_cd = x[2], cd
        if x[3] < lo:
            lo, lo_cd = x[3], cd
    return None


def o3(day, z, k, hist):
    rth = [x for x in day if x[0] >= 9 * 60 + 30 and x[0] < 15 * 60 + 55]
    vs = vwap_series(rth)
    i11 = next((j for j, x in enumerate(rth) if x[0] >= 11 * 60), None)
    if i11 is None or len(hist) < 20:
        return None, vs[i11 - 1][2] if i11 else None
    cd = vs[i11 - 1][2]
    m, s = statistics.mean(hist[-20:]), statistics.stdev(hist[-20:])
    zz = (cd - m) / s if s else 0
    px, vw = rth[i11 - 1][4], vs[i11 - 1][0]
    d = 1 if (zz >= z and px > vw) else -1 if (zz <= -z and px < vw) else 0
    if not d:
        return None, cd
    rng = max(x[2] for x in rth[:i11]) - min(x[3] for x in rth[:i11])
    for j in range(i11, len(rth)):
        x = rth[j]
        if x[0] >= 14 * 60 + 30:
            return None, cd
        lvl = vs[j - 1][0]
        if (x[3] <= lvl) if d == 1 else (x[2] >= lvl):
            e = min(lvl, x[1]) if d == 1 else max(lvl, x[1])
            sl = e - d * 0.5 * rng
            return finish(rth, j, d, e, sl, e + d * k * 0.5 * rng, True), cd
    return None, cd


def o4(day, tgt):
    rth = [x for x in day if x[0] >= 9 * 60 + 30 and x[0] < 15 * 60 + 55]
    vs = vwap_series(rth)
    for j, x in enumerate(rth[:-1]):
        if j < 6 or x[0] >= 15 * 60:
            continue
        vw, sd, _ = vs[j]
        for d, beyond in ((-1, x[4] > vw + 2 * sd), (1, x[4] < vw - 2 * sd)):
            if beyond and x[6] * d > 0:                     # delta against the move (sellers on the up move)
                e = rth[j + 1][1]
                s = (x[2] if d == -1 else x[3]) - d * TICK
                if d * (e - s) < 8 * TICK:
                    s = e - d * 8 * TICK
                t = (vw - d * sd) if tgt == "1sd" else vw
                t = vw + sd if (tgt == "1sd" and d == -1) else (vw - sd if tgt == "1sd" else vw)
                return finish(rth, j + 1, d, e, s, t, False)
    return None


def o5(day, tgt):
    rth = [x for x in day if x[0] >= 9 * 60 + 30 and x[0] < 15 * 60 + 55]
    vs = vwap_series(rth)
    i14 = next((j for j, x in enumerate(rth) if x[0] >= 14 * 60), None)
    if not i14:
        return None
    vw, _, cd = vs[i14 - 1]
    px = rth[i14 - 1][4]
    hi, lo = max(x[2] for x in rth[:i14]), min(x[3] for x in rth[:i14])
    pos = (px - lo) / (hi - lo) if hi > lo else 0.5
    d = 1 if (px > vw and cd > 0 and pos >= 0.75) else -1 if (px < vw and cd < 0 and pos <= 0.25) else 0
    if not d:
        return None
    e = rth[i14][1]
    return finish(rth, i14, d, e, vw, (e + d * abs(e - vw)) if tgt == "1R" else None, False)


def st(p, R):
    n = len(p)
    if n < 5:
        return f"{n} trades"
    m, s = statistics.mean(p), statistics.stdev(p)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return (f"{n:4d} tr · win {100 * sum(x > 0 for x in p) / n:3.0f}% · avg {statistics.mean(R):+.3f}R · {m * PV:+7.2f} $/ct · "
            f"PF {g / lo if lo else 0:4.2f} · t {m / (s / math.sqrt(n)) if s else 0:+5.2f}")


def main():
    S = load(sys.argv[1])
    days = list(S)
    configs = {}
    for rule, k in itertools.product(("overnight", "candle+overnight"), (1.5, 3.0)):
        configs[f"O1 side={rule} · {k}R"] = lambda on, day, h, rule=rule, k=k: o1(on, day, rule, k)
    for t in ("vwap", "1.5R"):
        configs[f"O2 delta divergence · {t}"] = lambda on, day, h, t=t: o2(day, t)
    for z, k in itertools.product((1.0, 1.5), (1.0, 1.5)):
        configs[f"O3 flow trend day z{z} · {k}R"] = lambda on, day, h, z=z, k=k: o3(day, z, k, h)[0]
    for t in ("1sd", "vwap"):
        configs[f"O4 band exhaustion · {t}"] = lambda on, day, h, t=t: o4(day, t)
    for t in ("1R", "EOD"):
        configs[f"O5 late continuation · {t}"] = lambda on, day, h, t=t: o5(day, t)
    rows = []
    for name, f in configs.items():
        hist, tr = [], {}
        for d in days:
            on, day = S[d]
            r = f(on, day, hist)
            _, cd11 = o3(day, 9, 1, hist) if name.startswith("O3") else (None, None)
            if name.startswith("O3") and cd11 is not None:
                hist.append(cd11)
            if r:
                tr[d] = r
        dev = [t for d, t in tr.items() if d < CUT]
        oot = [t for d, t in tr.items() if d >= CUT]
        yrs = sorted({d.year for d in tr if d < CUT})
        ypos = sum(1 for y in yrs if sum(t[1] for d, t in tr.items() if d.year == y and d < CUT) > 0)
        p = [t[1] for t in dev]
        ok = len(p) > 4
        m, sd = (statistics.mean(p), statistics.stdev(p)) if ok else (0, 1)
        g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
        rows.append(dict(name=name, dev=dev, oot=oot, ypos=ypos, ny=len(yrs), t=m / (sd / math.sqrt(len(p))) if ok and sd else 0, pf=g / lo if lo else 0))
    rows.sort(key=lambda r: -r["t"])
    print(f"MNQ order-flow lab 2 · DESIGN {days[0]} – 2025-07-09 · CHECK 2025-07-10 – {days[-1]} · {len(rows)} configs")
    for r in rows:
        print(f"  {r['name']:<36} {st([t[1] for t in r['dev']], [t[1] / t[2] for t in r['dev']])} · years + {r['ypos']}/{r['ny']}")
    extra = [x for x in sys.argv[2:]]
    if extra:                                    # declared extra candidates, checked once (Dec 2: O3 z1.5)
        print("\nDECLARED EXTRA CANDIDATES → CHECK, looked at once:")
        for r in rows:
            if any(r["name"].startswith(x) for x in extra):
                print(f"  {r['name']:<36} design {st([t[1] for t in r['dev']], [t[1] / t[2] for t in r['dev']])}")
                print(f"  {'':<36} check  {st([t[1] for t in r['oot']], [t[1] / t[2] for t in r['oot']])}")
        return
    short = [r for r in rows if r["pf"] > 1 and r["ypos"] >= 4][:3]
    print("\nSHORTLIST (top 3 by design t, PF > 1, 4+ of 6 years positive) → CHECK, looked at once:")
    if not short:
        print("  none qualifies")
    for r in short:
        print(f"  {r['name']:<36} design {st([t[1] for t in r['dev']], [t[1] / t[2] for t in r['dev']])}")
        print(f"  {'':<36} check  {st([t[1] for t in r['oot']], [t[1] / t[2] for t in r['oot']])}")


if __name__ == "__main__":
    main()
