#!/usr/bin/env python3
"""TruePath forward test: two weeks of paper trading on a simulated Tradeify Select 50K account.

The rules below were frozen BEFORE the first forward session (2026-11-30). Research of 2026-11-28 on
hourly NQ / ES futures, Jul 2024 - Nov 25 2026 (all data, 2026 included): four candidates, the
opening-range rule kept; one refinement adopted for MES only because it beat the plain rule in each of
H2 2024, 2025 and 2026 (skip days whose range is wider than 1.5x its 20-session median); MES $300
chosen for the account, then raised to $400 risk (~3 contracts) on request (Select 50K simulation:
$400 84% passed / 12% failed, median 57 sessions; $300 91% / 0%, 116; $500 80% / 20%).
Each run settles every finished session of the window that is not in the ledger yet, from Yahoo
5-minute bars, so a missed run is caught up later. Nothing here places an order.

  python3 forward.py settle        # settle finished sessions, update the account and the report
  python3 forward.py status        # print the account and the trades so far

Rules (MES in the account, MNQ logged alongside as a shadow, not in the account):
  range   high / low of 09:00-10:00 ET (5-minute bars 09:00..09:55)
  side    the 09:00-10:00 candle: close above its open -> long only, below -> short only
  entry   the FIRST touch of a range edge between 10:00 and 15:00 must be on that side, else no
          trade; stop order at the edge (a gap past it fills at the bar's open)
  stop    the other edge;  target 3R;  flat at 15:55 ET
  ties    a bar that touches both edges before entry -> no trade; a bar touching stop and target ->
          stop; the entry bar can only stop out
  filter  MES only: skip the day if the range is wider than 1.5x the median range of the prior 20 sessions
  size    contracts = floor(risk / (range x point value + costs)); MES $400, MNQ $500; 0 -> skip
  momentum  HALF the risk when the side is against the sign of the last 5 sessions' return
          (K&S 2018 10.4 as a size filter; adopted Nov 29, before the first session). Plain
          sizing is logged alongside as a shadow account.
  costs   $1.55 commission + 1 tick slippage per side

Overnight mean reversion (MES-ON, logged as a shadow, not in the account; added Nov 29):
  if the prior cash session (09:30-16:00 ET) closed below its open -> long MES at the 18:00
  open, stop 0.5 x daily ATR(14) below entry, exit at the 09:00 open; risk $200 per trade, but
  never less than 1 MES (in high volatility 1 contract risks more; the note shows the real risk).
  Research: hourly ES/NQ Jul 2024 - Nov 2026, positive every year on both markets.

Overnight reversal on MNQ (MNQ-ON, shadow, 1 MNQ; added Dec 1 after the mean-reversion grid,
research/MR_RESULTS.md): if the prior cash session closed down (16:00 close below the 09:00 open)
-> long 1 MNQ at the 18:00 open, stop 2 x ATR(14) of hourly bars before the entry, exit at the
09:00 open. Hourly research PF 2.00 / 1.13 / 1.34 in 2024 / 2025 / 2026, ~105 trades a year.

ORB with overnight order flow (MNQ-OF, shadow, $400 risk; added Dec 2, research/RESULTS_15Y.md):
the MNQ ORB above, but only when the overnight net flow (18:00 -> 09:00, from 1-minute candles:
+volume on up bars, -volume on down bars) has the same sign as the side; target 1.5R. Research on
NQ 2020-2026 with this proxy: design PF 1.34, check Jul 2025 - Nov 2026 PF 1.18, win 57%.

Capped stop on wide days (MNQ-CAP, shadow, $400; added Dec 2, research/wide_lab.py): the MNQ ORB at $400, and on
days whose range is too wide for 1 contract, 1 contract with the stop capped at (risk - costs) / $2 and the
target 1.5x that stop (the first-break rule still uses the range edges). This is bot v1.8's default.

ML-filtered ORB (MNQ-ML, shadow, $400; added Dec 4, TruePath_ML_v1.9.pine / ml_live.py): the MNQ-CAP trade without
the half-size rule, taken only when the logistic ORB-win model scores >= 0.4286 at 10:00 (research/ml_orb.py,
setup D: walk-forward 2022-26 PF 1.38).

ML v2.0 (MNQ-ML2, shadow; added Dec 5, TruePath_ML_v2.0.pine): as MNQ-ML but only days scoring >= 0.4750 (top ~40%)
and $600 risk on displacement days (|09:00-10:00 body| >= 0.28 x ATR), $400 otherwise (research/combo_lab.py).
"""
import csv
import datetime as dt
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from truepath import fetch_bars, PLANS, NY, mom5  # noqa: E402

RULES_VERSION = "TP-ORB-forward-4 (frozen 2026-11-29)"
START, END = dt.date(2026, 11, 30), dt.date(2026, 12, 11)
PLAN = "select50"
MARKETS = {  # role: account = counts toward the prop account; shadow = logged only
    "MES": dict(yahoo="ES=F", pv=5.0, tick=0.25, risk=400.0, role="account", max_width=1.5),
    "MNQ": dict(yahoo="NQ=F", pv=2.0, tick=0.25, risk=500.0, role="shadow", max_width=None),
}
COMM, SLIP, TARGET_R = 1.55, 1, 3.0
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
OUT = os.path.join(ROOT, "trader", "truepath", "forward")
LEDGER = os.path.join(OUT, "ledger.csv")
FIELDS = ["date", "sym", "role", "or_high", "or_low", "width", "side", "result", "entry_time", "entry",
          "stop", "target", "exit_time", "exit", "qty", "qty_full", "trend_5d", "pts", "pnl1", "pnl", "R", "note", "rules", "code", "settled_at"]


def hm(t):
    return t.hour * 60 + t.minute


def or_width(bars, day):
    orb = [x for x in bars if x[0].date() == day and 9 * 60 <= hm(x[0]) < 10 * 60]
    return max(x[2] for x in orb) - min(x[3] for x in orb) if len(orb) >= 12 else None


def prior_median_width(bars, day, n=20):
    days = sorted({x[0].date() for x in bars if x[0].date() < day and x[0].weekday() < 5})
    w = [v for v in (or_width(bars, d) for d in days) if v is not None][-n:]
    if len(w) < n:
        return None
    w.sort()
    return (w[n // 2 - 1] + w[n // 2]) / 2


def settle_day(bars, day, m, mom=0):
    """One session from 5-minute bars -> ledger row (dict), or None if the data is incomplete."""
    b = [x for x in bars if x[0].date() == day and 9 * 60 <= hm(x[0]) < 15 * 60 + 55]
    orb = [x for x in b if hm(x[0]) < 10 * 60]
    after = [x for x in b if hm(x[0]) >= 10 * 60]
    if len(orb) < 12 or not after or hm(after[-1][0]) < 15 * 60 + 50:
        return None
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    w = hi - lo
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    cost = 2 * (COMM + SLIP * m["tick"] * m["pv"])
    per_ct = w * m["pv"] + cost
    qty_full = int(m["risk"] // per_ct) if w > 0 else 0
    half = bool(mom) and side != 0 and mom != side
    qty = int(m["risk"] * (0.5 if half else 1.0) // per_ct) if w > 0 else 0
    row = dict(date=day.isoformat(), or_high=hi, or_low=lo, width=round(w, 2),
               side={1: "long", -1: "short", 0: "none"}[side], qty=qty, qty_full=qty_full,
               trend_5d={1: "up", -1: "down", 0: ""}[mom], pts=0, pnl1=0.0, pnl=0.0, R=0.0, note="")
    if side == 0 or w <= 0:
        return {**row, "result": "no trade", "note": "flat opening candle"}
    if m.get("max_width"):
        med = prior_median_width(bars, day)
        if med is None:
            return None
        if w > m["max_width"] * med:
            return {**row, "result": "no trade", "note": f"range {w:.2f} > {m['max_width']}x 20-day median {med:.2f}"}
    entry = stop = tgt = None
    i_fill = None
    for i, x in enumerate(after):
        if hm(x[0]) >= 15 * 60:
            break
        up, dn = x[2] >= hi, x[3] <= lo
        if up and dn:
            return {**row, "result": "no trade", "note": f"both edges in the {x[0]:%H:%M} bar"}
        if not (up or dn):
            continue
        d = 1 if up else -1
        if d != side:
            return {**row, "result": "no trade", "note": f"first break {'up' if d == 1 else 'down'} at {x[0]:%H:%M}, against the side"}
        edge = hi if d == 1 else lo
        entry = max(edge, x[1]) if d == 1 else min(edge, x[1])
        stop, tgt = (lo, entry + TARGET_R * w) if d == 1 else (hi, entry - TARGET_R * w)
        i_fill = i
        break
    if entry is None:
        return {**row, "result": "no trade", "note": "no break before 15:00"}
    if qty_full == 0:
        return {**row, "result": "skipped", "note": f"range {w:.2f} pts: 1 contract would risk ${per_ct:.0f} > ${m['risk']:.0f}",
                "entry_time": f"{after[i_fill][0]:%H:%M}", "entry": entry, "stop": stop, "target": tgt}
    x_px = x_t = outcome = None
    for j in range(i_fill, len(after)):
        x = after[j]
        hit_s = x[3] <= stop if side == 1 else x[2] >= stop
        hit_t = (x[2] >= tgt if side == 1 else x[3] <= tgt) and j > i_fill
        if hit_s:
            x_px = min(stop, x[1]) if side == 1 and j > i_fill else max(stop, x[1]) if j > i_fill else stop
            x_t, outcome = x[0], "stop"
            break
        if hit_t:
            x_px, x_t, outcome = tgt, x[0], "target"
            break
    if outcome is None:
        x_px, x_t, outcome = after[-1][4], after[-1][0], "end of day"
    pts = side * (x_px - entry)
    pnl1 = pts * m["pv"] - cost
    pnl = qty * pnl1
    note = ("half size: against the 5-day trend" if half else "") + ("; half size rounds to 0 contracts (no trade)" if half and qty == 0 else "")
    return {**row, "result": outcome if qty > 0 else "skipped", "note": note, "pnl1": round(pnl1, 2), "entry_time": f"{after[i_fill][0]:%H:%M}", "entry": round(entry, 2), "stop": round(stop, 2),
            "target": round(tgt, 2), "exit_time": f"{x_t:%H:%M}", "exit": round(x_px, 2), "pts": round(pts, 2),
            "pnl": round(pnl, 2), "R": round(pnl1 / per_ct, 2)}


def settle_overnight(bars, daily_bars, day, risk=200.0, pv=5.0, tick=0.25):
    """MES-ON for the night ending at 09:00 on `day`; None if data is incomplete."""
    prev = sorted({x[0].date() for x in bars if x[0].date() < day and x[0].weekday() < 5})
    if not prev:
        return None
    pd_ = prev[-1]
    cash = [x for x in bars if x[0].date() == pd_ and 9 * 60 + 30 <= hm(x[0]) < 16 * 60]
    night = [x for x in bars if (x[0].date() == pd_ and hm(x[0]) >= 18 * 60) or
             (pd_ < x[0].date() < day) or (x[0].date() == day and hm(x[0]) < 9 * 60)]
    nine = [x for x in bars if x[0].date() == day and hm(x[0]) == 9 * 60]
    row = dict(date=day.isoformat(), sym="MES-ON", role="shadow", side="long", qty=0, pts=0, pnl1=0.0, pnl=0.0, R=0.0)
    if cash and len(cash) < 70 and nine:
        return {**row, "side": "none", "result": "no trade", "note": f"cash session {pd_} was an early close (last bar {cash[-1][0]:%H:%M})"}
    if len(cash) < 70 or not night or not nine:
        return None
    if cash[-1][4] >= cash[0][1]:
        return {**row, "side": "none", "result": "no trade", "note": f"cash session {pd_} closed up"}
    dl = [b for b in daily_bars if b[0].date() < day][-15:]
    if len(dl) < 15:
        return None
    trs = [max(dl[i][2] - dl[i][3], abs(dl[i][2] - dl[i - 1][4]), abs(dl[i][3] - dl[i - 1][4])) for i in range(1, 15)]
    stop_d = 0.5 * sum(trs) / len(trs)
    cost = 2 * (COMM + SLIP * tick * pv)
    per = stop_d * pv + cost
    qty = max(1, int(risk // per))        # shadow leg: always at least 1 MES so every signal is recorded
    e = night[0][1]
    stop = e - stop_d
    x_px, why, xt = nine[0][1], "09:00 exit", nine[0][0]
    for b in night:
        if b[3] <= stop:
            x_px, why, xt = min(stop, b[1]), "stop", b[0]
            break
    pnl1 = (x_px - e) * pv - cost
    return {**row, "result": why, "entry_time": f"{night[0][0]:%a %H:%M}", "entry": round(e, 2),
            "stop": round(stop, 2), "exit_time": f"{xt:%a %H:%M}", "exit": round(x_px, 2), "qty": qty, "qty_full": qty,
            "pts": round(x_px - e, 2), "pnl1": round(pnl1, 2), "pnl": round(qty * pnl1, 2), "R": round(pnl1 / per, 2),
            "note": f"cash {pd_} closed down; risk ${qty * per:.0f}" + (f" (1 contract is over the ${risk:.0f} target)" if per > risk else "")}


def settle_overnight_mnq(bars, hourly, day, pv=2.0, tick=0.25):
    """MNQ-ON for the night ending at 09:00 on `day` (1 MNQ); None if data is incomplete."""
    prev = sorted({x[0].date() for x in bars if x[0].date() < day and x[0].weekday() < 5})
    if not prev:
        return None
    pd_ = prev[-1]
    cash = [x for x in bars if x[0].date() == pd_ and 9 * 60 <= hm(x[0]) < 16 * 60]
    night = [x for x in bars if (x[0].date() == pd_ and hm(x[0]) >= 18 * 60) or
             (pd_ < x[0].date() < day) or (x[0].date() == day and hm(x[0]) < 9 * 60)]
    nine = [x for x in bars if x[0].date() == day and hm(x[0]) == 9 * 60]
    row = dict(date=day.isoformat(), sym="MNQ-ON", role="shadow", side="long", qty=0, pts=0, pnl1=0.0, pnl=0.0, R=0.0)
    if cash and len(cash) < 80 and nine:
        return {**row, "side": "none", "result": "no trade", "note": f"cash session {pd_} was an early close (last bar {cash[-1][0]:%H:%M})"}
    if len(cash) < 80 or not night or not nine:
        return None
    if cash[-1][4] >= cash[0][1]:
        return {**row, "side": "none", "result": "no trade", "note": f"cash session {pd_} closed up (09:00 open {cash[0][1]:.2f}, 16:00 close {cash[-1][4]:.2f})"}
    e, t0 = night[0][1], night[0][0]
    hb = [b for b in hourly if b[0] < t0][-15:]
    if len(hb) < 15:
        return None
    trs = [max(hb[i][2] - hb[i][3], abs(hb[i][2] - hb[i - 1][4]), abs(hb[i][3] - hb[i - 1][4])) for i in range(1, 15)]
    stop_d = 2 * sum(trs) / len(trs)
    cost = 2 * (COMM + SLIP * tick * pv)
    per = stop_d * pv + cost
    stop = e - stop_d
    x_px, why, xt = nine[0][1], "09:00 exit", nine[0][0]
    for b in night:
        if b[3] <= stop:
            x_px, why, xt = min(stop, b[1]), "stop", b[0]
            break
    pnl1 = (x_px - e) * pv - cost
    return {**row, "result": why, "entry_time": f"{t0:%a %H:%M}", "entry": round(e, 2), "stop": round(stop, 2),
            "exit_time": f"{xt:%a %H:%M}", "exit": round(x_px, 2), "qty": 1, "qty_full": 1, "pts": round(x_px - e, 2),
            "pnl1": round(pnl1, 2), "pnl": round(pnl1, 2), "R": round(pnl1 / per, 2),
            "note": f"cash {pd_} closed down; stop 2 x hourly ATR = {stop_d:.2f} pts, risk ${per:.0f}"}


def overnight_flow(m1, day):
    """Net 1-minute candle flow from the prior session's 18:00 to 09:00 on `day`; None if bars are missing."""
    prev = day - dt.timedelta(days=3 if day.weekday() == 0 else 1)
    bars = [x for x in m1 if (x[0].date() == prev and hm(x[0]) >= 18 * 60) or
            (prev < x[0].date() < day) or (x[0].date() == day and hm(x[0]) < 9 * 60)]
    if len(bars) < 600:                       # ~900 one-minute bars in a full overnight session
        return None
    return sum((b[5] or 0) * (1 if b[4] > b[1] else -1 if b[4] < b[1] else 0) for b in bars)


def settle_orb_flow(bars, m1, day, mom):
    """MNQ-OF row for `day`, or None if data is incomplete."""
    global TARGET_R
    flow = overnight_flow(m1, day)
    if flow is None:
        return None
    m = dict(MARKETS["MNQ"], risk=400.0)
    keep, TARGET_R = TARGET_R, 1.5
    try:
        r = settle_day(bars, day, m, mom)
    finally:
        TARGET_R = keep
    if r is None:
        return None
    side = {"long": 1, "short": -1}.get(r.get("side"), 0)
    fs = 1 if flow > 0 else -1 if flow < 0 else 0
    note = f"overnight flow {flow:+,.0f}"
    if side and fs != side and r.get("result") in ("target", "stop", "end of day", "skipped"):
        return {**r, "result": "no trade", "qty": 0, "pts": 0, "pnl1": 0.0, "pnl": 0.0, "R": 0.0,
                "note": f"{note} disagrees with the {r['side']} side"}
    return {**r, "note": (note + "; " + r.get("note", "")).strip("; ")}


def settle_orb_cap(bars, day, mom, risk=400.0, k=1.5):
    """MNQ-CAP row for `day`, or None if data is incomplete."""
    m = dict(MARKETS["MNQ"], risk=risk)
    r = settle_day(bars, day, m, mom)
    if r is None or r.get("result") != "skipped" or not r.get("entry_time"):
        return r
    side = 1 if r["side"] == "long" else -1
    r_eff = risk * (0.5 if mom and mom != side else 1.0)
    cost = 2 * (COMM + SLIP * m["tick"] * m["pv"])
    cap = int((r_eff - cost) / m["pv"] / m["tick"]) * m["tick"]
    if cap < 4 * m["tick"]:
        return r
    after = [x for x in bars if x[0].date() == day and 10 * 60 <= hm(x[0]) < 15 * 60 + 55]
    i0 = next((i for i, x in enumerate(after) if f"{x[0]:%H:%M}" == r["entry_time"]), None)
    if i0 is None:
        return r
    e = float(r["entry"])
    stop, tgt = e - side * cap, e + side * int(k * cap / m["tick"]) * m["tick"]
    x_px = x_t = None
    outcome = "end of day"
    for j in range(i0, len(after)):
        x = after[j]
        if (x[3] <= stop) if side == 1 else (x[2] >= stop):
            x_px = stop if j == i0 or side * (x[1] - stop) > 0 else x[1]
            x_t, outcome = x[0], "stop"
            break
        if j > i0 and ((x[2] >= tgt) if side == 1 else (x[3] <= tgt)):
            x_px, x_t, outcome = tgt, x[0], "target"
            break
    if x_px is None:
        x_px, x_t = after[-1][4], after[-1][0]
    pts = side * (x_px - e)
    pnl1 = pts * m["pv"] - cost
    return {**r, "result": outcome, "qty": 1, "stop": round(stop, 2), "target": round(tgt, 2), "exit_time": f"{x_t:%H:%M}",
            "exit": round(x_px, 2), "pts": round(pts, 2), "pnl1": round(pnl1, 2), "pnl": round(pnl1, 2),
            "R": round(pnl1 / (cap * m["pv"] + cost), 2), "note": f"range too wide: 1 contract, stop capped at {cap:.2f} pts, target {k}x"}


def read_ledger():
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER, newline="") as f:
        return list(csv.DictReader(f))


def account(rows):
    p = PLANS[PLAN]
    days = {}
    for r in rows:
        if r["role"] == "account":
            days[r["date"]] = days.get(r["date"], 0.0) + float(r["pnl"] or 0)
    bal = peak = best = 0.0
    status, hist = "in evaluation", []
    for d in sorted(days):
        bal += days[d]
        best = max(best, days[d])
        peak = max(peak, bal)
        floor = min(peak - p["dd"], 0.0)
        if status == "in evaluation":
            if bal <= floor:
                status = f"FAILED on {d}"
            elif bal >= p["target"] and best <= p["cons"] * bal:
                status = f"PASSED on {d}"
        hist.append(dict(date=d, pnl=round(days[d], 2), balance=round(50000 + bal, 2), floor=round(50000 + floor, 2)))
    floor = min(peak - p["dd"], 0.0)
    need_cons = best / p["cons"] if best > 0 else 0
    return dict(plan=p["name"], start=50000.0, balance=round(50000 + bal, 2), profit=round(bal, 2), target=p["target"],
                floor=round(50000 + floor, 2), room=round(bal - floor, 2), best_day=round(best, 2),
                consistency_needs_profit_of=round(need_cons, 2), status=status, days=hist)


def git_head():
    try:
        return subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


SCALING = {"A: +1 micro per $500 profit": 500, "B: +1 micro per $1,000 profit": 1000}
SCALE_CAP = 10


def scaled_accounts(rows):
    """Shadow accounts on the same account-market trades: base contracts + 1 per step of profit (cap 10).
    Same Select 50K rules. Not the official account: the backtest favoured no scaling in an evaluation
    (pass 84% / fail 12% vs A 56% / 32%, B 70% / 15%)."""
    p = PLANS[PLAN]
    out = {}
    bal = peak = best = 0.0
    status = "in evaluation"
    for r in sorted((r for r in rows if r["role"] == "account"), key=lambda r: r["date"]):
        day = int(r.get("qty_full") or 0) * float(r.get("pnl1") or 0)
        bal += day; best = max(best, day); peak = max(peak, bal)
        if status == "in evaluation":
            if bal <= min(peak - p["dd"], 0.0):
                status = f"FAILED on {r['date']}"
            elif bal >= p["target"] and best <= p["cons"] * bal:
                status = f"PASSED on {r['date']}"
    fl = min(peak - p["dd"], 0.0)
    out["Plain sizing (no momentum half-size)"] = dict(balance=round(50000 + bal, 2), floor=round(50000 + fl, 2), room=round(bal - fl, 2),
                                                        contracts_last_trade=None, next_extra_at=None, status=status)
    for name, step in SCALING.items():
        bal = peak = best = 0.0
        status, last_q = "in evaluation", None
        for r in sorted((r for r in rows if r["role"] == "account"), key=lambda r: r["date"]):
            q0 = int(r.get("qty") or 0)
            if r["result"] not in ("target", "stop", "end of day") or q0 == 0:
                continue
            q = min(SCALE_CAP, q0 + int(max(bal, 0) // step))
            day = float(r["pnl"]) / q0 * q
            last_q = q
            bal += day
            best = max(best, day)
            peak = max(peak, bal)
            if status == "in evaluation":
                if bal <= min(peak - p["dd"], 0.0):
                    status = f"FAILED on {r['date']}"
                elif bal >= p["target"] and best <= p["cons"] * bal:
                    status = f"PASSED on {r['date']}"
        floor = min(peak - p["dd"], 0.0)
        out[name] = dict(balance=round(50000 + bal, 2), floor=round(50000 + floor, 2), room=round(bal - floor, 2),
                         contracts_last_trade=last_q, next_extra_at=round(50000 + (int(max(bal, 0) // step) + 1) * step, 2), status=status)
    return out


def write_report(rows, acc):
    trades = [r for r in rows if r["result"] in ("target", "stop", "end of day", "09:00 exit")]
    lines = [f"# TruePath forward test · {START:%b %-d} – {END:%b %-d, %Y}", "",
             f"Rules: {RULES_VERSION} · account: {acc['plan']} · MES $400 risk (1.5x range filter, half size against the 5-day trend) in the account, MNQ $500 logged as a shadow.", "",
             f"**Account:** ${acc['balance']:,.2f} ({acc['profit']:+,.2f}) · floor ${acc['floor']:,.2f} · room ${acc['room']:,.2f} · "
             f"target +${acc['target']:,} · best day ${acc['best_day']:,.2f} · **{acc['status']}**", ""]
    for sym in list(MARKETS) + ["MES-ON", "MNQ-ON", "MNQ-OF", "MNQ-CAP", "MNQ-ML", "MNQ-ML2"]:
        t = [r for r in trades if r["sym"] == sym]
        if t:
            pn = sum(float(r["pnl"]) for r in t)
            w = sum(float(r["pnl"]) > 0 for r in t)
            lines.append(f"- {sym} ({MARKETS[sym]['role'] if sym in MARKETS else {'MES-ON': 'shadow, overnight mean reversion, $200 risk or 1 MES', 'MNQ-ON': 'shadow, overnight reversal, 1 MNQ, 2 x hourly ATR stop', 'MNQ-OF': 'shadow, ORB + overnight order flow, $400, 1.5R', 'MNQ-CAP': 'shadow, ORB $400 with capped stop on wide days (bot v1.8)', 'MNQ-ML': 'shadow, ML-filtered ORB, no half size (TruePath ML v1.9)', 'MNQ-ML2': 'shadow, ML v2.0: top-40% score, $600 on displacement days'}[sym]}): {len(t)} trades, {w} winners, P&L ${pn:,.2f}, avg R {sum(float(r['R']) for r in t) / len(t):+.2f}")
    lines += ["", "**Shadow accounts (same trades): plain sizing, and scaling ladders (base contracts + 1 per step of profit, max 10):**", ""]
    for name, a in acc.get("scaled", {}).items():
        lines.append(f"- {name}: ${a['balance']:,.2f} · floor ${a['floor']:,.2f} · room ${a['room']:,.2f} · last trade {a['contracts_last_trade'] or '–'} contracts · **{a['status']}**")
    lines += ["", "| Date | Mkt | Side | Result | Entry | Stop | Target | Exit | Qty | P&L | R | Note |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['date']} | {r['sym']} | {r['side']} | {r['result']} | {r.get('entry_time','')} {r.get('entry','')} | {r.get('stop','')} | "
                     f"{r.get('target','')} | {r.get('exit_time','')} {r.get('exit','')} | {r.get('qty','')} | {r.get('pnl','')} | {r.get('R','')} | {r.get('note','')} |")
    lines += ["", "Backtest expectation per trade (hourly, Jul 2024 – Nov 2026): MES with the filter win ≈ 55%, avg ≈ +0.24 R; MNQ win ≈ 56%, avg ≈ +0.18 R. Ten sessions is far too few to confirm or reject the edge;",
              "this log checks that the rules run as designed on unseen data. Yahoo 5-minute futures data; history, not advice."]
    with open(os.path.join(OUT, "README.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def cmd_settle():
    os.makedirs(OUT, exist_ok=True)
    rows = read_ledger()
    done = {(r["date"], r["sym"]) for r in rows}
    now = dt.datetime.now(NY)
    last = min(END, now.date() if hm(now) >= 16 * 60 + 5 else now.date() - dt.timedelta(days=1))
    days = [START + dt.timedelta(days=i) for i in range((last - START).days + 1)] if last >= START else []
    days = [d for d in days if d.weekday() < 5]
    added, waiting = [], []
    code = git_head()
    for sym, m in MARKETS.items():
        todo = [d for d in days if (d.isoformat(), sym) not in done]
        if not todo:
            continue
        bars = fetch_bars(m["yahoo"], "5m", "60d")
        dly = fetch_bars(m["yahoo"], "1d", "3mo")
        for d in todo:
            r = settle_day(bars, d, m, mom5(dly, d))
            if r is None:
                dayb = [x for x in bars if x[0].date() == d]
                if not dayb and (now.date() - d).days >= 3:
                    r = dict(date=d.isoformat(), result="no session", note="no bars (holiday or data gap)")
                elif dayb and (now.date() - d).days >= 1 and hm(dayb[-1][0]) < 15 * 60 + 50:
                    r = dict(date=d.isoformat(), result="no trade", note=f"early close (last bar {dayb[-1][0]:%H:%M}); short sessions are not traded")
                else:
                    waiting.append(f"{sym} {d}")
                    continue
            r.update(sym=sym, role=m["role"], rules=RULES_VERSION, code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # overnight mean-reversion shadow leg (MES-ON)
    todo = [d for d in days if (d.isoformat(), "MES-ON") not in done]
    if todo:
        bars = fetch_bars("ES=F", "5m", "60d")
        dly = fetch_bars("ES=F", "1d", "3mo")
        for d in todo:
            r = settle_overnight(bars, dly, d)
            if r is None:
                waiting.append(f"MES-ON {d}")
                continue
            r.update(rules=RULES_VERSION, code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # overnight reversal shadow on MNQ (MNQ-ON, added Dec 1)
    todo = [d for d in days if (d.isoformat(), "MNQ-ON") not in done]
    if todo:
        bars = fetch_bars("NQ=F", "5m", "60d")
        hourly = fetch_bars("NQ=F", "60m", "60d")
        for d in todo:
            r = settle_overnight_mnq(bars, hourly, d)
            if r is None:
                waiting.append(f"MNQ-ON {d}")
                continue
            r.update(rules="MNQ-ON (added 2026-12-01)", code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # capped-stop shadow (MNQ-CAP, added Dec 2)
    todo = [d for d in days if (d.isoformat(), "MNQ-CAP") not in done]
    if todo:
        bars = fetch_bars("NQ=F", "5m", "60d")
        dly = fetch_bars("NQ=F", "1d", "3mo")
        for d in todo:
            r = settle_orb_cap(bars, d, mom5(dly, d))
            if r is None:
                waiting.append(f"MNQ-CAP {d}")
                continue
            r.update(sym="MNQ-CAP", role="shadow", rules="MNQ-CAP (added 2026-12-02)", code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # ML-filtered ORB shadow (MNQ-ML, added Dec 4)
    todo = [d for d in days if (d.isoformat(), "MNQ-ML") not in done]
    if todo:
        import ml_live
        bars = fetch_bars("NQ=F", "5m", "60d")
        vx = {b[0].date(): b[4] for b in fetch_bars("^VIX", "1d", "1y")}
        v3 = {b[0].date(): b[4] for b in fetch_bars("^VIX3M", "1d", "1y")}
        for d in todo:
            p, info = ml_live.score(bars, vx, v3, d)
            if p is None:
                if any(x[0].date() == d and hm(x[0]) >= 15 * 60 + 50 for x in bars) or (now.date() - d).days > 3:
                    r = dict(date=d.isoformat(), result="no trade", note=f"ML not scored: {info}")
                else:
                    waiting.append(f"MNQ-ML {d}")
                    continue
            elif p < ml_live.THRESHOLD:
                r = dict(date=d.isoformat(), result="no trade", note=f"ML score {p:.3f} < {ml_live.THRESHOLD:.3f}")
            else:
                r = settle_orb_cap(bars, d, 0)
                if r is None:
                    waiting.append(f"MNQ-ML {d}")
                    continue
                r = {**r, "note": (f"ML score {p:.3f}; " + r.get("note", "")).strip("; ")}
            r.update(sym="MNQ-ML", role="shadow", rules="MNQ-ML (added 2026-12-04)", code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # ML v2.0 shadow (MNQ-ML2, added Dec 5)
    todo = [d for d in days if (d.isoformat(), "MNQ-ML2") not in done]
    if todo:
        import ml_live
        bars = fetch_bars("NQ=F", "5m", "60d")
        vx = {b[0].date(): b[4] for b in fetch_bars("^VIX", "1d", "1y")}
        v3 = {b[0].date(): b[4] for b in fetch_bars("^VIX3M", "1d", "1y")}
        for d in todo:
            p, info = ml_live.score(bars, vx, v3, d)
            if p is None:
                if any(x[0].date() == d and hm(x[0]) >= 15 * 60 + 50 for x in bars) or (now.date() - d).days > 3:
                    r = dict(date=d.isoformat(), result="no trade", note=f"ML not scored: {info}")
                else:
                    waiting.append(f"MNQ-ML2 {d}")
                    continue
            elif p < 0.4750:
                r = dict(date=d.isoformat(), result="no trade", note=f"ML score {p:.3f} < 0.475")
            else:
                disp = info["body_s"] * info["or_atr"]
                risk = 600.0 if disp >= 0.28 else 400.0
                r = settle_orb_cap(bars, d, 0, risk=risk)
                if r is None:
                    waiting.append(f"MNQ-ML2 {d}")
                    continue
                r = {**r, "note": (f"ML score {p:.3f}; displacement {disp:.2f} -> ${risk:.0f} risk; " + r.get("note", "")).strip("; ")}
            r.update(sym="MNQ-ML2", role="shadow", rules="MNQ-ML2 (added 2026-12-05)", code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    # ORB + overnight order flow shadow (MNQ-OF, added Dec 2); Yahoo keeps ~7 days of 1-minute bars
    todo = [d for d in days if (d.isoformat(), "MNQ-OF") not in done and d >= dt.date(2026, 11, 24)]
    if todo:
        bars = fetch_bars("NQ=F", "5m", "60d")
        m1 = fetch_bars("NQ=F", "1m", "7d")
        dly = fetch_bars("NQ=F", "1d", "3mo")
        for d in todo:
            r = settle_orb_flow(bars, m1, d, mom5(dly, d))
            if r is None:
                if (now.date() - d).days > 6:
                    r = dict(date=d.isoformat(), result="no data", note="1-minute bars no longer available (settle within 6 days)")
                else:
                    waiting.append(f"MNQ-OF {d}")
                    continue
            r.update(sym="MNQ-OF", role="shadow", rules="MNQ-OF (added 2026-12-02)", code=code, settled_at=now.isoformat(timespec="minutes"))
            rows.append(r)
            added.append(r)
    rows.sort(key=lambda r: (r["date"], r["sym"]))
    with open(LEDGER, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    acc = account(rows)
    acc["scaled"] = scaled_accounts(rows)
    with open(os.path.join(OUT, "account.json"), "w") as f:
        json.dump(acc, f, indent=2)
    write_report(rows, acc)
    for r in added:
        print(f"{r['date']} {r['sym']:3} {r['result']:10} {r.get('side', ''):5} qty {r.get('qty', '')} P&L {r.get('pnl', '')} {r.get('note', '')}")
    if waiting:
        print("waiting for data:", ", ".join(waiting))
    if not added and not waiting:
        print("nothing new to settle" + (" (window not started)" if not days else ""))
    print(f"account: {acc['status']} · balance ${acc['balance']:,.2f} · floor ${acc['floor']:,.2f} · room ${acc['room']:,.2f}")
    print("window complete" if last >= END and not waiting else f"window {START} – {END}")


def cmd_status():
    rows = read_ledger()
    print(json.dumps(account(rows), indent=2))
    for r in rows:
        print(r["date"], r["sym"], r["result"], r.get("pnl", ""), r.get("note", ""))


if __name__ == "__main__":
    {"settle": cmd_settle, "status": cmd_status}.get((sys.argv[1:] or ["settle"])[0], cmd_status)()
