"""LuxAlgo Smart Money Concepts (CC BY-NC-SA 4.0, (c) LuxAlgo) - structure logic ported bar-for-bar for research
(Dec 10 2026), then pre-registered strategy tests on 15-year 5-minute NQ (MNQ) and ES (MES) data.

Ported exactly from the indicator (defaults): leg(size) pivots, swing size 50 / internal size 5, BOS / CHoCH when the CLOSE
crosses the last unbroken pivot, internal break needs internal pivot != swing pivot, internal order blocks = the bar with the
lowest parsed low (bullish) / highest parsed high (bearish) between the broken pivot and the break bar, parsed by the
ATR(200) high-volatility swap, mitigation on High/Low.

S1  Internal structure break -> order-block trade (one position at a time, max 3 entries a day, entries 09:30-15:00 ET,
    flat 15:55, stop 1 tick beyond the far side of the new order block; skip if risk < 0.5 x ATR(14) on 5-min).
    Grid (12 cells): entry {retest: limit at the OB's near edge, valid until mitigated / opposite internal break / 15:00;
    market: next bar's open} x swing-trend filter {off, swing bias must agree} x target {1.5R, 2R, 3R}.
    Both BOS and CHoCH count. Same-bar stop and target = stop.
S2  SMC bias as a filter on the locked MNQ ORB: take the ORB only if, at the 09:55 bar's close, {swing bias, internal bias,
    both} agree with the ORB side. 3 cells.
Protocol: in-sample 2010-2018, out-of-sample 2019-2026, sub-periods 2010-13 / 2014-18 / 2019-22 / 2023-26.
Costs per round trip: MNQ $4.10 base / $5.10 stress; MES $5.60 / $8.10.
Pass S1 (absolute): OOS PF >= 1.25 base and >= 1.10 stress; net > 0 every sub-period; >= 2/3 in-sample cells PF > 1;
chosen cell in-sample t >= 2.6; >= 100 OOS trades. Pass S2: relative criteria of h1h4_lab.evaluate.
Usage: python smc_lab.py <data_dir>"""
import math
import os
import statistics
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1h4_lab as H  # noqa: E402

SPEC = {"MNQ": dict(f="nq_5m.parquet", pv=2.0, base=4.10, stress=5.10),
        "MES": dict(f="es_5m.parquet", pv=5.0, base=5.60, stress=8.10)}
TICK = 0.25
IS_END = 2018
SUBS = H.SUBS


class Pivot:
    __slots__ = ("lvl", "last", "crossed", "idx")

    def __init__(self):
        self.lvl = math.nan
        self.last = math.nan
        self.crossed = False
        self.idx = 0


def load(path):
    d = pd.read_parquet(path)
    t = d.ts.dt.tz_localize(None)
    return t, d.open.to_numpy(float), d.high.to_numpy(float), d.low.to_numpy(float), d.close.to_numpy(float)


def rma(x, n):
    out = np.full(len(x), np.nan)
    s = np.nanmean(x[:n])
    out[n - 1] = s
    a = 1.0 / n
    for i in range(n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def smc(O, Hh, L, C):
    """Returns per-bar events and state: swing bias, internal bias, internal breaks with their order blocks."""
    n = len(C)
    pc = np.r_[C[0], C[:-1]]
    tr = np.maximum(Hh - L, np.maximum(np.abs(Hh - pc), np.abs(L - pc)))
    atr200 = rma(tr, 200)
    hv = (Hh - L) >= 2 * atr200
    hv = np.where(np.isnan(atr200), False, hv)
    pH = np.where(hv, L, Hh)
    pL = np.where(hv, Hh, L)

    def legs(size):
        rmax = pd.Series(Hh).rolling(size).max().to_numpy()
        rmin = pd.Series(L).rolling(size).min().to_numpy()
        leg = np.zeros(n, dtype=np.int8)
        cur = 0
        for i in range(size, n):
            if Hh[i - size] > rmax[i]:
                cur = 0
            elif L[i - size] < rmin[i]:
                cur = 1
            leg[i] = cur
        return leg

    legS, legI = legs(50), legs(5)
    sH, sL, iH, iL = Pivot(), Pivot(), Pivot(), Pivot()
    sBias = iBias = 0
    prev = {"iH": math.nan, "iL": math.nan, "sH": math.nan, "sL": math.nan}
    obs = []                                   # internal order blocks: [top, bottom, bias, raw_high, raw_low]
    sbias = np.zeros(n, dtype=np.int8)
    ibias = np.zeros(n, dtype=np.int8)
    brk = [None] * n                           # (dir, tag, ob_top, ob_bottom) for internal breaks
    alive = [None] * n                         # ids of OBs still alive at bar end (only needed for retest validity)
    ob_id = 0
    mitigated_at = {}
    for i in range(n):
        for leg, size, ph, pl in ((legS, 50, sH, sL), (legI, 5, iH, iL)):
            if i >= 1 and leg[i] != leg[i - 1]:
                if leg[i] == 1:                # start of bullish leg -> pivot low
                    pl.last, pl.lvl, pl.crossed, pl.idx = pl.lvl, L[i - size], False, i - size
                else:
                    ph.last, ph.lvl, ph.crossed, ph.idx = ph.lvl, Hh[i - size], False, i - size
        # displayStructure(internal=True), then swing
        for internal in (True, False):
            ph, pl = (iH, iL) if internal else (sH, sL)
            kH, kL = ("iH", "iL") if internal else ("sH", "sL")
            bias = iBias if internal else sBias
            extraB = (iH.lvl != sH.lvl) if internal else True
            lv, lp = ph.lvl, prev[kH]
            xo = i > 0 and C[i] > lv and C[i - 1] <= lp
            prev[kH] = lv
            if xo and not ph.crossed and extraB:
                tag = "CHoCH" if bias == -1 else "BOS"
                ph.crossed = True
                bias = 1
                if internal:
                    seg = pL[ph.idx:i]
                    if len(seg):
                        j = ph.idx + int(np.argmin(seg))
                        top, bot = max(pH[j], pL[j]), min(pH[j], pL[j])
                        ob_id += 1
                        obs.insert(0, [top, bot, 1, pH[j], pL[j], ob_id])
                        brk[i] = (1, tag, top, bot, ob_id)
            extraS = (iL.lvl != sL.lvl) if internal else True
            lv, lp = pl.lvl, prev[kL]
            xu = i > 0 and C[i] < lv and C[i - 1] >= lp
            prev[kL] = lv
            if xu and not pl.crossed and extraS:
                tag = "CHoCH" if bias == 1 else "BOS"
                pl.crossed = True
                bias = -1
                if internal:
                    seg = pH[pl.idx:i]
                    if len(seg):
                        j = pl.idx + int(np.argmax(seg))
                        top, bot = max(pH[j], pL[j]), min(pH[j], pL[j])
                        ob_id += 1
                        obs.insert(0, [top, bot, -1, pH[j], pL[j], ob_id])
                        brk[i] = (-1, tag, top, bot, ob_id)
            if internal:
                iBias = bias
            else:
                sBias = bias
        # deleteOrderBlocks(internal) - High/Low mitigation on the raw stored barHigh / barLow
        keep = []
        for ob in obs:
            if (ob[2] == -1 and Hh[i] > ob[3]) or (ob[2] == 1 and L[i] < ob[4]):
                mitigated_at[ob[5]] = i
            else:
                keep.append(ob)
        obs = keep[:100]
        sbias[i], ibias[i] = sBias, iBias
    return dict(sbias=sbias, ibias=ibias, brk=brk, mit=mitigated_at)


def stats(p):
    n = len(p)
    if n < 2:
        return dict(n=n, pf=float("nan"), net=sum(p), avg=float("nan"), t=float("nan"), dd=0.0)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    eq = pk = dd = 0.0
    for x in p:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    sd = statistics.stdev(p)
    return dict(n=n, pf=g / lo if lo else float("inf"), net=sum(p), avg=statistics.mean(p), t=statistics.mean(p) / (sd / math.sqrt(n)) if sd else 0, dd=dd)


def fmt(s):
    return f"n {s['n']:5d} · PF {s['pf']:.2f} · ${s['avg']:+6.2f}/trade · net ${s['net']:+9,.0f} · t {s['t']:+.2f} · maxDD ${s['dd']:,.0f}"


def simulate(T, O, Hh, L, C, S, atr14, entry, filt, R):
    """Returns list of (date, pts) per trade; costs applied later."""
    n = len(C)
    mins = (T.dt.hour * 60 + T.dt.minute).to_numpy()
    days = T.dt.date.to_numpy()
    trades = []
    pos = None                     # dict(dir, e, stop, tgt, day)
    pend = None                    # pending retest order
    cnt_day, cnt = None, 0
    for i in range(1, n):
        m, d = mins[i], days[i]
        if d != cnt_day:
            cnt_day, cnt = d, 0
            pend = None
        # manage open position on bar i
        if pos is not None:
            if pos["day"] != d or m >= 955 or m < 570:          # flat at the 15:55 open if still open (gap: prior close)
                px = O[i] if pos["day"] == d else C[i - 1]
                trades.append((pos["day"], pos["dir"] * (px - pos["e"])))
                pos = None
            else:
                hitS = L[i] <= pos["stop"] if pos["dir"] == 1 else Hh[i] >= pos["stop"]
                hitT = Hh[i] >= pos["tgt"] if pos["dir"] == 1 else L[i] <= pos["tgt"]
                if hitS:
                    px = min(pos["stop"], O[i]) if pos["dir"] == 1 else max(pos["stop"], O[i])
                    trades.append((d, pos["dir"] * (px - pos["e"])))
                    pos = None
                elif hitT:
                    trades.append((d, pos["dir"] * (pos["tgt"] - pos["e"])))
                    pos = None
        # pending retest fill on bar i
        if pos is None and pend is not None:
            ok = 570 <= m < 900 and S["mit"].get(pend["id"], n + 1) >= i
            if not ok:
                pend = None
            else:
                fill = L[i] <= pend["e"] if pend["dir"] == 1 else Hh[i] >= pend["e"]
                if fill:
                    e = min(pend["e"], O[i]) if pend["dir"] == 1 else max(pend["e"], O[i])
                    risk = pend["dir"] * (e - pend["stop"])
                    if risk >= 0.5 * atr14[i - 1] and cnt < 3:
                        pos = dict(dir=pend["dir"], e=e, stop=pend["stop"], tgt=e + pend["dir"] * R * risk, day=d)
                        cnt += 1
                        stopped = L[i] <= pos["stop"] if pos["dir"] == 1 else Hh[i] >= pos["stop"]
                        if stopped:                       # conservative: a stop touched on the fill bar = loss
                            trades.append((d, pos["dir"] * (pos["stop"] - e)))
                            pos = None
                    pend = None
        # new signal at the close of bar i-1 -> act from bar i
        b = S["brk"][i - 1]
        if b is not None:
            dirn, tag, top, bot, oid = b
            if pend is not None and pend["dir"] != dirn:
                pend = None
            sig_ok = 570 <= mins[i - 1] < 900 and days[i - 1] == d and cnt < 3 and (not filt or S["sbias"][i - 1] == dirn)
            if sig_ok and pos is None:
                stop = bot - TICK if dirn == 1 else top + TICK
                if entry == "market":
                    e = O[i]
                    risk = dirn * (e - stop)
                    if risk >= 0.5 * atr14[i - 1] and 570 <= m < 900:
                        pos = dict(dir=dirn, e=e, stop=stop, tgt=e + dirn * R * risk, day=d)
                        cnt += 1
                        hitS = L[i] <= stop if dirn == 1 else Hh[i] >= stop
                        hitT = Hh[i] >= pos["tgt"] if dirn == 1 else L[i] <= pos["tgt"]
                        if hitS:
                            px = min(stop, O[i]) if dirn == 1 else max(stop, O[i])
                            trades.append((d, dirn * (px - e)))
                            pos = None
                        elif hitT:
                            trades.append((d, dirn * (pos["tgt"] - e)))
                            pos = None
                else:
                    pend = dict(dir=dirn, e=top if dirn == 1 else bot, stop=stop, id=oid)
    return trades


def run_s1(sym, data):
    sp = SPEC[sym]
    T, O, Hh, L, C = load(os.path.join(data, sp["f"]))
    S = smc(O, Hh, L, C)
    pc = np.r_[C[0], C[:-1]]
    atr14 = rma(np.maximum(Hh - L, np.maximum(np.abs(Hh - pc), np.abs(L - pc))), 14)
    nb = sum(b is not None for b in S["brk"])
    print(f"\n=== S1 {sym} · {T.iloc[0].date()} – {T.iloc[-1].date()} · {len(C):,} bars · {nb:,} internal breaks ===")
    res = {}
    print("  in-sample grid (base cost):")
    for entry in ("retest", "market"):
        for filt in (False, True):
            for R in (1.5, 2.0, 3.0):
                tr = simulate(T, O, Hh, L, C, S, atr14, entry, filt, R)
                pb = [(d, x * sp["pv"] - sp["base"]) for d, x in tr]
                ps = [(d, x * sp["pv"] - sp["stress"]) for d, x in tr]
                lab = f"{entry:<6} · swing filter {'on ' if filt else 'off'} · {R}R"
                s = stats([p for d, p in pb if d.year <= IS_END])
                res[lab] = (pb, ps, s)
                g = stats([x * sp["pv"] for d, x in tr if d.year <= IS_END])
                print(f"    {lab}  {fmt(s)} · before costs PF {g['pf']:.2f}")
    best = max(res, key=lambda k: res[k][2]["pf"])
    pb, ps, s_is = res[best]
    o, os_ = stats([p for d, p in pb if d.year > IS_END]), stats([p for d, p in ps if d.year > IS_END])
    plateau = sum(v[2]["pf"] > 1 for v in res.values()) / len(res)
    subs = [sum(p for d, p in pb if a <= d.year <= b) for a, b in SUBS]
    print(f"  CHOSEN on in-sample: {best}")
    print(f"  OUT-OF-SAMPLE (read once) base {fmt(o)} · stress PF {os_['pf']:.2f}")
    print("  net by sub-period: " + " · ".join(f"{a}-{b % 100:02d} ${x:+,.0f}" for (a, b), x in zip(SUBS, subs)))
    c = [o["pf"] >= 1.25 and os_["pf"] >= 1.10, all(x > 0 for x in subs), plateau >= 2 / 3, s_is["t"] >= 2.6, o["n"] >= 100]
    print(f"  OOS PF bars: {'PASS' if c[0] else 'FAIL'} · every sub-period > 0: {'PASS' if c[1] else 'FAIL'} · plateau {100 * plateau:.0f}%: "
          f"{'PASS' if c[2] else 'FAIL'} · in-sample t {s_is['t']:+.2f}: {'PASS' if c[3] else 'FAIL'} · OOS trades {o['n']}: {'PASS' if c[4] else 'UNDERPOWERED'}")
    print(f"  VERDICT S1 {sym}: {'PASS' if all(c) else 'FAIL'}")
    return T, S


def run_s2(T, S, data):
    mins = (T.dt.hour * 60 + T.dt.minute).to_numpy()
    days = T.dt.date.to_numpy()
    at = {}
    for i in np.where(mins == 595)[0]:
        at[days[i]] = (int(S["sbias"][i]), int(S["ibias"][i]))
    tr, _ = H.orb15.trades(H.orb15.load(data))
    tr = [t for t in tr if t["date"] in at]
    cells = {
        "swing bias agrees": lambda t: 1 if at[t["date"]][0] == t["side"] else 0,
        "internal bias agrees": lambda t: 1 if at[t["date"]][1] == t["side"] else 0,
        "both agree": lambda t: 1 if at[t["date"]][0] == t["side"] and at[t["date"]][1] == t["side"] else 0,
    }
    H.evaluate("S2 SMC bias filter on the MNQ ORB", cells, tr)


def main():
    data = sys.argv[1]
    T, S = run_s1("MNQ", data)
    run_s2(T, S, data)
    run_s1("MES", data)


if __name__ == "__main__":
    main()
