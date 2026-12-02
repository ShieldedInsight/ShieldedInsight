#!/usr/bin/env python3
"""TruePath Bot companion for trader-truepath. Standard library only.

    python3 truepath.py plan                         # today's MNQ order (after 10:00 ET)
    python3 truepath.py plan --symbols MNQ,MES --now "2026-11-25 10:05"
    python3 truepath.py account init --plan select50 --phase eval
    python3 truepath.py account log --pnl 230 [--date 2026-11-25]
    python3 truepath.py account show
    python3 truepath.py account payout --amount 900
    python3 truepath.py account funded               # passed: start the funded phase
    python3 truepath.py backtest [--symbols MNQ,MES] [--split 2026-01-01]

THE RULES (TruePath_Bot_v1.pine v1.4, the same on every surface; tested Nov 2026)
  Range   high / low of the 09:00-10:00 ET bars.
  Side    the 09:00-10:00 candle: close above its open -> long only; below -> short only.
  Entry   one stop order at the range high (long) or low (short), 10:00-15:00 ET.
          FIRST BREAK: if price touches the other edge before the fill, cancel for the day.
  Filter  MES only: skip the day if the range is wider than 1.5x the median of the last
          20 ranges.
  Stop    the other side of the range. Target 3R. Flat at 15:55 ET.
  Size    contracts = risk / (range x point value + round-trip costs), rounded down.
          Default risk: MES $400 (prop account), MNQ $500; HALF that when the side is
          against the sign of the last 5 sessions' return (momentum sizing, K&S 10.4).

Data: Yahoo Finance chart API (free, delayed, unofficial): ES=F for MES, NQ=F for
MNQ. Never place an order from these numbers without checking your
platform's chart: Yahoo can lag and its continuous contract is not your contract.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
UA = "Mozilla/5.0 (compatible; day-trader-skill/2.0)"
HOSTS = ("https://query2.finance.yahoo.com", "https://query1.finance.yahoo.com")
STATE_DIR = os.path.join("trader", "truepath")
ACCOUNT = os.path.join(STATE_DIR, "account.json")

# micro contract specs; Yahoo symbol of the full-size proxy
# side: "vix" = VIX at 10:00 vs prior close (index futures); "candle" = the 09:00-10:00
# hour's direction (gold). Entries until entry_end, flat at flat (minutes after midnight ET).
SPECS = {
    "MES": dict(yahoo="ES=F", pv=5.0, tick=0.25, side="candle", entry_end=15 * 60, flat=15 * 60 + 55, last_hr=15, wide=1.5),
    "MNQ": dict(yahoo="NQ=F", pv=2.0, tick=0.25, side="candle", entry_end=15 * 60, flat=15 * 60 + 55, last_hr=15, wide=None, cap=1.5),
    "MGC": dict(yahoo="GC=F", pv=10.0, tick=0.10, side="candle", entry_end=12 * 60, flat=13 * 60, last_hr=12),
}
# Default risk per trade: the "safe" profile (one instrument) from the prop simulation.
DEFAULT_RISK = {"MES": 400.0, "MNQ": 500.0, "MGC": 250.0}
COMM_PER_SIDE = 1.55
SLIP_TICKS = 1
TARGET_R = 3.0
OR_START, OR_END, ENTRY_END, FLAT = 9 * 60, 10 * 60, 15 * 60, 15 * 60 + 55

# Tradeify plans as reported by third-party summaries in Nov 2026 - verify with Tradeify.
PLANS = {
    "select50": dict(name="Tradeify Select 50K", target=3000, dd=2000, dll=0, cons=0.40,
                     win_day=150, win_need=5, share=0.5, cap=2500, min_payout=250),
    "select100": dict(name="Tradeify Select 100K", target=6000, dd=3000, dll=0, cons=0.40,
                      win_day=250, win_need=5, share=0.5, cap=3000, min_payout=250),
    "growth50": dict(name="Tradeify Growth 50K", target=3000, dd=2000, dll=1250, cons=0.0,
                     win_day=150, win_need=5, share=0.5, cap=2500, min_payout=250),
    "growth100": dict(name="Tradeify Growth 100K", target=6000, dd=3500, dll=2500, cons=0.0,
                      win_day=250, win_need=5, share=0.5, cap=3000, min_payout=250),
}


# ── data ──────────────────────────────────────────────────────────────────────
def fetch_bars(sym, interval, rng):
    """[(datetime NY, o, h, l, c, v)] with the live, unfinished last bar dropped."""
    q = urllib.request.quote(sym)
    last = None
    for host in HOSTS:
        url = f"{host}/v8/finance/chart/{q}?interval={interval}&range={rng}&includePrePost=true"
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    res = json.load(r)["chart"]["result"][0]
                t = res.get("timestamp") or []
                qd = res["indicators"]["quote"][0]
                out = []
                for i, ts in enumerate(t):
                    o, h, l, c = qd["open"][i], qd["high"][i], qd["low"][i], qd["close"][i]
                    if None in (o, h, l, c):
                        continue
                    out.append((dt.datetime.fromtimestamp(ts, NY), o, h, l, c, qd["volume"][i] or 0))
                return out[:-1] if interval != "1d" else out
            except urllib.error.HTTPError as e:
                last = e
                if e.code == 429 and attempt == 0:
                    time.sleep(5)
                    continue
                break
            except (urllib.error.URLError, KeyError, IndexError, ValueError) as e:
                last = e
                break
    raise SystemExit(f"truepath.py: could not read {sym} from Yahoo ({last})")


def day_close(daily, day):
    """Last daily close strictly before `day`."""
    prev = [b for b in daily if b[0].date() < day]
    return prev[-1][4] if prev else None


def cost_per_ct(spec):
    return 2 * (COMM_PER_SIDE + SLIP_TICKS * spec["tick"] * spec["pv"])


# ── the rules ─────────────────────────────────────────────────────────────────
def mins(t):
    return t.hour * 60 + t.minute


def median_or_width(bars, day, n=20):
    """Median 09:00-10:00 range of the n sessions before `day` (5-minute bars)."""
    ws = []
    for d in sorted({b[0].date() for b in bars if b[0].date() < day and b[0].weekday() < 5}):
        r = [b for b in bars if b[0].date() == d and OR_START <= mins(b[0]) < OR_END]
        if len(r) >= 12:
            ws.append(max(b[2] for b in r) - min(b[3] for b in r))
    ws = ws[-n:]
    if len(ws) < n:
        return None
    ws.sort()
    return (ws[n // 2 - 1] + ws[n // 2]) / 2


def mom5(daily, day):
    """Sign of the last 5 sessions' return, from daily closes before `day` (0 if unknown)."""
    prev = [b for b in daily if b[0].date() < day]
    if len(prev) < 6:
        return 0
    r = prev[-1][4] - prev[-6][4]
    return 1 if r > 0 else -1 if r < 0 else 0


def day_plan(bars, day, vix_at10, vix_prev, spec, risk, bar_minutes, med_width=None, mom=0):
    """Range, side, order and (if the day has run) what happened. bars = that day's bars."""
    rng = [b for b in bars if OR_START <= mins(b[0]) and mins(b[0]) + bar_minutes <= OR_END]
    if not rng:
        return dict(status="no range bars")
    complete = any(mins(b[0]) + bar_minutes >= OR_END for b in rng)
    hi, lo = max(b[2] for b in rng), min(b[3] for b in rng)
    plan = dict(range_high=hi, range_low=lo, range_pts=round(hi - lo, 2))
    if not complete:
        plan["status"] = "range still forming (completes 10:00 ET)"
        return plan
    if spec["side"] == "candle":
        o, c = rng[0][1], rng[-1][4]
        side = 1 if c > o else -1 if c < o else 0
        plan.update(range_open=o, range_close=c, side={1: "long", -1: "short", 0: "none"}[side], side_rule="opening-hour candle")
        if side == 0:
            plan["status"] = "no trade: the 09:00-10:00 candle closed flat"
            return plan
    else:
        if vix_at10 is None or vix_prev is None:
            side = 0
        else:
            side = 1 if vix_at10 < vix_prev else -1 if vix_at10 > vix_prev else 0
        plan.update(vix_10=vix_at10, vix_prev_close=vix_prev, side={1: "long", -1: "short", 0: "none"}[side], side_rule="VIX direction")
        if side == 0:
            plan["status"] = "no trade: VIX unchanged or no VIX data"
            return plan
    w = hi - lo
    if spec.get("wide") and med_width:
        plan["median_range_20d"] = round(med_width, 2)
        if w > spec["wide"] * med_width:
            plan["status"] = f"no trade: range {w:.2f} > {spec['wide']}x the 20-day median {med_width:.2f}"
            return plan
    per = w * spec["pv"] + cost_per_ct(spec)
    if mom:
        plan["trend_5d"] = "up" if mom > 0 else "down"
        if mom != side:
            risk = risk * 0.5
            plan["size_note"] = "half size: side is against the 5-day trend"
    qty = int(math.floor(risk / per)) if w > 0 else 0
    entry, edge_stop = (hi, lo) if side == 1 else (lo, hi)
    stop, target = edge_stop, entry + side * TARGET_R * w
    if qty < 1 and spec.get("cap"):
        # Dec 2: range too wide for 1 contract -> 1 contract with the stop capped at the risk, target cap x stop
        cap = math.floor((risk - cost_per_ct(spec)) / spec["pv"] / spec["tick"]) * spec["tick"]
        if cap >= 4 * spec["tick"]:
            qty, stop = 1, entry - side * cap
            target = entry + side * math.floor(spec["cap"] * cap / spec["tick"]) * spec["tick"]
            plan["size_note"] = (plan.get("size_note", "") + "; " if plan.get("size_note") else "") + \
                f"range too wide for 1 contract: stop capped at {cap:.2f} pts, target {spec['cap']}x"
    sd = abs(entry - stop)
    plan.update(qty=qty, entry=entry, stop=stop, target=round(target, 2), cancel_level=edge_stop,
                target_r=round(abs(target - entry) / sd, 2) if sd else None,
                risk_usd=round(qty * sd * spec["pv"], 2), cost_usd=round(qty * cost_per_ct(spec), 2))
    if qty < 1:
        plan["status"] = f"no trade: one contract risks ${per:.0f}, more than ${risk:.0f}"
        return plan
    # replay the rest of the day
    after = [b for b in bars if mins(b[0]) >= OR_END]
    filled, result = None, None
    for b in after:
        m = mins(b[0])
        if filled is None:
            if m >= spec["entry_end"]:
                break
            if (side == 1 and b[3] <= edge_stop) or (side == -1 and b[2] >= edge_stop):
                plan["status"] = f"void: price broke the other side first ({b[0]:%H:%M}); order cancelled for the day"
                return plan
            if (side == 1 and b[2] >= entry) or (side == -1 and b[3] <= entry):
                filled = b[0]
                if (side == 1 and b[3] <= stop) or (side == -1 and b[2] >= stop):
                    result = ("stop", -sd)         # same bar: assume the worst
                    break
            continue
        if m + bar_minutes > spec["flat"]:
            result = (f"flat {spec['flat'] // 60}:{spec['flat'] % 60:02d}", side * (b[4] - entry)); break
        if (side == 1 and b[3] <= stop) or (side == -1 and b[2] >= stop):
            result = ("stop", -sd); break
        if (side == 1 and b[2] >= target) or (side == -1 and b[3] <= target):
            result = ("target", abs(target - entry)); break
    if filled is None:
        end = spec["entry_end"]
        plan["status"] = "waiting for the stop order to trigger" if (after and mins(after[-1][0]) < end) or not after else f"not triggered (order cancelled at {end // 60}:{end % 60:02d})"
        return plan
    plan["filled"] = filled.strftime("%H:%M")
    if result is None:
        last = after[-1][4]
        plan["status"] = "open"
        plan["open_pts"] = round(side * (last - entry), 2)
        plan["open_usd"] = round(plan["open_pts"] * spec["pv"] * qty, 2)
    else:
        plan["status"] = "closed: " + result[0]
        plan["result_pts"] = round(result[1], 2)
        plan["result_usd"] = round(result[1] * spec["pv"] * qty - qty * cost_per_ct(spec), 2)
    return plan


def webhook(sym, plan):
    """TradersPost-style JSON for the bracket stop order (check your bridge's docs)."""
    if plan.get("qty", 0) < 1:
        return None
    return {"ticker": sym, "action": "buy" if plan["side"] == "long" else "sell", "orderType": "stop",
            "stopPrice": plan["entry"], "quantity": plan["qty"],
            "stopLoss": {"type": "stop", "stopPrice": plan["stop"]},
            "takeProfit": {"limitPrice": plan["target"]}}


# ── commands ──────────────────────────────────────────────────────────────────
def cmd_plan(a):
    now = dt.datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=NY) if a.now else dt.datetime.now(NY)
    day = now.date()
    vix_at10 = vix_prev = None
    if any(SPECS[s]["side"] == "vix" for s in a.symbols.split(",")):
        vix5 = fetch_bars("^VIX", "5m", "5d")
        vixd = fetch_bars("^VIX", "1d", "1mo")
        v10 = [b for b in vix5 if b[0].date() == day and mins(b[0]) + 5 <= OR_END and b[0] <= now]
        vix_at10 = v10[-1][4] if v10 and mins(v10[-1][0]) + 5 >= OR_END else None
        vix_prev = day_close(vixd, day)
    out = {"date": day.isoformat(), "as_of": now.strftime("%Y-%m-%d %H:%M"), "orders": {}}
    print(f"TruePath Bot plan · {day} · as of {now:%H:%M} ET (Yahoo, delayed)")
    for sym in a.symbols.split(","):
        spec = SPECS[sym]
        risk = a.risk if a.risk else DEFAULT_RISK[sym]
        allb = fetch_bars(spec["yahoo"], "5m", "60d" if spec.get("wide") or (dt.datetime.now(NY).date() - day).days > 4 else "5d")
        bars = [b for b in allb if b[0].date() == day and b[0] + dt.timedelta(minutes=5) <= now]
        med = median_or_width(allb, day) if spec.get("wide") else None
        mom = 0 if a.no_mom else mom5(fetch_bars(spec["yahoo"], "1d", "3mo"), day)
        p = day_plan(bars, day, vix_at10, vix_prev, spec, risk, 5, med, mom)
        out["orders"][sym] = p
        print(f"\n{sym}  ({spec['yahoo']} as proxy) · risk ${risk:.0f}")
        if "range_high" in p:
            print(f"  range 09:00-10:00  {p['range_low']:.2f} - {p['range_high']:.2f}  ({p['range_pts']} pts)")
        if "side" in p and p.get("side_rule") == "VIX direction":
            print(f"  VIX at 10:00 {p['vix_10']:.2f} vs prior close {p['vix_prev_close']:.2f}  ->  {p['side'].upper()} side only")
        elif "side" in p:
            print(f"  09:00-10:00 candle {p['range_open']:.2f} -> {p['range_close']:.2f}  ->  {p['side'].upper()} side only"
                  + (f" · 5-day trend {p['trend_5d']}" if "trend_5d" in p else "") + (f" · {p['size_note']}" if "size_note" in p else ""))
        if p.get("qty", 0) >= 1:
            print(f"  order: {p['side']} {p['qty']} {sym} on a stop at {p['entry']:.2f} · stop {p['stop']:.2f} · target {p['target']:.2f} ({p.get('target_r') or 3:g}R)")
            e, fl = spec["entry_end"], spec["flat"]
            print(f"         risk ${p['risk_usd']:.0f} + costs ${p['cost_usd']:.0f} · cancel at {e // 60}:{e % 60:02d} if untriggered, or at once if "
                  f"{p.get('cancel_level', p['stop']):.2f} trades first · flat {fl // 60}:{fl % 60:02d}")
            print("  webhook: " + json.dumps(webhook(sym, p)))
        print(f"  status: {p['status']}" + (f" · open {p['open_pts']:+.2f} pts (${p['open_usd']:+.0f})" if "open_pts" in p else "")
              + (f" · {p['result_pts']:+.2f} pts (${p['result_usd']:+.0f} after costs)" if "result_pts" in p else ""))
    os.makedirs(STATE_DIR, exist_ok=True)
    path = os.path.join(STATE_DIR, f"plan-{day.isoformat()}.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2, default=str)
    print(f"\nWrote {path}. Nothing was placed: orders go through your TradingView alert and bridge, or by hand.")


def load_account():
    if not os.path.exists(ACCOUNT):
        raise SystemExit("No account yet: python3 truepath.py account init --plan select50 --phase eval")
    with open(ACCOUNT) as f:
        return json.load(f)


def save_account(acc):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(ACCOUNT, "w") as f:
        json.dump(acc, f, indent=2)


def account_state(acc):
    p = PLANS[acc["plan"]]
    bal = peak = 0.0
    best = 0.0
    wins = 0
    breached = False
    for d in acc["days"]:
        bal += d["pnl"]
        best = max(best, d["pnl"])
        if acc["phase"] == "funded" and d["pnl"] >= p["win_day"] and d["date"] > acc.get("last_payout", ""):
            wins += 1
        peak = max(peak, bal)
        if bal <= min(peak - p["dd"], 0.0):
            breached = True
    for po in acc.get("payouts", []):
        bal -= po["amount"]
    floor = min(peak - p["dd"], 0.0)
    return dict(p=p, bal=bal, peak=peak, floor=floor, room=bal - floor, best=best, wins=wins, breached=breached)


def cmd_account(a):
    if a.action == "init":
        if a.plan not in PLANS:
            raise SystemExit(f"plan must be one of {', '.join(PLANS)}")
        acc = {"plan": a.plan, "phase": "funded" if a.phase == "funded" else "eval", "days": [], "payouts": []}
        save_account(acc)
        print(f"Started {PLANS[a.plan]['name']} · {acc['phase']} · {ACCOUNT}")
        return
    acc = load_account()
    if a.action == "log":
        date = a.date or dt.datetime.now(NY).date().isoformat()
        acc["days"] = [d for d in acc["days"] if d["date"] != date] + [{"date": date, "pnl": a.pnl}]
        acc["days"].sort(key=lambda d: d["date"])
        save_account(acc)
    elif a.action == "payout":
        acc.setdefault("payouts", []).append({"date": dt.datetime.now(NY).date().isoformat(), "amount": a.amount})
        acc["last_payout"] = acc["payouts"][-1]["date"]
        save_account(acc)
    elif a.action == "funded":
        acc = {"plan": acc["plan"], "phase": "funded", "days": [], "payouts": [], "eval_history": acc["days"]}
        save_account(acc)
        print("Evaluation archived; funded phase started at $0.")
    s = account_state(acc)
    p = s["p"]
    print(f"{p['name']} · {acc['phase']} · {len(acc['days'])} days logged")
    print(f"  profit ${s['bal']:+,.0f} · peak ${s['peak']:,.0f} · drawdown floor ${s['floor']:+,.0f} · room ${s['room']:,.0f}")
    if s["breached"]:
        print("  FLOOR BREACHED on a logged day: the account has failed.")
    if acc["phase"] == "eval":
        share = s["best"] / s["bal"] if s["bal"] > 0 else None
        print(f"  target ${p['target']:,} · {100 * s['bal'] / p['target']:.0f}% done")
        if p["cons"]:
            print(f"  best day ${s['best']:,.0f}" + (f" = {100 * share:.0f}% of profit (must be <= {100 * p['cons']:.0f}% to pass)" if share else ""))
        ok = s["bal"] >= p["target"] and (not p["cons"] or (share is not None and share <= p["cons"]))
        print("  PASSED: stop trading and request the funded account." if ok else "  keep going.")
    else:
        elig = s["wins"] >= p["win_need"] and s["bal"] > 0
        amt = min(p["share"] * s["bal"], p["cap"])
        print(f"  winning days (>= ${p['win_day']}) since last payout: {s['wins']} / {p['win_need']}")
        if elig and amt >= p["min_payout"]:
            print(f"  PAYOUT READY: up to ${amt:,.0f} (50% of profit, cap ${p['cap']:,}). Then: account payout --amount N")
        else:
            print("  not eligible yet.")
    if s["room"] < 2 * DEFAULT_RISK["MNQ"]:
        print(f"  WARNING: room to the floor is ${s['room']:,.0f}; cut risk per trade or stop.")


def stable_bars(sym_yahoo):
    """Yahoo sometimes serves different versions of a continuous future's history.
    Fetch twice; if the copies differ, say so - results on that data are not reliable."""
    a = fetch_bars(sym_yahoo, "60m", "730d")
    time.sleep(2)
    b = fetch_bars(sym_yahoo, "60m", "730d")
    da, db = {x[0]: x[1:5] for x in a}, {x[0]: x[1:5] for x in b}
    common = set(da) & set(db)
    missing = len(set(da) ^ set(db))
    changed = sum(1 for k in common if da[k] != db[k])
    if missing or changed:
        print(f"  WARNING: two downloads of {sym_yahoo} differ ({missing} bars missing from one, {changed} with different prices). "
              f"Results below depend on which version Yahoo served; confirm in TradingView.")
    return a


def hourly_trades(spec, vix_hourly, vix_daily, bars=None, whipsaw="loss"):
    sym_yahoo, pv, last_hr = spec["yahoo"], spec["pv"], spec["last_hr"]
    last_entry_hr = spec["entry_end"] // 60 - 1
    if bars is None:
        bars = fetch_bars(sym_yahoo, "60m", "730d")
    by_day = {}
    for b in bars:
        if 9 <= b[0].hour <= last_hr:
            by_day.setdefault(b[0].date(), {})[b[0].hour] = b
    v9 = {b[0].date(): b[4] for b in vix_hourly if b[0].hour == 9}
    trades = []
    widths = []
    for day in sorted(by_day):
        g = by_day[day]
        if any(h not in g for h in range(9, last_hr + 1)):
            continue
        hi, lo = g[9][2], g[9][3]
        w = hi - lo
        prior = sorted(widths[-20:])
        widths.append(w)
        if spec.get("wide") and (len(prior) < 20 or w > spec["wide"] * (prior[9] + prior[10]) / 2):
            continue
        if spec["side"] == "candle":
            vside = 1 if g[9][4] > g[9][1] else -1 if g[9][4] < g[9][1] else 0
        else:
            vp = day_close(vix_daily, day)
            v = v9.get(day)
            vside = 0 if (v is None or vp is None) else (1 if v < vp else -1 if v > vp else 0)
        res = None
        for hr in range(10, last_entry_hr + 1):
            b = g[hr]
            up, dn = b[2] >= hi, b[3] <= lo
            if up and dn:
                # both edges inside one hourly bar: the order is unknown. On 5-minute data (TradingView,
                # Nov 2026) most such days filled on the side and then hit the stop, so count a loss.
                if whipsaw == "loss" and vside:
                    res = (vside, -w)
                break
            if not (up or dn):
                continue
            d = 1 if up else -1
            e, s = (hi, lo) if d == 1 else (lo, hi)
            tgt = e + d * TARGET_R * w
            if (d == 1 and b[3] <= s) or (d == -1 and b[2] >= s):
                res = (d, -w); break
            for h2 in range(hr + 1, last_hr + 1):
                c = g[h2]
                if (d == 1 and c[3] <= s) or (d == -1 and c[2] >= s):
                    res = (d, -w); break
                if (d == 1 and c[2] >= tgt) or (d == -1 and c[3] <= tgt):
                    res = (d, TARGET_R * w); break
            if res is None:
                res = (d, d * (g[last_hr][4] - e))
            break
        if res and w > 0:
            cost_pts = cost_per_ct(spec) / pv
            trades.append(dict(date=day, d=res[0], pts=res[1] - cost_pts, R=(res[1] - cost_pts) / w, w=w, vix_ok=res[0] == vside))
    return trades


def stats(tr, label):
    n = len(tr)
    if n < 3:
        print(f"  {label}: {n} trades"); return
    x = [t["pts"] for t in tr]
    m = sum(x) / n
    sd = (sum((v - m) ** 2 for v in x) / (n - 1)) ** 0.5
    gw = sum(v for v in x if v > 0)
    gl = -sum(v for v in x if v < 0)
    print(f"  {label}: {n} trades · {m:+.2f} pts/trade · PF {gw / gl if gl else float('inf'):.2f} · t {m / (sd / n ** 0.5):.2f} · avg R {sum(t['R'] for t in tr) / n:+.3f}")


def payout_sim(daily, plan):
    p = PLANS[plan]
    n = len(daily)
    starts = max(0, n - 60)
    passed = paid_any = open_ = 0
    paid = 0.0
    done = 0
    for s in range(starts):
        bal = peak = best = 0.0; floor = -p["dd"]; i = s; ok = None
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor:
                ok = False; break
            bal += pnl; best = max(best, pnl)
            if bal > peak:
                peak = bal; floor = min(peak - p["dd"], 0.0)
            i += 1
            if bal >= p["target"] and (not p["cons"] or best <= p["cons"] * bal):
                ok = True; break
        if ok is None:
            open_ += 1
            continue
        done += 1
        if not ok:
            continue
        passed += 1
        bal = peak = 0.0; floor = -p["dd"]; wins = 0; got = 0.0
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor:
                break
            bal += pnl
            wins += pnl >= p["win_day"]
            if bal > peak:
                peak = bal; floor = min(peak - p["dd"], 0.0)
            if wins >= p["win_need"] and bal > 0 and min(p["share"] * bal, p["cap"]) >= p["min_payout"]:
                amt = min(p["share"] * bal, p["cap"]); got += amt; bal -= amt; wins = 0; peak = max(peak - amt, bal)
            i += 1
        paid += got
        paid_any += got > 0
    tot = done + open_
    if tot:
        print(f"  {p['name']}: {tot} evaluations · {100 * passed / tot:.0f}% passed · {100 * (done - passed) / tot:.0f}% failed · "
              f"{100 * open_ / tot:.0f}% unfinished at data end · {100 * paid_any / tot:.0f}% reached a payout · avg ${paid / tot:,.0f} withdrawn")


def cmd_backtest(a):
    split = dt.date.fromisoformat(a.split)
    print("Fetching ~2 years of hourly bars from Yahoo (ES=F, NQ=F, ^VIX)...  rules: candle side, first break, MES 1.5x range filter")
    vh = fetch_bars("^VIX", "60m", "730d")
    vd = fetch_bars("^VIX", "1d", "5y")
    allt = {}
    syms = a.symbols.split(",")
    for sym in syms:
        spec = SPECS[sym]
        print(f"\nChecking {spec['yahoo']} data...")
        tr = hourly_trades(spec, vh, vd, bars=stable_bars(spec["yahoo"]), whipsaw=a.whipsaw)
        if spec["side"] == "candle" or not a.no_vix:      # gold always trades the candle's side
            tr = [t for t in tr if t["vix_ok"]]
        allt[sym] = (tr, spec)
        rule = ("opening-candle side, first break" + (f", skip range > {spec['wide']}x 20-day median" if spec.get("wide") else "")) if spec["side"] == "candle" else f"VIX filter {'off' if a.no_vix else 'on'}"
        print(f"\n{sym} ({spec['yahoo']}, 09:00-10:00 range, 3R, costs in, {rule})")
        stats(tr, "all")
        stats([t for t in tr if t["date"] < split], f"before {split}")
        stats([t for t in tr if t["date"] >= split], f"from {split}")
        years = sorted({t["date"].year for t in tr})
        for y in years:
            stats([t for t in tr if t["date"].year == y], str(y))
    dailies = {n: fetch_bars(SPECS[n]["yahoo"], "1d", "5y") for n in syms}

    def daily_for(names):
        days = sorted({t["date"] for n in names for t in allt[n][0]})
        out = []
        for d in days:
            pnl = worst = 0.0
            for n in names:
                tr, spec = allt[n]
                risk = a.risk if a.risk else DEFAULT_RISK[n]
                for t in tr:
                    if t["date"] == d:
                        m = 0 if a.no_mom else mom5(dailies[n], d)
                        r_eff = risk * (0.5 if m and m != t["d"] else 1.0)
                        qty = math.floor(r_eff / (t["w"] * spec["pv"] + cost_per_ct(spec)))
                        usd = qty * t["pts"] * spec["pv"]
                        pnl += usd
                        worst += min(usd, 0.0)
            out.append((pnl, worst))
        return out
    combos = [[s] for s in syms] + ([syms] if len(syms) > 1 else [])
    for names in combos:
        risks = " + ".join(f"{n} ${a.risk if a.risk else DEFAULT_RISK[n]:.0f}" for n in names)
        print(f"\nProp simulation · {risks} (whole contracts{', plain sizing' if a.no_mom else ', half size against the 5-day trend'}) · an evaluation started on every trade day")
        daily = daily_for(names)
        for plan in ("select50", "growth50"):
            payout_sim(daily, plan)
    print("\nHourly bars hide the order of events inside a bar; every ambiguity counts against the trade" + (" (an hour touching both edges = a loss)." if a.whipsaw == "loss" else " EXCEPT hours touching both edges, which are skipped (optimistic)."))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="truepath.py", description="TruePath Bot companion")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="today's MES / MNQ orders")
    p.add_argument("--risk", type=float, default=0, help="risk per trade per instrument ($); default MNQ $500, MES $400, MGC $250")
    p.add_argument("--symbols", default="MES,MNQ", help="MES (prop account), MNQ, MGC (experimental) - comma-separated")
    p.add_argument("--no-mom", action="store_true", help="plain sizing (no half size against the 5-day trend)")
    p.add_argument("--now", help='pin the clock, New York time, e.g. "2026-11-25 10:05"')
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("account", help="evaluation / funded tracker")
    p.add_argument("action", choices=["init", "log", "show", "payout", "funded"])
    p.add_argument("--plan", default="select50")
    p.add_argument("--phase", default="eval", choices=["eval", "funded"])
    p.add_argument("--pnl", type=float)
    p.add_argument("--date")
    p.add_argument("--amount", type=float)
    p.set_defaults(fn=cmd_account)
    p = sub.add_parser("backtest", help="re-test the rules on Yahoo hourly data + prop simulation")
    p.add_argument("--risk", type=float, default=0, help="default MNQ $500, MES $400, MGC $250")
    p.add_argument("--symbols", default="MES,MNQ", help="MES (prop account), MNQ, MGC (experimental) - comma-separated")
    p.add_argument("--no-mom", action="store_true", help="plain sizing (no half size against the 5-day trend)")
    p.add_argument("--split", default="2026-01-01")
    p.add_argument("--no-vix", action="store_true")
    p.add_argument("--whipsaw", default="loss", choices=["loss", "skip"],
                   help="an hour that touches both range edges: count a loss (default, matches 5-minute data) or skip it (old, optimistic)")
    p.set_defaults(fn=cmd_backtest)
    a = ap.parse_args(argv)
    if a.cmd == "account" and a.action == "log" and a.pnl is None:
        ap.error("account log needs --pnl")
    if a.cmd == "account" and a.action == "payout" and a.amount is None:
        ap.error("account payout needs --amount")
    a.fn(a)


if __name__ == "__main__":
    main()
