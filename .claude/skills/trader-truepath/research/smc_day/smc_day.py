"""TruePath SMC Day Trading Strategy - Python twin of TruePath_SMC_Day_v1.0.pine (Dec 2026).
Liquidity sweep of a fresh key level -> FVG or IFVG limit entry -> stop beyond the sweep extreme -> fixed R target.
Signals on NQ / ES bars, executions sized on MNQ / MES. Playbook: research/smc_day/PLAYBOOK.md.
Usage: python smc_day.py <bars_dir> [--quick]"""
import math
import os
import random
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import smc_lab  # noqa: E402  (LuxAlgo internal-structure port, verified earlier)

MKT = {"MNQ": dict(f="nq", pv=2.0, base=4.10, stress=5.10),
       "MES": dict(f="es", pv=5.0, base=5.60, stress=8.10)}
TICK = 0.25
RISK_USD = 400.0
MAX_CT = 50
SWEEP_BARS = 3            # reclaim must close back inside within this many bars (incl. the pierce bar)
MAX_DEPTH_ATR = 1.0
CONF_BARS = 6             # FVG / inversion must arm within this many bars after the reclaim
PRE_BARS = 10             # IFVG source gaps formed in the bars before the reclaim
FILL_BARS = 6
GAP_ATR = 0.25
BODY = 0.6
MIN_STOP_ATR = 0.5
# v1.1 logic fixes (Dec 11 2026, from the chart audit)
VERSION = "1.1"
REJECT_HALF = False       # design filter (input): reclaim candle closes in the reversal half - tested separately
SWEEP_FAIL_CANCEL = True  # a new extreme beyond the sweep before the order is armed / filled cancels the setup
MAX_STOP_ATR = 99.0       # design filter (input): max stop in ATR - off by default (median stop is ~2 ATR)
WINDOWS = ((570, 690), (810, 900))     # 09:30-11:30, 13:30-15:00 (bar start time, ET minutes)
EXCL_LEVELS = ()                        # level-name prefixes to skip
# v1.2 (pre-registered Dec 11 2026 from in-sample features only): no fills before 10:00, skip overnight / prior-week levels
if os.environ.get("SMC_VERSION") == "1.2":
    WINDOWS = ((600, 690), (810, 900))
    EXCL_LEVELS = ("ON", "PW")
FLAT = 955                              # 15:55
IS_END = pd.Timestamp("2024-12-31").date()
FOMC = {"2022-01-26", "2022-03-16", "2022-05-04", "2022-06-15", "2022-07-27", "2022-09-21", "2022-11-02", "2022-12-14",
        "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
        "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
        "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
        "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28"}   # from memory


def in_win(m):
    return any(a <= m < b for a, b in WINDOWS)


class Bars:
    def __init__(self, path):
        d = pd.read_parquet(path)
        t = d.ts.dt.tz_localize(None)
        self.t = t
        self.O, self.H, self.L, self.C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        self.n = len(d)
        self.m = (t.dt.hour * 60 + t.dt.minute).to_numpy()
        # trading day: a session runs 18:00 -> 17:00; bars from 18:00 belong to the next date
        td = (t + pd.to_timedelta(np.where(self.m >= 18 * 60, 1, 0), unit="D")).dt.date
        self.day = td.to_numpy()
        self.date = t.dt.date.to_numpy()
        self.dow = t.dt.day_of_week.to_numpy()
        pc = np.r_[self.C[0], self.C[:-1]]
        tr = np.maximum(self.H - self.L, np.maximum(np.abs(self.H - pc), np.abs(self.L - pc)))
        self.atr = smc_lab.rma(tr, 14)
        step = int(np.median(np.diff(self.m[:2000])[np.diff(self.m[:2000]) > 0]))
        self.step = step
        # full RTH days only (early closes and gaps skipped): last RTH bar must start at or after 15:55 - step
        last = defaultdict(int)
        for i in np.where((self.m >= 570) & (self.m < 960))[0]:
            last[self.day[i]] = max(last[self.day[i]], self.m[i])
        self.full = {d for d, v in last.items() if v >= 960 - step}


def reclaimed(B, i, side, lvl):
    """Bar i closes back inside the level (side +1 = high level swept); v1.1: and closes in the reversal half."""
    mid = (B.H[i] + B.L[i]) / 2
    if side == 1:
        return B.C[i] < lvl and (not REJECT_HALF or B.C[i] <= mid)
    return B.C[i] > lvl and (not REJECT_HALF or B.C[i] >= mid)


SESS = {  # name: (label, in-session test on bar-start minute, expiry)
    "rth": ("PD", lambda m: 570 <= m < 960, "next"),
    "on": ("ON", lambda m: m >= 1080 or m < 570, "day"),
    "asia": ("AS", lambda m: m >= 1200, "day"),
    "ldn": ("LO", lambda m: 120 <= m < 300, "day"),
    "or": ("OR", lambda m: 570 <= m < 600, "day"),
}


def key_levels(B):
    """Sweep events: dict(t0, tr, dir (+1 long after a low sweep, -1 short after a high sweep), level, name, ext)."""
    H, L, C, m, day, atr = B.H, B.L, B.C, B.m, B.day, B.atr
    acc = {}
    active = []                       # [price, side (+1 high / -1 low), name, expiry: date | "next" | "week"]
    pending = []                      # [lvl, side, name, t0, ext, bars_seen]
    events = []
    wk = [None, None]
    prev_week = None
    for i in range(B.n):
        mi, d = m[i], day[i]
        newday = i > 0 and day[i - 1] != d
        # 1) publish sessions that ended before this bar
        for name, (lab, ins, exp) in SESS.items():
            if name in acc and (newday or not ins(mi)):
                hi, lo = acc.pop(name)
                e = "next" if exp == "next" else (day[i - 1] if newday else d)
                active.append([hi, 1, lab + "H", e])
                active.append([lo, -1, lab + "L", e])
        # 2) new trading day: expire, roll the week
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
        # 3) sweeps in progress
        still = []
        for p in pending:
            lvl, side, name, t0, ext, k = p
            ext = max(ext, H[i]) if side == 1 else min(ext, L[i])
            if (ext - lvl) * side > MAX_DEPTH_ATR * atr[t0 - 1]:
                continue                                   # too deep: breakout, level retired
            if reclaimed(B, i, side, lvl):
                events.append(dict(t0=t0, tr=i, dir=-side, level=lvl, name=name, ext=ext))
                continue
            if k + 1 >= SWEEP_BARS:
                continue                                   # no reclaim in time: retired
            still.append([lvl, side, name, t0, ext, k + 1])
        pending = still
        # 4) new pierces of fresh levels
        a1 = atr[i - 1] if i > 0 else np.nan
        keep = []
        for lv in active:
            price, side = lv[0], lv[1]
            pierced = (H[i] >= price + TICK) if side == 1 else (L[i] <= price - TICK)
            if not pierced or np.isnan(a1):
                keep.append(lv)
                continue
            ext = H[i] if side == 1 else L[i]
            if (ext - price) * side > MAX_DEPTH_ATR * a1:
                continue
            if reclaimed(B, i, side, price):
                events.append(dict(t0=i, tr=i, dir=-side, level=price, name=lv[2], ext=ext))
            elif SWEEP_BARS > 1:
                pending.append([price, side, lv[2], i, ext, 1])
        active = keep
        # 5) accumulate session ranges and the week
        for name, (lab, ins, exp) in SESS.items():
            if ins(mi):
                a = acc.get(name)
                if a is None:
                    acc[name] = [H[i], L[i]]
                else:
                    a[0] = max(a[0], H[i])
                    a[1] = min(a[1], L[i])
        wk[0] = H[i] if wk[0] is None else max(wk[0], H[i])
        wk[1] = L[i] if wk[1] is None else min(wk[1], L[i])
    best = {}
    for e in events:                                       # one event per (bar, direction): outermost level
        k = (e["tr"], e["dir"])
        if k not in best or (e["level"] - best[k]["level"]) * (-e["dir"]) > 0:
            best[k] = e
    return sorted(best.values(), key=lambda e: e["tr"])


def fvg(B, k, side):
    """FVG whose 3rd candle is k. side +1 bullish / -1 bearish. Returns (bottom, top) or None."""
    if k < 2:
        return None
    H, L, O, C, a = B.H, B.L, B.O, B.C, B.atr[k]
    rng = H[k - 1] - L[k - 1]
    body = abs(C[k - 1] - O[k - 1])
    if np.isnan(a) or rng <= 0 or body < BODY * rng:
        return None
    if side == 1 and L[k] > H[k - 2] and C[k - 1] > O[k - 1] and L[k] - H[k - 2] >= GAP_ATR * a:
        return (H[k - 2], L[k])
    if side == -1 and H[k] < L[k - 2] and C[k - 1] < O[k - 1] and L[k - 2] - H[k] >= GAP_ATR * a:
        return (H[k], L[k - 2])
    return None


def setups(B, events, entry, choch, ibrk):
    """Turn sweep events into armed limit orders: dict(arm, dir, limit, inval, stop_ext, name)."""
    out = []
    n = B.n
    for e in events:
        t0, tr, s = e["t0"], e["tr"], e["dir"]
        if e["name"][:2] in EXCL_LEVELS:
            continue
        arm = None
        if entry == "FVG":
            for k in range(tr, min(tr + CONF_BARS + 1, n)):
                if k - 2 < t0:
                    continue
                g = fvg(B, k, s)
                if g:
                    bot, top = g
                    arm, lim, inval = k, (top if s == 1 else bot), (bot if s == 1 else top)
                    gbar = k
                    break
        else:   # IFVG: gaps against the trade formed in the run into the level, inverted after the reclaim
            cands = []
            for g_i in range(max(2, tr - PRE_BARS), tr + 1):
                g = fvg(B, g_i, -s)
                if g:
                    cands.append((g_i, g))
            if cands:
                for j in range(tr, min(tr + CONF_BARS + 1, n)):
                    hit = None
                    for g_i, (bot, top) in reversed(cands):              # most recent gap first
                        if g_i >= j:
                            continue
                        before = B.C[g_i + 1:j]
                        if s == 1 and B.C[j] > top and not (before > top).any():
                            hit = (bot, top)
                            gbar = g_i
                            break
                        if s == -1 and B.C[j] < bot and not (before < bot).any():
                            hit = (bot, top)
                            gbar = g_i
                            break
                    if hit:
                        bot, top = hit
                        arm, lim, inval = j, (top if s == 1 else bot), (bot if s == 1 else top)
                        break
        if arm is None:
            continue
        if choch:
            ok = any(ibrk[c] is not None and ibrk[c][0] == s and ibrk[c][1] == "CHoCH" for c in range(t0, arm + 1))
            if not ok:
                continue
        out.append(dict(arm=arm, dir=s, limit=lim, inval=inval, ext=e["ext"], name=e["name"], t0=t0, tr=tr,
                        level=e["level"], gbar=gbar))
    return out


def simulate(B, sets, R, mk):
    """Event-driven execution. Returns trades: dict(day, dir, pts, risk_pts, qty, name, entry_bar, exit_bar)."""
    H, L, O, C, m, day = B.H, B.L, B.O, B.C, B.m, B.day
    sets = sorted(sets, key=lambda s: s["arm"])
    trades = []
    busy_until = -1
    dcount = defaultdict(int)
    dstop = set()
    cancelled = set()
    for idx, s in enumerate(sets):
        if idx in cancelled:
            continue
        a, d = s["arm"], day[s["arm"]]
        if d not in B.full or d in dstop or dcount[d] >= 2 or a < busy_until:
            continue
        if SWEEP_FAIL_CANCEL and s["tr"] < a:
            seg = slice(s["tr"] + 1, a + 1)
            if (s["dir"] == 1 and L[seg].min() < s["ext"]) or (s["dir"] == -1 and H[seg].max() > s["ext"]):
                continue                     # price made a new extreme beyond the sweep: the sweep failed
        # fill scan
        fill = None
        for b in range(a + 1, min(a + 1 + FILL_BARS, B.n)):
            if day[b] != d or not in_win(m[b]):
                break
            if s["dir"] == 1 and L[b] <= s["limit"] - TICK:
                fill = (b, min(s["limit"], O[b]))
                break
            if s["dir"] == -1 and H[b] >= s["limit"] + TICK:
                fill = (b, max(s["limit"], O[b]))
                break
            if (s["dir"] == 1 and C[b] < s["inval"]) or (s["dir"] == -1 and C[b] > s["inval"]):
                break
        # a newer setup arming before this one fills replaces it (opposite direction: both cancelled)
        nxt = idx + 1
        lim_bar = fill[0] if fill else a + FILL_BARS
        conflict = False
        while nxt < len(sets) and sets[nxt]["arm"] < lim_bar:
            if sets[nxt]["dir"] != s["dir"]:
                cancelled.add(nxt)
            conflict = True
            nxt += 1
        if conflict or fill is None:
            continue
        b, e = fill
        a_atr = B.atr[a]
        if s["dir"] == 1:
            stop = min(s["ext"] - TICK, e - MIN_STOP_ATR * a_atr)
        else:
            stop = max(s["ext"] + TICK, e + MIN_STOP_ATR * a_atr)
        stop = (math.floor(stop / TICK + 1e-9) if s["dir"] == 1 else math.ceil(stop / TICK - 1e-9)) * TICK
        risk = abs(e - stop)
        if risk <= 0 or risk > MAX_STOP_ATR * a_atr:
            continue
        per = risk * mk["pv"] + mk["base"]
        q = min(MAX_CT, int(RISK_USD // per))
        if q < 1:
            continue
        tgt = e + s["dir"] * R * risk
        x = xb = None
        if (s["dir"] == 1 and L[b] <= stop) or (s["dir"] == -1 and H[b] >= stop):
            x, xb = stop, b
        else:
            j = b + 1
            while j < B.n:
                if day[j] != d or m[j] + B.step > FLAT:
                    x, xb = (O[j] if day[j] == d else C[j - 1]), j
                    break
                hs = L[j] <= stop if s["dir"] == 1 else H[j] >= stop
                ht = H[j] >= tgt if s["dir"] == 1 else L[j] <= tgt
                if hs:
                    x, xb = (min(stop, O[j]) if s["dir"] == 1 else max(stop, O[j])), j
                    break
                if ht:
                    x, xb = tgt, j
                    break
                j += 1
        if x is None:
            continue
        pts = s["dir"] * (x - e)
        trades.append(dict(day=d, dir=s["dir"], pts=pts, risk=risk, qty=q, name=s["name"], eb=b, xb=xb, entry=e,
                           stop=stop, tgt=tgt, R=R, setup=s, exit=x))
        busy_until = xb
        dcount[d] += 1
        if pts * mk["pv"] - mk["base"] < 0:
            dstop.add(d)
    return trades


def st(p):
    n = len(p)
    if n < 2:
        return dict(n=n, pf=float("nan"), net=sum(p), avg=float("nan"), t=float("nan"), dd=0.0, win=float("nan"))
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    eq = pk = dd = 0.0
    for x in p:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    sd = statistics.stdev(p)
    return dict(n=n, pf=g / lo if lo else float("inf"), net=sum(p), avg=statistics.mean(p),
                t=statistics.mean(p) / (sd / math.sqrt(n)) if sd else 0.0, dd=dd, win=100 * sum(x > 0 for x in p) / n)


def per_ct(trs, mk, cost="base"):
    return [(t["day"], t["pts"] * mk["pv"] - mk[cost]) for t in trs]


def sized(trs, mk, cost="base"):
    return [(t["day"], t["qty"] * (t["pts"] * mk["pv"] - mk[cost])) for t in trs]


def fmt(s):
    return (f"n {s['n']:4d} · win {s['win']:4.1f}% · PF {s['pf']:.2f} · ${s['avg']:+7.2f}/ct · t {s['t']:+.2f} · "
            f"net/ct ${s['net']:+8,.0f}")


def main():
    bars_dir = sys.argv[1]
    quick = "--quick" in sys.argv
    tfs = (5,) if quick else (1, 3, 5, 15)
    results = {}
    store = {}
    for mkt in ("MNQ", "MES"):
        mk = MKT[mkt]
        for tf in tfs:
            B = Bars(os.path.join(bars_dir, f"{mk['f']}_{tf}m.parquet"))
            ev = key_levels(B)
            S = smc_lab.smc(B.O, B.H, B.L, B.C)
            print(f"\n=== {mkt} (signals on {mk['f'].upper()}) · {tf}-min · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()} · "
                  f"{len(ev):,} sweeps ===", flush=True)
            for entry in ("FVG", "IFVG"):
                for choch in (False, True):
                    ss = setups(B, ev, entry, choch, S["brk"])
                    for R in (1.0, 2.0, 3.0):
                        tr = simulate(B, ss, R, mk)
                        lab = (mkt, tf, entry, choch, R)
                        pc = per_ct(tr, mk)
                        s_is = st([p for d, p in pc if d <= IS_END])
                        s_oos = st([p for d, p in pc if d > IS_END])
                        s_oos_st = st([p for d, p in per_ct(tr, mk, "stress") if d > IS_END])
                        years = defaultdict(float)
                        for d, p in pc:
                            years[max(d.year, 2022)] += p
                        results[lab] = dict(IS=s_is, OOS=s_oos, OOSst=s_oos_st, years=dict(years))
                        store[lab] = tr
                        print(f"  {entry:<4} · CHoCH {'on ' if choch else 'off'} · {R:.0f}R  IS {fmt(s_is)}  |  OOS PF {s_oos['pf']:.2f} "
                              f"(stress {s_oos_st['pf']:.2f}) n {s_oos['n']} net/ct ${s_oos['net']:+,.0f}", flush=True)
            store[(mkt, tf, "bars")] = B
    evaluate(results, store, tfs)
    return results, store


def random_entry_mc(B, trs, mk, runs=1000, seed=7):
    """Same days, side, risk and R, but entry at a random bar inside the entry windows."""
    rnd = random.Random(seed)
    H, L, O, m, day = B.H, B.L, B.O, B.m, B.day
    bars_by_day = defaultdict(list)
    for i in np.where([in_win(x) for x in m])[0]:
        bars_by_day[day[i]].append(i)
    real = statistics.mean(t["pts"] * mk["pv"] - mk["base"] for t in trs)
    means, flips = [], []
    for r in range(runs):
        tot, totf = [], []
        for t in trs:
            b = rnd.choice(bars_by_day[t["day"]])
            for flip, out in ((False, tot), (True, totf)):
                dr = -t["dir"] if flip else t["dir"]
                e = O[b]
                stop, tgt = e - dr * t["risk"], e + dr * t["R"] * t["risk"]
                x = None
                j = b
                while j < B.n:
                    if day[j] != t["day"] or m[j] + B.step > FLAT:
                        x = O[j] if day[j] == t["day"] else B.C[j - 1]
                        break
                    if (dr == 1 and L[j] <= stop) or (dr == -1 and H[j] >= stop):
                        x = stop
                        break
                    if (dr == 1 and H[j] >= tgt) or (dr == -1 and L[j] <= tgt):
                        x = tgt
                        break
                    j += 1
                out.append(dr * (x - e) * mk["pv"] - mk["base"])
            # flipped-direction run uses the REAL entry instead of a random one
        means.append(statistics.mean(tot))
        flips.append(statistics.mean(totf))
    pct = 100 * sum(x < real for x in means) / runs
    return real, statistics.mean(means), pct


def prop_mc(trs, mk, days, risk, runs=10000, seed=11, horizon=250):
    """Tradeify Select 50K evaluation + funded, resampling whole trading days (OOS) with replacement."""
    rnd = random.Random(seed)
    daily = defaultdict(float)
    for t in trs:
        q = min(MAX_CT, int(risk // (t["risk"] * mk["pv"] + mk["base"])))
        daily[t["day"]] += q * (t["pts"] * mk["pv"] - mk["base"])
    pool = [daily.get(d, 0.0) for d in days]
    res = dict(pass_=0, fail=0, open=0, dtp=[], paid=0, usd=0.0, dd=[])
    for r in range(runs):
        bal = peak = best = 0.0
        floor, nd, ok = -2000.0, 0, None
        mdd = 0.0
        for k in range(horizon):
            p = rnd.choice(pool)
            bal += p
            nd += p != 0
            best = max(best, p)
            peak = max(peak, bal)
            mdd = min(mdd, bal - peak)
            if bal <= floor:
                ok = False
                break
            floor = min(peak - 2000.0, 0.0)
            if bal >= 3000 and best <= 0.40 * bal and nd >= 3:
                ok = True
                break
        res["dd"].append(mdd)
        if ok is None:
            res["open"] += 1
            continue
        if not ok:
            res["fail"] += 1
            continue
        res["pass_"] += 1
        res["dtp"].append(k + 1)
        bal = peak = 0.0
        floor, wins, got = -2000.0, 0, 0.0
        for k2 in range(horizon):
            p = rnd.choice(pool)
            bal += p
            if bal <= floor:
                break
            wins += p >= 150
            peak = max(peak, bal)
            floor = min(peak - 2000.0, 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, 2500) >= 250:
                amt = min(0.5 * bal, 2500)
                got += amt
                bal -= amt
                wins = 0
                peak = max(peak - amt, bal)
        res["usd"] += got
        res["paid"] += got > 0
    dd = sorted(res["dd"])
    return (f"pass {100 * res['pass_'] / runs:.0f}% · fail {100 * res['fail'] / runs:.0f}% · unfinished {100 * res['open'] / runs:.0f}% · "
            f"median {statistics.median(res['dtp']) if res['dtp'] else float('nan'):.0f} days to pass · payout {100 * res['paid'] / runs:.0f}% · "
            f"avg ${res['usd'] / runs:,.0f} withdrawn per $80 eval · eval max DD median ${statistics.median(dd):,.0f} / worst 5% ${dd[int(0.05 * runs)]:,.0f}")


def evaluate(results, store, tfs):
    print("\n================ PRE-REGISTERED SELECTION (in-sample Dec 2021 – Dec 2024 only) ================")
    for mkt in ("MNQ", "MES"):
        other = "MES" if mkt == "MNQ" else "MNQ"
        mk = MKT[mkt]
        cells = {k: v for k, v in results.items() if k[0] == mkt and v["IS"]["n"] >= 50}
        if not cells:
            print(f"{mkt}: no cell with >= 50 in-sample trades")
            continue
        best = max(cells, key=lambda k: cells[k]["IS"]["pf"])
        v = results[best]
        _, tf, entry, choch, R = best
        print(f"\n{mkt}: chosen {tf}-min · {entry} · CHoCH {'on' if choch else 'off'} · {R:.0f}R")
        print(f"  in-sample  {fmt(v['IS'])}")
        print(f"  OUT-OF-SAMPLE 2025-26 (read once) {fmt(v['OOS'])} · stress PF {v['OOSst']['pf']:.2f}")
        yrs = v["years"]
        print("  by year (per contract): " + " · ".join(f"{y} ${x:+,.0f}" for y, x in sorted(yrs.items())))
        nb = [results.get((mkt, tf, entry, choch, r)) for r in (1.0, 2.0, 3.0) if r != R and abs(r - R) <= 1.0]
        oth = results.get((other, tf, entry, choch, R))
        c = {
            "OOS PF >= 1.25 base & >= 1.10 stress": v["OOS"]["pf"] >= 1.25 and v["OOSst"]["pf"] >= 1.10,
            "every year > 0": all(x > 0 for x in yrs.values()),
            "in-sample t >= 3.2": v["IS"]["t"] >= 3.2,
            "neighbouring R profitable in-sample": all(x and x["IS"]["pf"] > 1 for x in nb),
            f"holds on {other} (OOS PF > 1)": bool(oth) and oth["OOS"]["pf"] > 1.0,
            "OOS trades >= 100": v["OOS"]["n"] >= 100,
        }
        for k_, ok in c.items():
            print(f"    {k_:<40} {'PASS' if ok else ('UNDERPOWERED' if 'trades' in k_ else 'FAIL')}")
        verdict = all(ok for k_, ok in c.items() if "trades" not in k_)
        print(f"  VERDICT {mkt}: {'PASS' if verdict else 'FAIL'}")
        trs = store[best]
        B = store[(mkt, tf, "bars")]
        real, rnd_mean, pct = random_entry_mc(B, trs, mk, runs=300 if tf == 1 else 1000)
        print(f"  Random-entry Monte Carlo: real ${real:+.2f}/ct vs random ${rnd_mean:+.2f}/ct · real beats {pct:.0f}% of random runs "
              f"({'PASS' if pct >= 95 else 'FAIL'} at 95%)")
        oos_days = sorted({d for d in B.full if d > IS_END})
        trs_oos = [t for t in trs if t["day"] > IS_END]
        for risk in (300.0, 400.0, 600.0):
            print(f"  Tradeify 50K Monte Carlo (2025-26 days, ${risk:.0f} risk){' · reference only, strategy failed' if not verdict else ''}: "
                  f"{prop_mc(trs_oos, mk, oos_days, risk)}")
    print("\nBest out-of-sample cells (information only, NOT a selection):")
    top = sorted(((k, v) for k, v in results.items() if v["OOS"]["n"] >= 30), key=lambda kv: -kv[1]["OOS"]["pf"])[:6]
    for k, v in top:
        print(f"  {k[0]} {k[1]}-min {k[2]} CHoCH {'on' if k[3] else 'off'} {k[4]:.0f}R: IS PF {v['IS']['pf']:.2f} (n {v['IS']['n']}) · "
              f"OOS PF {v['OOS']['pf']:.2f} (n {v['OOS']['n']})")


if __name__ == "__main__":
    main()
