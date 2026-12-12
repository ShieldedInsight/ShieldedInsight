"""TruePath SMC v2.0 (Dec 11 2026): sweep of a fresh key level -> FVG / IFVG limit entry, in ASIA, LONDON and NEW YORK
sessions. Every trade is graded A+..F (score only, not a filter) and tagged with its session. Targets: T1 fixed 1/2/3R,
T2 nearest opposite fresh level (skip if < 1.5R; 3R if none), T3 half at 1R + breakeven stop + runner to T2's target.
Sizing for a Tradeify Select 150K ($9,000 target, $4,500 EOD trailing, no consistency) at $600 / $900 / $1,350 risk.
Logic fixes from the chart audit (v1.1) are built in. Usage: python smc_v2.py <bars_dir> [--markets ES,NQ] [--yahoo]"""
import math
import os
import random
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import smc_lab  # noqa: E402

# micro contract specs; minis have the same signals (10x the micro size)
MKTS = {
    "ES": dict(micro="MES", pv=5.0, tick=0.25, base=5.60, stress=8.10, rth=(570, 960), ny=((570, 690), (810, 900)), prime=(600, 690)),
    "NQ": dict(micro="MNQ", pv=2.0, tick=0.25, base=4.10, stress=5.10, rth=(570, 960), ny=((570, 690), (810, 900)), prime=(600, 690)),
    "RTY": dict(micro="M2K", pv=5.0, tick=0.10, base=4.10, stress=5.10, rth=(570, 960), ny=((570, 690), (810, 900)), prime=(600, 690)),
    "GC": dict(micro="MGC", pv=10.0, tick=0.10, base=5.10, stress=7.10, rth=(500, 810), ny=((500, 690), (780, 810)), prime=(530, 620)),
    "CL": dict(micro="MCL", pv=100.0, tick=0.01, base=5.10, stress=7.10, rth=(540, 870), ny=((540, 690), (780, 870)), prime=(570, 660)),
}
ASIA, LONDON = (1200, 1440), (120, 300)
PRIME_ASIA, PRIME_LDN = (1200, 1320), (120, 240)
FLAT = 955
SWEEP_BARS, MAX_DEPTH_ATR, CONF_BARS, PRE_BARS, FILL_BARS = 3, 1.0, 6, 10, 6
GAP_ATR, BODY, MIN_STOP_ATR = 0.25, 0.6, 0.5
MAX_CT = 150                      # micros (15 minis) on the 150K
FAIL_MODE = "cancel"              # "cancel": new extreme after the reclaim kills the setup; "reanchor": stop moves beyond it
RESWEEP = 1                       # sweeps allowed per level per day (1 = fresh levels only)
EXTRA_WINDOWS = ()                # extra entry windows (start, end, label)
IS_END = pd.Timestamp("2024-12-31").date()
TIER1 = ("OR", "PD", "LO")
GRADES = ((6, "A+"), (5, "A"), (4, "B"), (3, "C"), (2, "D"), (0, "F"))


def grade_of(score):
    return next(g for s, g in GRADES if score >= s)


class Bars:
    def __init__(self, df, spec):
        t = df.ts.dt.tz_convert("America/New_York").dt.tz_localize(None) if df.ts.dt.tz is not None else df.ts
        self.t = t.reset_index(drop=True)
        self.O, self.H, self.L, self.C = (df[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        self.n = len(df)
        self.m = (self.t.dt.hour * 60 + self.t.dt.minute).to_numpy()
        self.day = (self.t + pd.to_timedelta(np.where(self.m >= 1080, 1, 0), unit="D")).dt.date.to_numpy()
        pc = np.r_[self.C[0], self.C[:-1]]
        tr = np.maximum(self.H - self.L, np.maximum(np.abs(self.H - pc), np.abs(self.L - pc)))
        self.atr = smc_lab.rma(tr, 14)
        d = np.diff(self.m[:3000])
        self.step = int(np.median(d[d > 0]))
        self.spec = spec
        a, b = spec["rth"]
        last = defaultdict(int)
        for i in np.where((self.m >= a) & (self.m < b))[0]:
            last[self.day[i]] = max(last[self.day[i]], self.m[i])
        self.full = {d_ for d_, v in last.items() if v >= b - self.step}
        # prior-day RTH midpoint per trading day (premium / discount)
        hi, lo = {}, {}
        for i in np.where((self.m >= a) & (self.m < b))[0]:
            d_ = self.day[i]
            hi[d_] = max(hi.get(d_, -1e18), self.H[i])
            lo[d_] = min(lo.get(d_, 1e18), self.L[i])
        days = sorted(hi)
        self.pdmid = {d2: (hi[d1] + lo[d1]) / 2 for d1, d2 in zip(days, days[1:])}


def session_of(B, m):
    for a, b, lab in EXTRA_WINDOWS:
        if a <= m < b:
            return lab
    if ASIA[0] <= m < ASIA[1]:
        return "Asia"
    if LONDON[0] <= m < LONDON[1]:
        return "London"
    if any(a <= m < b for a, b in B.spec["ny"]):
        return "New York"
    return None


def prime(B, m, sess):
    a, b = {"Asia": PRIME_ASIA, "London": PRIME_LDN}.get(sess, B.spec["prime"])
    return a <= m < b


def key_levels(B):
    """Sweep events with a snapshot of fresh opposite levels. Levels: PD (prior RTH), ON (18:00 -> NY open), AS (20-24),
    LO (02-05), OR (NY open + 30 min), PW (prior week)."""
    H, L, C, m, day, atr, tick = B.H, B.L, B.C, B.m, B.day, B.atr, B.spec["tick"]
    ra, rb = B.spec["rth"]
    sess = {
        "PD": (lambda x: ra <= x < rb, "next"),
        "ON": (lambda x: x >= 1080 or x < ra, "day"),
        "AS": (lambda x: x >= 1200, "day"),
        "LO": (lambda x: 120 <= x < 300, "day"),
        "OR": (lambda x: ra <= x < ra + 30, "day"),
    }
    acc, active, pending, events = {}, [], [], []
    wk, prev_week = [None, None], None
    for i in range(B.n):
        mi, d = m[i], day[i]
        newday = i > 0 and day[i - 1] != d
        for name, (ins, exp) in sess.items():
            if name in acc and (newday or not ins(mi)):
                hi, lo = acc.pop(name)
                e = "next" if exp == "next" else (day[i - 1] if newday else d)
                active.append([hi, 1, name + "H", e])
                active.append([lo, -1, name + "L", e])
        if newday:
            keep = []
            for lv in active:
                if lv[3] == "next":
                    lv[3] = d
                    keep.append(lv)
                elif lv[3] == "week" or lv[3] >= d:
                    keep.append(lv)
            active = keep
            w = pd.Timestamp(d).isocalendar()[1]
            if prev_week is not None and w != prev_week and wk[0] is not None:
                active = [lv for lv in active if lv[3] != "week"]
                active.append([wk[0], 1, "PWH", "week"])
                active.append([wk[1], -1, "PWL", "week"])
                wk = [None, None]
            prev_week = w
        still = []
        for p in pending:
            lvl, side, name, t0, ext, k = p[:6]
            ext = max(ext, H[i]) if side == 1 else min(ext, L[i])
            if (ext - lvl) * side > MAX_DEPTH_ATR * atr[t0 - 1]:
                continue
            if (side == 1 and C[i] < lvl) or (side == -1 and C[i] > lvl):
                opp = sorted(lv[0] for lv in active if lv[1] == -side)
                same = sorted(lv[0] for lv in active if lv[1] == side)
                events.append(dict(t0=t0, tr=i, dir=-side, level=lvl, name=name, ext=ext, opp=opp, same=same,
                                   lv_all=[(lv[0], lv[2]) for lv in active]))
                if p[6] + 1 < RESWEEP:
                    active.append([lvl, side, name, p[7], p[6] + 1])
                continue
            if k + 1 >= SWEEP_BARS:
                continue
            still.append([lvl, side, name, t0, ext, k + 1, p[6], p[7]])
        pending = still
        a1 = atr[i - 1] if i > 0 else np.nan
        keep = []
        for lv in active:
            price, side = lv[0], lv[1]
            pierced = (H[i] >= price + tick) if side == 1 else (L[i] <= price - tick)
            if not pierced or np.isnan(a1):
                keep.append(lv)
                continue
            ext = H[i] if side == 1 else L[i]
            if (ext - price) * side > MAX_DEPTH_ATR * a1:
                continue
            cnt = lv[4] if len(lv) > 4 else 0
            if (side == 1 and C[i] < price) or (side == -1 and C[i] > price):
                events.append(dict(t0=i, tr=i, dir=-side, level=price, name=lv[2], ext=ext, opp=None, same=None, lv_all=None))
                if cnt + 1 < RESWEEP:
                    keep.append([price, side, lv[2], lv[3], cnt + 1])
            else:
                pending.append([price, side, lv[2], i, ext, 1, cnt, lv[3]])
        active = keep
        for e in events[-4:]:
            if e["opp"] is None and e["tr"] == i:
                e["opp"] = sorted(lv[0] for lv in active if lv[1] == e["dir"])
                e["same"] = sorted(lv[0] for lv in active if lv[1] == -e["dir"])
                e["lv_all"] = [(lv[0], lv[2]) for lv in active]
        for name, (ins, exp) in sess.items():
            if ins(mi):
                a = acc.get(name)
                if a is None:
                    acc[name] = [H[i], L[i]]
                else:
                    a[0], a[1] = max(a[0], H[i]), min(a[1], L[i])
        wk[0] = H[i] if wk[0] is None else max(wk[0], H[i])
        wk[1] = L[i] if wk[1] is None else min(wk[1], L[i])
    best = {}
    for e in events:
        k = (e["tr"], e["dir"])
        if k not in best or (e["level"] - best[k]["level"]) * (-e["dir"]) > 0:
            best[k] = e
    return sorted(best.values(), key=lambda e: e["tr"])


def fvg(B, k, side):
    if k < 2:
        return None
    H, L, O, C, a = B.H, B.L, B.O, B.C, B.atr[k]
    rng, body = H[k - 1] - L[k - 1], abs(C[k - 1] - O[k - 1])
    if np.isnan(a) or rng <= 0 or body < BODY * rng:
        return None
    if side == 1 and L[k] > H[k - 2] and C[k - 1] > O[k - 1] and L[k] - H[k - 2] >= GAP_ATR * a:
        return (H[k - 2], L[k])
    if side == -1 and H[k] < L[k - 2] and C[k - 1] < O[k - 1] and L[k - 2] - H[k] >= GAP_ATR * a:
        return (H[k], L[k - 2])
    return None


def break_reclaim(B, k, s, bot, top, window=6, look=12):
    """After a gap that supports side s formed at bar k: a close through its far edge, then within `window` bars a close
    back beyond its near edge. Returns (arm bar, extreme of the break) or (None, None)."""
    near, far = (top, bot) if s == 1 else (bot, top)
    broken, bx = None, None
    for j in range(k + 1, min(k + 1 + look, B.n)):
        if broken is None:
            if (s == 1 and B.C[j] < far) or (s == -1 and B.C[j] > far):
                broken, bx = j, (B.L[j] if s == 1 else B.H[j])
            continue
        bx = min(bx, B.L[j]) if s == 1 else max(bx, B.H[j])
        if j - broken > window:
            return None, None
        if (s == 1 and B.C[j] > near) or (s == -1 and B.C[j] < near):
            return j, bx
    return None, None


def setups(B, events, entry):
    out = []
    for e in events:
        t0, tr, s = e["t0"], e["tr"], e["dir"]
        arm = None
        if entry == "FVG":
            for k in range(tr, min(tr + CONF_BARS + 1, B.n)):
                if k - 2 < t0:
                    continue
                g = fvg(B, k, s)
                if g:
                    bot, top = g
                    arm, gbar, disp = k, k, (top - bot) / B.atr[k] >= 0.5
                    break
        elif entry == "IFVG":
            cands = [(g_i, fvg(B, g_i, -s)) for g_i in range(max(2, tr - PRE_BARS), tr + 1)]
            cands = [(g_i, g) for g_i, g in cands if g]
            for j in range(tr, min(tr + CONF_BARS + 1, B.n)) if cands else ():
                hit = None
                for g_i, (bot, top) in reversed(cands):
                    if g_i >= j:
                        continue
                    before = B.C[g_i + 1:j]
                    if (s == 1 and B.C[j] > top and not (before > top).any()) or \
                       (s == -1 and B.C[j] < bot and not (before < bot).any()):
                        hit = (g_i, bot, top)
                        break
                if hit:
                    gbar, bot, top = hit
                    rng = B.H[j] - B.L[j]
                    arm, disp = j, rng > 0 and abs(B.C[j] - B.O[j]) >= 0.6 * rng
                    break
        if arm is None and entry in ("FVG_RECLAIM", "CONT"):
            for k in range(tr, min(tr + CONF_BARS + 1, B.n)):
                if k - 2 < t0:
                    continue
                g = fvg(B, k, s)
                if g:
                    bot, top = g
                    gbar, disp = k, (top - bot) / B.atr[k] >= 0.5
                    arm = None
                    if entry == "FVG_RECLAIM":
                        arm, stopref = break_reclaim(B, k, s, bot, top)
                    else:
                        near = top if s == 1 else bot
                        for j in range(k + 1, min(k + 1 + CONF_BARS, B.n)):
                            if (s == 1 and B.L[j] <= near) or (s == -1 and B.H[j] >= near):
                                break                       # pulled back into the gap: the normal FVG trade, not continuation
                            ext_since = B.H[k:j].max() if s == 1 else B.L[k:j].min()
                            if (s == 1 and B.C[j] > ext_since) or (s == -1 and B.C[j] < ext_since):
                                arm, stopref = j, (bot if s == 1 else top)
                                break
                    break
        if arm is None and entry == "IFVG_RECLAIM":
            cands = [(g_i, fvg(B, g_i, -s)) for g_i in range(max(2, tr - PRE_BARS), tr + 1)]
            cands = [(g_i, g) for g_i, g in cands if g]
            for j in range(tr, min(tr + CONF_BARS + 1, B.n)) if cands else ():
                hit = None
                for g_i, (bot, top) in reversed(cands):
                    if g_i >= j:
                        continue
                    before = B.C[g_i + 1:j]
                    if (s == 1 and B.C[j] > top and not (before > top).any()) or \
                       (s == -1 and B.C[j] < bot and not (before < bot).any()):
                        hit = (g_i, bot, top)
                        break
                if hit:
                    gbar, bot, top = hit
                    rng = B.H[j] - B.L[j]
                    disp = rng > 0 and abs(B.C[j] - B.O[j]) >= 0.6 * rng
                    arm, stopref = break_reclaim(B, j, s, bot, top)
                    break
        if arm is None:
            continue
        if entry in ("FVG_RECLAIM", "IFVG_RECLAIM", "CONT"):
            rng = B.H[tr] - B.L[tr]
            pos = (B.C[tr] - B.L[tr]) / rng if rng > 0 else 0.5
            clean = abs(e["ext"] - e["level"]) <= 0.5 * B.atr[tr] and ((pos >= 0.5) if s == 1 else (pos <= 0.5))
            out.append(dict(arm=arm, dir=s, limit=1e12 * s, inval=-1e12 * s, ext=e["ext"], name=e["name"], t0=t0, tr=tr,
                            level=e["level"], gbar=gbar, disp=bool(disp), clean=bool(clean), opp=e["opp"] or [],
                            stopref=stopref, gap=(bot, top), kind=entry))
            continue
        lim, inval = (top, bot) if s == 1 else (bot, top)
        rng = B.H[tr] - B.L[tr]
        pos = (B.C[tr] - B.L[tr]) / rng if rng > 0 else 0.5
        clean = abs(e["ext"] - e["level"]) <= 0.5 * B.atr[tr] and ((pos >= 0.5) if s == 1 else (pos <= 0.5))
        out.append(dict(arm=arm, dir=s, limit=lim, inval=inval, ext=e["ext"], name=e["name"], t0=t0, tr=tr,
                        level=e["level"], gbar=gbar, disp=bool(disp), clean=bool(clean), opp=e["opp"] or []))
    return out


def simulate(B, sets, tmodel, R, sp):
    """tmodel: 'T1' fixed R, 'T2' opposite level, 'T3' partial. Returns trades with per-contract pts and tags."""
    H, L, O, C, m, day, tick = B.H, B.L, B.O, B.C, B.m, B.day, sp["tick"]
    sets = sorted(sets, key=lambda s: s["arm"])
    trades, busy = [], -1
    per_sess, per_day, losses, cancelled = defaultdict(int), defaultdict(int), defaultdict(int), set()
    for idx, s in enumerate(sets):
        if idx in cancelled:
            continue
        a, d = s["arm"], day[s["arm"]]
        if d not in B.full or losses[d] >= 2 or per_day[d] >= 3 or a < busy:
            continue
        ext = s["ext"]
        if s["tr"] < a:
            seg = slice(s["tr"] + 1, a + 1)
            broke = (s["dir"] == 1 and L[seg].min() < ext) or (s["dir"] == -1 and H[seg].max() > ext)
            if broke and FAIL_MODE == "cancel":
                continue
            if broke:
                ext = L[seg].min() if s["dir"] == 1 else H[seg].max()
        fill = None
        for b in range(a + 1, min(a + 1 + FILL_BARS, B.n)):
            ss = session_of(B, m[b])
            if day[b] != d or ss is None:
                break
            if s["dir"] == 1 and L[b] <= s["limit"] - tick:
                fill = (b, min(s["limit"], O[b]), ss)
                break
            if s["dir"] == -1 and H[b] >= s["limit"] + tick:
                fill = (b, max(s["limit"], O[b]), ss)
                break
            if (s["dir"] == 1 and C[b] < s["inval"]) or (s["dir"] == -1 and C[b] > s["inval"]):
                break
        lim_bar = fill[0] if fill else a + FILL_BARS
        nxt, conflict = idx + 1, False
        while nxt < len(sets) and sets[nxt]["arm"] < lim_bar:
            if sets[nxt]["dir"] != s["dir"]:
                cancelled.add(nxt)
            conflict = True
            nxt += 1
        if conflict or fill is None:
            continue
        b, e, sess = fill
        if per_sess[(d, sess)] >= 1:
            continue
        atr = B.atr[a]
        ref = s.get("stopref", ext)
        stop = min(ref - tick, e - MIN_STOP_ATR * atr) if s["dir"] == 1 else max(ref + tick, e + MIN_STOP_ATR * atr)
        stop = (math.floor(stop / tick + 1e-9) if s["dir"] == 1 else math.ceil(stop / tick - 1e-9)) * tick
        risk = abs(e - stop)
        if risk <= 0:
            continue
        ahead = [p for p in s["opp"] if (p - e) * s["dir"] > 0]
        lvl_t = (min(ahead) if s["dir"] == 1 else max(ahead)) if ahead else None
        room = lvl_t is None or abs(lvl_t - e) >= 2 * risk
        if tmodel == "T1":
            tgt = e + s["dir"] * R * risk
        else:
            if lvl_t is not None and abs(lvl_t - e) < 1.5 * risk:
                continue
            tgt = lvl_t if lvl_t is not None else e + s["dir"] * 3 * risk
        one_r = e + s["dir"] * risk
        # grade (score only)
        pdm = B.pdmid.get(d)
        disc = pdm is not None and ((e < pdm) if s["dir"] == 1 else (e > pdm))
        crit = dict(level=s["name"][:2] in TIER1, time=prime(B, m[b], sess), clean=s["clean"], disp=s["disp"], room=room,
                    discount=bool(disc))
        score = sum(crit.values())
        # walk the trade
        x, xb, half = None, None, None
        st = stop
        if (s["dir"] == 1 and L[b] <= st) or (s["dir"] == -1 and H[b] >= st):
            x, xb = st, b
        else:
            j = b + 1
            while j < B.n:
                if day[j] != d or m[j] + B.step > FLAT and m[j] < 1080:
                    x, xb = (O[j] if day[j] == d else C[j - 1]), j
                    break
                hs = L[j] <= st if s["dir"] == 1 else H[j] >= st
                ht = H[j] >= tgt if s["dir"] == 1 else L[j] <= tgt
                h1 = (H[j] >= one_r if s["dir"] == 1 else L[j] <= one_r)
                if hs:
                    x, xb = (min(st, O[j]) if s["dir"] == 1 else max(st, O[j])), j
                    break
                if tmodel == "T3" and half is None and h1:
                    half = one_r
                    st = e                                    # stop to breakeven on the runner (from the next bar)
                    if ht:
                        x, xb = tgt, j
                        break
                    j += 1
                    continue
                if ht:
                    x, xb = tgt, j
                    break
                j += 1
        if x is None:
            continue
        if tmodel == "T3" and half is not None:
            pts = 0.5 * s["dir"] * (half - e) + 0.5 * s["dir"] * (x - e)
        else:
            pts = s["dir"] * (x - e)
        trades.append(dict(day=d, dir=s["dir"], pts=pts, risk=risk, entry=e, stop=stop, tgt=tgt, exit=x, eb=b, xb=xb,
                           sess=sess, level=s["name"], score=score, grade=grade_of(score), crit=crit,
                           atr_reg=atr / np.nanmedian(B.atr[max(0, a - 20 * 288):a + 1]) if a > 0 else 1.0))
        busy = xb
        per_sess[(d, sess)] += 1
        per_day[d] += 1
        if pts * sp["pv"] - sp["base"] < 0:
            losses[d] += 1
    return trades


def net(t, sp, cost="base"):
    return t["pts"] * sp["pv"] - sp[cost]


def qty(t, sp, risk_usd):
    return min(MAX_CT, int(risk_usd // (t["risk"] * sp["pv"] + sp["base"])))


def stats(trs, sp, cost="base"):
    p = [net(t, sp, cost) for t in trs]
    r = [net(t, sp, cost) / (t["risk"] * sp["pv"] + sp["base"]) for t in trs]
    n = len(p)
    if n < 2:
        return dict(n=n, pf=float("nan"), avgR=float("nan"), win=float("nan"), t=float("nan"), net=sum(p))
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    sd = statistics.stdev(r)
    return dict(n=n, pf=g / lo if lo else float("inf"), avgR=statistics.mean(r), win=100 * sum(x > 0 for x in p) / n,
                t=statistics.mean(r) / (sd / math.sqrt(n)) if sd else 0.0, net=sum(p))


def sized_daily(trs, sp, risk_usd, days):
    dd = defaultdict(float)
    for t in trs:
        dd[t["day"]] += qty(t, sp, risk_usd) * net(t, sp)
    return [dd.get(d, 0.0) for d in days]


def sharpe(daily):
    if len(daily) < 20 or statistics.pstdev(daily) == 0:
        return float("nan")
    return statistics.mean(daily) / statistics.pstdev(daily) * math.sqrt(252)


def maxdd(daily):
    eq = pk = dd = 0.0
    for x in daily:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    return dd


def prop150(daily_pool, runs=10000, seed=5, horizon=250):
    rnd = random.Random(seed)
    res = dict(p=0, f=0, o=0, dtp=[], paid=0, usd=0.0)
    for _ in range(runs):
        bal = peak = 0.0
        floor, ok = -4500.0, None
        for k in range(horizon):
            bal += rnd.choice(daily_pool)
            peak = max(peak, bal)
            if bal <= floor:
                ok = False
                break
            floor = min(peak - 4500.0, 0.0)
            if bal >= 9000:
                ok = True
                break
        if ok is None:
            res["o"] += 1
            continue
        if not ok:
            res["f"] += 1
            continue
        res["p"] += 1
        res["dtp"].append(k + 1)
        bal = peak = 0.0
        floor, wins, got = -4500.0, 0, 0.0
        for _ in range(horizon):
            x = rnd.choice(daily_pool)
            bal += x
            if bal <= floor:
                break
            wins += x >= 250
            peak = max(peak, bal)
            floor = min(peak - 4500.0, 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, 3000) >= 250:
                amt = min(0.5 * bal, 3000)
                got += amt
                bal -= amt
                wins = 0
                peak = max(peak - amt, bal)
        res["usd"] += got
        res["paid"] += got > 0
    md = statistics.median(res["dtp"]) if res["dtp"] else float("nan")
    return (f"pass {100 * res['p'] / runs:3.0f}% · fail {100 * res['f'] / runs:3.0f}% · unfinished {100 * res['o'] / runs:3.0f}% · "
            f"median {md:.0f} days · payout {100 * res['paid'] / runs:3.0f}% · avg ${res['usd'] / runs:,.0f} withdrawn")


def breakdown(trs, sp, key, title, order=None):
    g = defaultdict(list)
    for t in trs:
        g[key(t)].append(t)
    ks = order or sorted(g)
    out = [f"    {title}:"]
    for k in ks:
        if k in g:
            s = stats(g[k], sp)
            out.append(f"      {k:<10} n {s['n']:4d} · win {s['win']:4.0f}% · avg {s['avgR']:+.3f} R · PF {s['pf']:.2f}")
    return out


def run_market(name, B, tag, full_test=True):
    sp = MKTS[name]
    ev = key_levels(B)
    cells = {}
    print(f"\n=== {name} (executed on {sp['micro']}) · {tag} · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()} · {len(ev):,} sweeps ===")
    for entry in ("FVG", "IFVG"):
        S = setups(B, ev, entry)
        for tm, R in (("T1", 1.0), ("T1", 2.0), ("T1", 3.0), ("T2", None), ("T3", None)):
            tr = simulate(B, S, tm, R, sp)
            lab = f"{entry} {tm}{'' if R is None else f' {R:.0f}R'}"
            cells[lab] = tr
            if full_test:
                a, b = stats([t for t in tr if t["day"] <= IS_END], sp), stats([t for t in tr if t["day"] > IS_END], sp)
                bs = stats([t for t in tr if t["day"] > IS_END], sp, "stress")
                print(f"  {lab:<11} IS n {a['n']:4d} win {a['win']:3.0f}% avg {a['avgR']:+.3f}R PF {a['pf']:.2f} t {a['t']:+.2f}"
                      f"  |  OOS n {b['n']:4d} win {b['win']:3.0f}% avg {b['avgR']:+.3f}R PF {b['pf']:.2f} (stress {bs['pf']:.2f})")
            else:
                a = stats(tr, sp)
                print(f"  {lab:<11} n {a['n']:3d} · win {a['win']:3.0f}% · avg {a['avgR']:+.3f} R · PF {a['pf']:.2f} · "
                      f"sessions {dict(sorted(defaultdict(int, {k: sum(1 for t in tr if t['sess'] == k) for k in ('Asia', 'London', 'New York')}).items()))}")
    return cells


def evaluate(name, B, cells):
    sp = MKTS[name]
    elig = {k: v for k, v in cells.items() if stats([t for t in v if t["day"] <= IS_END], sp)["n"] >= 50}
    best = max(elig, key=lambda k: stats([t for t in elig[k] if t["day"] <= IS_END], sp)["pf"])
    tr = cells[best]
    is_, oos = [t for t in tr if t["day"] <= IS_END], [t for t in tr if t["day"] > IS_END]
    a, b, bs = stats(is_, sp), stats(oos, sp), stats(oos, sp, "stress")
    print(f"\n  >>> {name}: chosen on 2022-24 only: {best}")
    print(f"      in-sample  n {a['n']} · win {a['win']:.0f}% · avg {a['avgR']:+.3f} R · PF {a['pf']:.2f} · t {a['t']:+.2f}")
    print(f"      2025-26    n {b['n']} · win {b['win']:.0f}% · avg {b['avgR']:+.3f} R · PF {b['pf']:.2f} (stress {bs['pf']:.2f})")
    yrs = defaultdict(float)
    for t in tr:
        yrs[max(t["day"].year, 2022)] += net(t, sp)
    print("      by year (per contract): " + " · ".join(f"{y} ${v:+,.0f}" for y, v in sorted(yrs.items())))
    c = {"OOS PF >= 1.25 base & >= 1.10 stress": b["pf"] >= 1.25 and bs["pf"] >= 1.10,
         "every year > 0": all(v > 0 for v in yrs.values()), "in-sample t >= 2.8": a["t"] >= 2.8, "OOS trades >= 100": b["n"] >= 100}
    for k, ok in c.items():
        print(f"        {k:<38} {'PASS' if ok else ('UNDERPOWERED' if 'trades' in k else 'FAIL')}")
    print(f"      VERDICT {name}: {'PASS' if all(v for k, v in c.items() if 'trades' not in k) else 'FAIL'}")
    for line in breakdown(tr, sp, lambda t: t["grade"], "by grade (all years)", ["A+", "A", "B", "C", "D", "F"]):
        print(line)
    for per, sub in (("2022-24", is_), ("2025-26", oos)):
        print("      grade avg R " + per + ": " + " · ".join(
            f"{g} {stats([t for t in sub if t['grade'] == g], sp)['avgR']:+.2f} (n {sum(1 for t in sub if t['grade'] == g)})"
            for g in ("A+", "A", "B", "C", "D", "F") if any(t["grade"] == g for t in sub)))
    for line in breakdown(tr, sp, lambda t: t["sess"], "by session", ["Asia", "London", "New York"]):
        print(line)
    for crit in ("level", "time", "clean", "disp", "room", "discount"):
        y = stats([t for t in tr if t["crit"][crit]], sp)
        n_ = stats([t for t in tr if not t["crit"][crit]], sp)
        print(f"      criterion {crit:<9} pass: avg {y['avgR']:+.3f} R (n {y['n']}) · fail: avg {n_['avgR']:+.3f} R (n {n_['n']})")
    for line in breakdown(tr, sp, lambda t: "normal" if t["atr_reg"] < 1.5 else "wide" if t["atr_reg"] < 2 else "very wide",
                          "by ATR regime", ["normal", "wide", "very wide"]):
        print(line)
    days = sorted(d for d in B.full)
    oos_days = [d for d in days if d > IS_END]
    for risk in (600.0, 900.0, 1350.0):
        dl = sized_daily(tr, sp, risk, days)
        dlo = sized_daily(oos, sp, risk, oos_days)
        print(f"      ${risk:,.0f} risk ({sp['micro']}): P&L 5y ${sum(dl):+,.0f} · Sharpe {sharpe(dl):.2f} (2025-26 {sharpe(dlo):.2f}) · "
              f"max DD ${maxdd(dl):,.0f} · Tradeify 150K MC (2025-26 days): {prop150(dlo)}")


def yahoo_bars(path):
    import json
    j = json.load(open(path))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    df = pd.DataFrame({"ts": pd.to_datetime(j["timestamp"], unit="s", utc=True), "open": q["open"], "high": q["high"],
                       "low": q["low"], "close": q["close"]}).dropna()
    return df


def main():
    data = sys.argv[1]
    if "--yahoo" in sys.argv:
        ydir = sys.argv[sys.argv.index("--yahoo") + 1]
        for name in ("RTY", "GC", "CL", "ES", "NQ"):
            p = os.path.join(ydir, f"{name}_5m.json")
            if os.path.exists(p):
                run_market(name, Bars(yahoo_bars(p), MKTS[name]), "Yahoo 5-min, last ~10 weeks (logic check only)", full_test=False)
        return
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        B = Bars(pd.read_parquet(os.path.join(data, f)), MKTS[name])
        cells = run_market(name, B, "5-min, 5 years")
        evaluate(name, B, cells)


if __name__ == "__main__":
    main()
