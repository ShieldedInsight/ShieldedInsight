"""Python backtest of TruePath_Playbook_Phases_v2.0.pine on 15 years of 5-minute NQ / ES (Dec 18 2026).

A bar-by-bar copy of the Pine script's rules:
  * The phase is set at 09:00 from completed 09:30-16:00 sessions: VIX close of the previous trading day >= 18.03, or
    ATR14 / ATR100 >= 1.137 (NQ) / 1.12 (ES) -> VOLATILE; else ER20 >= 0.228 / 0.22 -> TRENDING; else CHOPPY.
  * Playbooks (default letters): NQ VOLATILE A,B,N,D,K,W · TRENDING D,E · CHOPPY B,E,G; ES stand aside in every phase.
  * Setups A (ORB v2.0 with the ML score and the key-level tilt), B (NR4 ORB), N (NR7 ORB), D (opening drive),
    E (wide first 15-min bar), K (Keltner 15-min), W (Williams), G (gap fade), C (overnight long), as in the script.
  * Book rules: max 3 trades a day, $2,000 daily limit counting open trades (closed at the bar close that breaches
    it), new trades sized inside the room left after every committed stop, no hedging (first trade sets the day's
    direction), 1 micro on CPI / NFP / FOMC days, halve risk under 50% cushion, flat 15:55.
  * Account modes: OFF (book rules only) and Tradeify Select 150K evaluation cycling ($9,000 target, $4,500 EOD
    trailing drawdown checked at every bar's worst point, 40% consistency); after a pass or fail a new evaluation
    starts the next day.
Fills: market orders at the next bar's open; stop entries at max(level, open) (long) / min (short); a stop is checked
on the fill bar, a target from the next bar; a bar that triggers both sides of a one-cancels-other pair fills the side
nearer the open. Costs: $1.55 commission per side + 1 tick slippage per side (MNQ $4.10, MES $5.60 per round turn).
Differences from TradingView: no bar magnifier (bar-level fills); half days (fewer than 75 regular-session bars) are
skipped instead of using the script's 2026-27 list; the ML coefficients are the final fit (data through 2026), so
setup A is in-sample for every year.
Usage: python phases_backtest.py <data15_dir>"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = {"NQ": dict(f="nq_5m.parquet", pv=2.0, tick=0.25, mk="MNQ", atrT=1.137, erT=0.228),
        "ES": dict(f="es_5m.parquet", pv=5.0, tick=0.25, mk="MES", atrT=1.12, erT=0.22)}
PLAYBOOKS = {
    "Phases v2.0 (as built)": {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DE", "CHOPPY": "BEG"},
                               "ES": {"VOLATILE": "", "TRENDING": "", "CHOPPY": ""}},
    "Always-on book (A + B + C every day)": {"NQ": {"VOLATILE": "ABC", "TRENDING": "ABC", "CHOPPY": "ABC"},
                                             "ES": {"VOLATILE": "", "TRENDING": "", "CHOPPY": ""}},
}
_xr = lambda k, d: (None if os.environ.get(k, d) in ("none", "") else float(os.environ.get(k, d)))
XR = dict(E=_xr("E_R", "1.5"), D=_xr("D_R", "none"), K=_xr("K_R", "none"), W=_xr("W_R", "none"), G_MIN=float(os.environ.get("G_MINR", "0")))
RISK = dict(A=600, B=300, N=300, D=300, E=300, K=300, W=300, G=300, C=650)
TGT = dict(B=2.0, N=3.0, E=1.5)
FOMC = set("2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14 2023-02-01 2023-03-22 "
           "2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13 2024-01-31 2024-03-20 2024-05-01 2024-06-12 "
           "2024-07-31 2024-09-18 2024-11-07 2024-12-18 2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 "
           "2025-10-29 2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09".split())
WF = None
if os.environ.get("ML_MODE") == "wf":     # walk-forward ORB-filter decisions from wf_scores.py (refit yearly on prior data)
    _w = pd.read_csv(os.path.join(HERE, "wf_scores_nq.csv"), parse_dates=["day"])
    WF = {d.date(): bool(k) for d, k in zip(_w.day, _w.keep)}
PER = (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026))


def z(x, mu, sd, w):
    return w * (x - mu) / sd


def sessions(path):
    if not os.path.exists(path) and os.path.exists(path.replace(".parquet", ".csv.gz")):
        path = path.replace(".parquet", ".csv.gz")
    d = pd.read_csv(path) if path.endswith(".csv.gz") else pd.read_parquet(path)
    ts = pd.to_datetime(d.ts, utc=True).dt.tz_convert("America/New_York") if path.endswith(".csv.gz") else pd.to_datetime(d.ts)
    m = (ts.dt.hour * 60 + ts.dt.minute).values
    sd = (ts + pd.to_timedelta((ts.dt.hour >= 18).astype(int), unit="D")).dt.date.values
    arr = {k: d[k].values.astype(float) for k in ("open", "high", "low", "close", "volume")}
    out = []
    bounds = np.flatnonzero(np.r_[True, sd[1:] != sd[:-1], True])
    for a, b in zip(bounds[:-1], bounds[1:]):
        day = sd[a]
        if day.weekday() >= 5:
            continue
        out.append((day, m[a:b], arr["open"][a:b], arr["high"][a:b], arr["low"][a:b], arr["close"][a:b], arr["volume"][a:b]))
    return out


class Account:
    def __init__(self, mode):
        self.mode = mode                     # "OFF" or "EVAL"
        self.dd, self.tgt, self.cons = 4500.0, 9000.0, 0.40
        self.eq = 150000.0
        self.reset()
        self.npass = self.nfail = 0
        self.log = []
        self.start_day = None
        self.pass_days = []

    def reset(self):
        self.start = self.eq
        self.peak = self.eq
        self.floor = self.eq - self.dd
        self.best = 0.0
        self.days = 0
        self.failed = self.passed = False

    def end_day(self, day_res, day=None):
        if self.mode != "EVAL":
            return
        if self.start_day is None:
            self.start_day = day
        self.days += 1
        self.best = max(self.best, day_res)
        if not (self.failed or self.passed) and self.eq - self.floor - 150 < 100:
            self.failed = True                   # too close to the floor to fund any trade (as v2.1: floor + buffer)
        if not (self.failed or self.passed):
            self.peak = max(self.peak, self.eq)
            self.floor = max(self.floor, self.peak - self.dd)
            prof = self.eq - self.start
            if prof >= self.tgt and self.best <= self.cons * prof:
                self.passed = True
        if self.passed or self.failed:
            self.log.append((self.start_day, "pass" if self.passed else "fail", self.days))
            if self.passed:
                self.npass += 1
                self.pass_days.append(self.days)
            else:
                self.nfail += 1
            self.reset()
            self.start_day = None


def run(mkt, books, acct_mode, data, cal):
    sp = SPEC[mkt]
    pv, tick = sp["pv"], sp["tick"]
    cost = 2 * (1.55 + tick * pv)
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close
    vx3 = pd.read_csv(os.path.join(data, "VIX3M.csv"), parse_dates=["date"]).set_index("date").close
    vdates = vix.index.values
    S = sessions(os.path.join(data, sp["f"]))
    acc = Account(acct_mode)
    H = dict(O=[], H=[], L=[], C=[], W=[])                 # completed full RTH sessions
    mlAtr, fullRng, trades, daily = [], [], [], {}
    pdH = pdL = None
    week_hl = {}
    C_pos = None                                             # overnight position carried into the session
    ema20 = atr15 = pc15 = None
    pstart = os.environ.get("PAPER_START")
    for (day, m, o, h, l, c, v) in S:
        if pstart and str(day) == pstart:          # paper account opens here: earlier sessions are warm-up only
            acc.mode, acc.eq = "EVAL", 150000.0
            acc.reset(); acc.npass = acc.nfail = 0; acc.log = []; acc.start_day = None
            trades.clear(); daily.clear()
        wk = day.isocalendar()[:2]
        prev_wk = (day - dt.timedelta(days=7)).isocalendar()[:2]
        rth = (m >= 570) & (m < 960)
        dstr = str(day)
        isData = dstr in cal["cpi"] or dstr in cal["nfp"] or dstr in FOMC
        full = rth.sum() >= 75
        # ---------- previous-day bookkeeping happens at 18:00 (start of this session) ----------
        day_start = acc.eq
        trades_today, dayDir, halt = 0, 0, False
        committed = {}                                       # letter -> (risk $, contracts)
        pending = []                                         # dicts: k, dir, lvl (None=market), stop, tgt, q, oca
        open_pos = []                                        # dicts: k, dir, entry, stop, tgt, q, bar
        n = len(H["C"])
        # daily stats known at the session start
        adr = np.mean(np.array(H["H"][-14:]) - np.array(H["L"][-14:])) if n >= 14 else None
        pH, pL, pC = (H["H"][-1], H["L"][-1], H["C"][-1]) if n else (None, None, None)
        rng = (np.array(H["H"]) - np.array(H["L"])) if n else np.array([])
        nr4 = n >= 4 and rng[-1] <= rng[-4:].min()
        nr7 = n >= 7 and rng[-1] <= rng[-7:].min()
        avgRng = np.mean(fullRng[-20:]) if len(fullRng) >= 20 else None
        pw = week_hl.get(prev_wk)
        phase, book = "n/a", ""
        # VIX closes before this trading day
        iv = np.searchsorted(vdates, np.datetime64(day), side="left")
        vixD1 = vix.iloc[iv - 1] if iv >= 1 else np.nan
        vixD6 = vix.iloc[iv - 6] if iv >= 6 else np.nan
        i3 = np.searchsorted(vx3.index.values, np.datetime64(day), side="left")
        vx3D1 = vx3.iloc[i3 - 1] if i3 >= 1 else np.nan
        if n >= 101:
            a14, a100 = rng[-14:].mean(), rng[-100:].mean()
            Cs = np.array(H["C"][-21:])
            den = np.abs(np.diff(Cs)).sum()
            er = abs(Cs[-1] - Cs[0]) / den if den > 0 else 0.0
            vol = (not np.isnan(vixD1) and vixD1 >= 18.03) or a14 / a100 >= sp["atrT"]
            phase = "VOLATILE" if vol else ("TRENDING" if er >= sp["erT"] else "CHOPPY")
            book = books[mkt][phase]

        def acct_floor_room():
            if acc.mode != "EVAL":
                return 1e18
            return acc.eq - acc.floor

        def allow(want):
            r = want
            if acc.mode == "EVAL" and acc.eq - acc.floor < 0.5 * acc.dd:
                r = max(200.0, r * 0.5)
            comm = sum(x[0] for x in committed.values())
            room = 2000 + (acc.eq - day_start) - 150 - comm
            if acc.mode == "EVAL":
                room = min(room, acc.eq - acc.floor - 150 - comm)
            return min(r, room)

        def qty(risk_usd, pts):
            per = pts * pv + cost
            q = int(risk_usd // per) if pts > 0 and risk_usd > 0 else 0
            q = min(q, 120 - sum(x[1] for x in committed.values()))
            if isData:
                q = 1 if risk_usd >= per and 120 - sum(x[1] for x in committed.values()) >= 1 else 0
            return q

        def arm(k, d, want, ref, lvl, stop, rmult, oca=None, both=None):
            pts = abs(ref - stop) if both is None else both
            q = qty(allow(want), pts)
            if q < 1 or pts <= 0:
                return q
            committed[k] = (q * (pts * pv + cost), q)
            if both is None:
                tgt = None if rmult is None else ref + d * rmult * pts
                pending.append(dict(k=k, d=d, lvl=lvl, stop=stop, tgt=tgt, q=q, oca=oca))
            return q

        # ---------- overnight C from the 18:00 bar close (uses the latest phase's book) ----------
        state = dict(aDir=0, aH=None, aL=None, aVoid=False, armed=set(), mOr=None, phase=phase)
        on_hi = on_lo = on_o = on_c = None
        fnum = fden = 0.0
        mor = [None, None, None, None]           # 09:00-10:00 O H L C
        r30 = [None, None, None, 0]              # H L C n
        f15 = [None, None, 0]
        rthO = None
        rthHLC = [None, None, None, 0]
        klRthH = klRthL = None
        klOnH = klOnL = None
        for j in range(len(m)):
            mi = m[j]
            # ---- fills at this bar ----
            new_fills = []
            if pending:
                still = []
                trig = []
                for p in pending:
                    if p["lvl"] is None:
                        trig.append((p, o[j]))
                    elif p["d"] == 1 and h[j] >= p["lvl"]:
                        trig.append((p, max(p["lvl"], o[j])))
                    elif p["d"] == -1 and l[j] <= p["lvl"]:
                        trig.append((p, min(p["lvl"], o[j])))
                    else:
                        still.append(p)
                # one-cancels-other: keep the side nearer the open
                taken_oca = {}
                for p, px in sorted(trig, key=lambda t: abs((t[0]["lvl"] if t[0]["lvl"] is not None else o[j]) - o[j])):
                    if p["oca"] and p["oca"] in taken_oca:
                        continue
                    if p["oca"]:
                        taken_oca[p["oca"]] = True
                    new_fills.append((p, px))
                still = [p for p in still if not (p["oca"] and p["oca"] in taken_oca)]
                pending = still
            for p, px in new_fills:
                if p["k"] != "C" and dayDir == 0:
                    dayDir = p["d"]
                tgt = p["tgt"]
                if p.get("tgt_from_fill"):
                    tgt = px + p["d"] * p["tgt_from_fill"] * abs(px - p["stop"])
                open_pos.append(dict(k=p["k"], d=p["d"], e=px, stop=p["stop"], tgt=tgt, q=p["q"], j=j, ph=state["phase"],
                                     risk=p["q"] * (abs(px - p["stop"]) * pv + cost)))
                trades_today += 1
            # ---- exits ----
            keep = []
            for ps in open_pos:
                x = None
                if (ps["d"] == 1 and l[j] <= ps["stop"]) or (ps["d"] == -1 and h[j] >= ps["stop"]):
                    x = (min(ps["stop"], o[j]) if ps["d"] == 1 else max(ps["stop"], o[j])) if j > ps["j"] else ps["stop"]
                elif ps["tgt"] is not None and j > ps["j"] and ((ps["d"] == 1 and h[j] >= ps["tgt"]) or (ps["d"] == -1 and l[j] <= ps["tgt"])):
                    x = ps["tgt"]
                if x is None:
                    keep.append(ps)
                else:
                    pnl = ps["q"] * (ps["d"] * (x - ps["e"]) * pv - cost)
                    acc.eq += pnl
                    trades.append(dict(day=day, k=ps["k"], d=ps["d"], q=ps["q"], pnl=pnl, phase=ps["ph"], risk=ps.get("risk", np.nan)))
                    committed.pop(ps["k"], None)
            open_pos = keep
            # ---- no hedging, trade cap ----
            if dayDir:
                pending = [p for p in pending if p["d"] == dayDir or p["k"] == "C"]
            if trades_today >= 3 and pending:
                for p in pending:
                    if not any(ps["k"] == p["k"] for ps in open_pos):
                        committed.pop(p["k"], None)
                pending = []
            # ---- worst point: floor (real time) and daily limit ----
            openW = sum(ps["q"] * (ps["d"] * ((l[j] if ps["d"] == 1 else h[j]) - ps["e"]) * pv) for ps in open_pos)
            worst = acc.eq + openW
            breach_floor = acc.mode == "EVAL" and not (acc.failed or acc.passed) and worst <= acc.floor
            if breach_floor:
                acc.failed = True
            if worst - day_start <= -2000 or breach_floor:
                halt = True
            # ---- session bookkeeping (as the Pine accumulators) ----
            if mi >= 1080 or mi < 540:
                on_o = o[j] if on_o is None else on_o
                on_c = c[j]
                on_hi = h[j] if on_hi is None else max(on_hi, h[j])
                on_lo = l[j] if on_lo is None else min(on_lo, l[j])
                fnum += v[j] if c[j] > o[j] else (-v[j] if c[j] < o[j] else 0.0)
                fden += v[j]
            if 540 <= mi < 600:
                mor[0] = o[j] if mor[0] is None else mor[0]
                mor[1] = h[j] if mor[1] is None else max(mor[1], h[j])
                mor[2] = l[j] if mor[2] is None else min(mor[2], l[j])
                mor[3] = c[j]
            if 570 <= mi < 960:
                rthO = o[j] if rthO is None else rthO
                rthHLC = [h[j] if rthHLC[0] is None else max(rthHLC[0], h[j]), l[j] if rthHLC[1] is None else min(rthHLC[1], l[j]), c[j], rthHLC[3] + 1]
                klRthH = h[j] if klRthH is None else max(klRthH, h[j])
                klRthL = l[j] if klRthL is None else min(klRthL, l[j])
                if mi < 600:
                    r30 = [h[j] if r30[0] is None else max(r30[0], h[j]), l[j] if r30[1] is None else min(r30[1], l[j]), c[j], r30[3] + 1]
                if mi < 585:
                    f15 = [h[j] if f15[0] is None else max(f15[0], h[j]), l[j] if f15[1] is None else min(f15[1], l[j]), f15[2] + 1]
            elif mi >= 1080 or mi < 570:
                klOnH = h[j] if klOnH is None else max(klOnH, h[j])
                klOnL = l[j] if klOnL is None else min(klOnL, l[j])
            if (mi + 5) % 15 == 0 and j >= 2:
                h3, l3 = h[j - 2:j + 1].max(), l[j - 2:j + 1].min()
                tr = None if pc15 is None else max(h3 - l3, abs(h3 - pc15), abs(l3 - pc15))
                ema20 = c[j] if ema20 is None else ema20 + 2.0 / 21.0 * (c[j] - ema20)
                if tr is not None:
                    atr15 = tr if atr15 is None else atr15 + (tr - atr15) / 14.0
                pc15 = c[j]
            # ---- stop conditions: close everything at this bar's close ----
            if halt and open_pos:
                for ps in open_pos:
                    pnl = ps["q"] * (ps["d"] * (c[j] - ps["e"]) * pv - cost)
                    acc.eq += pnl
                    trades.append(dict(day=day, k=ps["k"], d=ps["d"], q=ps["q"], pnl=pnl, phase=ps["ph"], risk=ps.get("risk", np.nan)))
                open_pos, pending, committed = [], [], {}
            blockNew = halt or trades_today >= 3 or (acc.mode == "EVAL" and (acc.failed or acc.passed))
            ok = (not blockNew) and full
            # ---- C: overnight long, armed at the 18:00 bar close; exit on the 09:25 bar close ----
            if j == 0 and mi >= 1080 and not blockNew and avgRng and "C" in run.last_book.get(mkt, ""):
                stp = c[j] - np.floor(0.5 * avgRng / tick) * tick
                arm("C", 1, RISK["C"], c[j], None, stp, None)
            if 565 <= mi < 1080 and any(ps["k"] == "C" for ps in open_pos):
                for ps in [ps for ps in open_pos if ps["k"] == "C"]:
                    pnl = ps["q"] * ((c[j] - ps["e"]) * pv - cost)
                    acc.eq += pnl
                    trades.append(dict(day=day, k="C", d=1, q=ps["q"], pnl=pnl, phase=ps["ph"], risk=ps.get("risk", np.nan)))
                    committed.pop("C", None)
                open_pos = [ps for ps in open_pos if ps["k"] != "C"]
            if mi == 540:
                state["phase"] = phase
                run.last_book[mkt] = book
            # ---- setups at bar closes ----
            if ok and mkt != "GC" and adr is not None and pH is not None:
                if mi == 570:
                    o0 = rthO
                    if "W" in book and "W" not in state["armed"]:
                        r = pH - pL
                        up, dn = o0 + 0.4 * r, o0 - 0.4 * r
                        q = qty(allow(RISK["W"]), 0.4 * r)
                        if q >= 1:
                            committed["W"] = (q * (0.4 * r * pv + cost), q)
                            state["armed"].add("W")
                            for d_, lv in ((1, up), (-1, dn)):
                                if dayDir in (0, d_):
                                    pending.append(dict(k="W", d=d_, lvl=lv, stop=o0, tgt=(None if XR["W"] is None else lv + d_ * XR["W"] * abs(lv - o0)), q=q, oca="W"))
                    if "G" in book and "G" not in state["armed"]:
                        g = o0 - pC
                        if 0.2 * adr <= abs(g) <= adr:
                            s = -1 if g > 0 else 1
                            if (pC - c[j]) * s > 0 and dayDir in (0, s):
                                stp = c[j] - s * 0.5 * adr
                                q = arm("G", s, RISK["G"], c[j], None, stp, abs(pC - c[j]) / abs(c[j] - stp)) if abs(pC - c[j]) / abs(c[j] - stp) >= XR["G_MIN"] else 0
                                if q >= 1:
                                    state["armed"].add("G")
                                    pending[-1]["tgt"] = pC
                if mi == 580 and "E" in book and "E" not in state["armed"] and f15[2] == 3 and f15[0] - f15[1] >= 0.3 * adr:
                    pos = (c[j] - f15[1]) / (f15[0] - f15[1])
                    for s, stp in ((1, f15[1]), (-1, f15[0])):
                        if ((s == 1 and pos >= 0.75) or (s == -1 and pos <= 0.25)) and dayDir in (0, s):
                            if arm("E", s, RISK["E"], c[j], None, stp, XR["E"]) >= 1:
                                state["armed"].add("E")
                                pending[-1]["tgt"] = None
                                pending[-1]["tgt_from_fill"] = XR["E"]
            if mi == 595 and mor[0] is not None:
                state["aH"], state["aL"] = mor[1], mor[2]
                aDir = 1 if mor[3] > mor[0] else (-1 if mor[3] < mor[0] else 0)
                state["aDir"] = aDir
                atr = None
                if n >= 14:
                    atr = rng[-14:].mean()
                    mlAtr.append(atr)
                    if len(mlAtr) > 47:
                        mlAtr.pop(0)
                if ok and mkt == "NQ" and "A" in book and aDir and dayDir in (0, aDir) and n >= 21 and atr and rthO is not None \
                        and on_o is not None and fden > 0 and not np.isnan(vixD1) and not np.isnan(vixD6) and not np.isnan(vx3D1) and len(mlAtr) >= 20:
                    atr60 = float(np.median(mlAtr))
                    w0 = mor[1] - mor[2]
                    medW = float(np.median(H["W"][-20:]))
                    pc = H["C"][-1]
                    s = np.sign(mor[3] - mor[0])
                    sma20 = float(np.mean(H["C"][-20:]))
                    dow = day.weekday()
                    dom = day.day
                    zz = -0.22139
                    zz += z(w0 / atr, 0.49124, 0.21534, 0.11636)
                    zz += z(w0 / medW, 1.12863, 0.50770, 0.00889)
                    zz += z((on_hi - on_lo) / atr, 0.68575, 0.36884, 0.02097)
                    zz += z((H["H"][-1] - H["L"][-1]) / atr, 1.02108, 0.43019, -0.08177)
                    zz += z(atr / atr60, 1.07075, 0.33956, -0.03327)
                    zz += z(vixD1, 18.16120, 6.71172, 0.07523)
                    zz += z(vixD1 / vx3D1, 0.89356, 0.07423, 0.01966)
                    zz += z(dow, 2.00922, 1.39876, 0.05871)
                    zz += z(1.0 if (dom <= 3 or dom >= 27) else 0.0, 0.23805, 0.42589, -0.04021)
                    zz += z((mor[3] - mor[0]) / w0 * s, 0.51209, 0.25429, 0.15800)
                    zz += z(((mor[3] - mor[2]) / w0 - 0.5) * s, 0.29401, 0.16210, -0.08132)
                    zz += z((r30[2] - rthO) / atr * s, 0.25356, 0.20905, -0.04984)
                    zz += z((rthO - pc) / atr * s, 0.00351, 0.52687, 0.04521)
                    zz += z((on_c - on_o) / atr * s, -0.00508, 0.45942, 0.01646)
                    zz += z(fnum / fden * s, -0.00190, 0.12556, 0.08433)
                    zz += z((pc - H["O"][-1]) / atr * s, -0.00343, 0.67178, -0.06396)
                    zz += z((pc - H["C"][-6]) / atr * s, 0.04493, 1.81069, -0.06508)
                    zz += z((pc - sma20) / atr * s, 0.04197, 2.08709, 0.12044)
                    zz += z((vixD1 / vixD6 - 1) * s, 0.00312, 0.17775, -0.08429)
                    zz += z(s, 0.08811, 0.99611, 0.11416)
                    p_ml = 1 / (1 + np.exp(-zz))
                    aH, aL = mor[1], mor[2]
                    ml_ok = (WF.get(day, False) if WF is not None else p_ml >= 0.475)
                    if ml_ok and aH > aL:
                        disp = abs(mor[3] - mor[0]) / atr >= 0.28
                        lvls = [x for x in (pdH, pdL, klOnH, klOnL, pw[0] if pw else None, pw[1] if pw else None) if x is not None]
                        ahead = [x for x in lvls if (x > aH if aDir == 1 else x < aL)]
                        near = (min(ahead) if aDir == 1 else max(ahead)) if ahead else None
                        room = near is None or abs(near - (aH if aDir == 1 else aL)) / (aH - aL) >= 1.0
                        want = RISK["A"] * (1.5 if disp else 1.0) * (1.25 if room else 0.75)
                        ref, stp = (aH, aL) if aDir == 1 else (aL, aH)
                        q = arm("A", aDir, want, ref, ref, stp, 3.0)
                        if q < 1 and not isData:
                            al = allow(want)
                            cap = np.floor(max(0.0, (al - cost) / pv) / tick) * tick
                            if cap >= 4 * tick:
                                arm("A", aDir, want, ref, ref, ref - aDir * cap, 1.5)
                        if "A" in committed:
                            state["armed"].add("A")
                if ok and mkt != "GC" and r30[3] == 6 and r30[0] > r30[1]:
                    for k, flag, R in (("B", nr4, float(os.environ.get("B_R", "2.0"))), ("N", nr7, 3.0)):
                        if k in book and flag and k not in state["armed"]:
                            pts = r30[0] - r30[1]
                            q = qty(allow(RISK[k]), pts)
                            if q >= 1:
                                committed[k] = (q * (pts * pv + cost), q)
                                state["armed"].add(k)
                                if dayDir in (0, 1):
                                    pending.append(dict(k=k, d=1, lvl=r30[0], stop=r30[1], tgt=r30[0] + R * pts, q=q, oca=k))
                                if dayDir in (0, -1):
                                    pending.append(dict(k=k, d=-1, lvl=r30[1], stop=r30[0], tgt=r30[1] - R * pts, q=q, oca=k))
                    if "D" in book and "D" not in state["armed"] and adr is not None and rthO is not None:
                        mv = c[j] - rthO
                        mid = (r30[0] + r30[1]) / 2
                        if abs(mv) >= 0.4 * adr and ((mv > 0 and c[j] > mid) or (mv < 0 and c[j] < mid)):
                            s = 1 if mv > 0 else -1
                            if dayDir in (0, s) and arm("D", s, RISK["D"], c[j], None, mid, XR["D"]) >= 1:
                                state["armed"].add("D")
            if ok and mkt != "GC" and "K" in book and "K" not in state["armed"] and (mi + 5) % 15 == 0 and 600 <= mi < 900 and atr15:
                for s in (1, -1):
                    if (s == 1 and c[j] > ema20 + 2.5 * atr15) or (s == -1 and c[j] < ema20 - 2.5 * atr15):
                        if dayDir in (0, s) and arm("K", s, RISK["K"], c[j], None, ema20, XR["K"]) >= 1:
                            state["armed"].add("K")
                        break
            # first break for A
            if 600 <= mi < 960 and state["aDir"] and not state["aVoid"] and state["aH"] is not None:
                if (state["aDir"] == 1 and l[j] <= state["aL"]) or (state["aDir"] == -1 and h[j] >= state["aH"]):
                    state["aVoid"] = True
                    if any(p["k"] == "A" for p in pending):
                        pending = [p for p in pending if p["k"] != "A"]
                        committed.pop("A", None)
            # end of the entry window
            if 900 <= mi < 1080 and pending:
                for p in pending:
                    if p["k"] != "C" and not any(ps["k"] == p["k"] for ps in open_pos):
                        committed.pop(p["k"], None)
                pending = [p for p in pending if p["k"] == "C"]
            # flat 15:55 (close of the 15:50 bar) and the session's last bar
            if (mi == 950 or j == len(m) - 1) and open_pos:
                for ps in open_pos:
                    if ps["k"] == "C" and j != len(m) - 1:
                        continue
                    pnl = ps["q"] * (ps["d"] * (c[j] - ps["e"]) * pv - cost)
                    acc.eq += pnl
                    trades.append(dict(day=day, k=ps["k"], d=ps["d"], q=ps["q"], pnl=pnl, phase=ps["ph"], risk=ps.get("risk", np.nan)))
                    committed.pop(ps["k"], None)
                open_pos = [ps for ps in open_pos if ps["k"] == "C" and j != len(m) - 1]
        # ---------- end of session ----------
        daily[day] = acc.eq - day_start
        acc.end_day(acc.eq - day_start, day)
        if rth.any():
            pdH, pdL = klRthH, klRthL
        if full and mor[0] is not None:
            H["O"].append(rthO); H["H"].append(rthHLC[0]); H["L"].append(rthHLC[1]); H["C"].append(rthHLC[2]); H["W"].append(mor[1] - mor[2])
            for kk in H:
                if len(H[kk]) > 120:
                    H[kk].pop(0)
        fullRng.append(h.max() - l.min())
        whl = week_hl.get(wk)
        week_hl[wk] = (h.max(), l.min()) if whl is None else (max(whl[0], h.max()), min(whl[1], l.min()))
    return pd.DataFrame(trades), pd.Series(daily), acc


run.last_book = {}


def report(name, T, Dd, acc, mkt):
    print(f"\n=== {name} · {SPEC[mkt]['mk']} · account {acc.mode} ===")
    if T.empty:
        print("  no trades (stand aside in every phase)")
        return
    T["yr"] = pd.to_datetime(T.day).dt.year
    Dd.index = pd.to_datetime(Dd.index)
    for lab, a, b in PER + (("2012-26", 2012, 2026),):
        t = T[(T.yr >= a) & (T.yr <= b)]
        d = Dd[(Dd.index.year >= a) & (Dd.index.year <= b)]
        if t.empty:
            continue
        gw, gl = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
        eq = d.cumsum()
        print(f"  {lab}: trades {len(t):5d} ({len(t)/max(1,(b-a+1)):.0f}/yr) PF {gw/gl if gl else float('nan'):.2f} win {100*(t.pnl>0).mean():.0f}% "
              f"net ${t.pnl.sum():+10,.0f} max DD ${(eq-eq.cummax()).min():+9,.0f} Sharpe {d.mean()/d.std()*np.sqrt(252) if d.std() else 0:.2f}")
    if acc.mode == "EVAL":
        L = pd.DataFrame(acc.log, columns=["start", "res", "days"])
        L["yr"] = pd.to_datetime(L.start).dt.year
        for lab, a, b in PER + (("2012-26", 2012, 2026),):
            g = L[(L.yr >= a) & (L.yr <= b)]
            p_, f_ = (g.res == "pass").sum(), (g.res == "fail").sum()
            md = g.days[g.res == "pass"].median()
            print(f"  Select 150K evaluations started {lab}: passed {p_}, failed {f_} (pass rate {100*p_/max(1,p_+f_):.0f}%), "
                  f"median {md:.0f} trading days to pass")
        return
    print("  By setup (2012-17 / 2018-21 / 2022-26: trades, PF):")
    for k, g in T.groupby("k"):
        parts = []
        for lab, a, b in PER:
            t = g[(g.yr >= a) & (g.yr <= b)]
            gl = -t.pnl[t.pnl < 0].sum()
            parts.append(f"{len(t):4d} {t.pnl[t.pnl>0].sum()/gl if gl else float('nan'):5.2f}")
        print(f"    {k}: " + " | ".join(parts) + f"  net ${g.pnl.sum():+,.0f}")
    print("  By phase (2012-17 / 2018-21 / 2022-26: trades, PF):")
    for ph, g in T.groupby("phase"):
        parts = []
        for lab, a, b in PER:
            t = g[(g.yr >= a) & (g.yr <= b)]
            gl = -t.pnl[t.pnl < 0].sum()
            parts.append(f"{len(t):4d} {t.pnl[t.pnl>0].sum()/gl if gl else float('nan'):5.2f}")
        print(f"    {ph:<9}: " + " | ".join(parts))


def main():
    data = sys.argv[1]
    dd = os.path.join(HERE, "data_days")
    rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
    cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
    for name, books in PLAYBOOKS.items():
        for mkt in ("NQ", "ES"):
            if mkt == "ES" and "Always-on" in name:
                continue
            for mode in ("OFF", "EVAL"):
                run.last_book = {}
                T, Dd, acc = run(mkt, books, mode, data, cal)
                report(name, T, Dd, acc, mkt)
                if mode == "OFF" and not T.empty:
                    T.to_csv(os.path.join(HERE, f"phases_bt_trades_{mkt}_{'phases' if 'Phases' in name else 'alwayson'}.csv"), index=False)


if __name__ == "__main__":
    main()
