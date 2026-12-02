"""MNQ ORB (the bot's locked rules) on 15 years of NQ 1-minute data: the Part F report and the account
simulations (Dec 2 2026). No rule or setting is changed here; only the sizing per account is applied.

In-sample = sessions before 2022-01-01 (~70%); out-of-sample = 2022-01-01 onward (~30%).
Accounts (risk per trade; half when the side is against the 5-day trend; whole contracts, skip at 0):
  Tradeify Select 50K   $400 · target $3,000 · $2,000 EOD trailing (locks at the start balance) · 40% consistency
  Tradeify Select 150K  $900 · target $9,000 · $4,500 EOD trailing · 40% consistency  (third-party rule summaries)
  Tradovate cash $5K / $10K   2% of equity · stop for the day at -10% · day margin cap: 50% of equity / $100 per MNQ
Prop sims start an evaluation on every trading day; funded = Select Flex (payout after 5 days >= $150 / $250,
50% of profit, cap $2,500 / $3,000, no consistency).
Usage: python orb15.py <data_dir>"""
import math
import os
import statistics
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import forward as F  # noqa: E402

PV, COST = 2.0, 2 * (1.55 + 0.25 * 2.0)          # $ per point, round-trip $ per contract
SPLIT = 2022


def load(data):
    d = pd.read_parquet(os.path.join(data, "nq_5m.parquet"))
    return [(t.to_pydatetime(), o, h, l_, c, v) for t, o, h, l_, c, v in zip(d.ts, d.open, d.high, d.low, d.close, d.volume)]


def trades(B5):
    m = dict(F.MARKETS["MNQ"], risk=1e9)          # huge risk: qty irrelevant, we size later
    byday = {}
    for b in B5:
        byday.setdefault(b[0].date(), []).append(b)
    out, closes, days = [], [], []
    for d in sorted(x for x in byday if x.weekday() < 5):
        db = byday[d]
        mom = 0
        if len(closes) >= 6:
            r5 = closes[-1] - closes[-6]
            mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
        r = F.settle_day(db, d, m, mom)
        cash = [x for x in db if 9 * 60 + 30 <= x[0].hour * 60 + x[0].minute < 16 * 60]
        if cash:
            closes.append(cash[-1][4])
        if r is None:
            continue
        days.append(d)
        if r.get("result") in ("target", "stop", "end of day"):
            side = 1 if r["side"] == "long" else -1
            out.append(dict(date=d, side=side, width=float(r["width"]), pnl1=float(r["pnl1"]),
                            R=float(r["R"]), pts=float(r["pts"]), against=bool(mom) and mom != side, result=r["result"]))
    return out, days


def report(tr, label):
    p = [t["pnl1"] for t in tr]
    n = len(p)
    if n < 3:
        print(f"  {label}: {n} trades")
        return
    m, sd = statistics.mean(p), statistics.stdev(p)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    eq = pk = dd = 0.0
    for x in p:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    top10 = sum(sorted(p, reverse=True)[:10])
    print(f"  {label}: {n} trades · win {100 * sum(x > 0 for x in p) / n:.0f}% · avg R {statistics.mean(t['R'] for t in tr):+.3f} · "
          f"{statistics.mean(t['pts'] for t in tr):+.2f} pts · ${m:+.2f}/trade/contract · PF {g / lo:.2f} · t {m / (sd / math.sqrt(n)):+.2f} · "
          f"max DD ${dd:,.0f}/contract · worst day ${min(p):,.0f} · top-10 trades = {100 * top10 / sum(p) if sum(p) > 0 else float('nan'):.0f}% of net")


def size(t, risk):
    per = t["width"] * PV + COST
    r = risk * (0.5 if t["against"] else 1.0)
    return int(r // per) if per > 0 else 0


def prop(trs, days, risk, plan, max_ct):
    """Every trading day is a start; returns pass %, fail %, open %, median days to pass, payout %, avg paid."""
    tmap = {t["date"]: t for t in trs}
    daily = []
    for d in days:
        t = tmap.get(d)
        q = min(size(t, risk), max_ct) if t else 0
        pnl = q * t["pnl1"] if t else 0.0
        worst = q * min(t["pnl1"], -(t["width"] * PV + COST)) if t and t["result"] != "target" else min(pnl, 0.0)
        daily.append((d, pnl, min(worst, pnl, 0.0)))
    n = len(daily)
    res = {"pass": 0, "fail": 0, "open": 0, "paid": 0, "usd": 0.0, "dtp": []}
    for s in range(n):
        bal = peak = best = 0.0
        floor, ok, i, ndays = -plan["dd"], None, s, 0
        while i < n:
            _, pnl, worst = daily[i]
            if bal + worst <= floor:
                ok = False
                break
            bal += pnl
            best = max(best, pnl)
            ndays += pnl != 0
            peak = max(peak, bal)
            floor = min(peak - plan["dd"], 0.0)
            i += 1
            if bal >= plan["target"] and best <= plan["cons"] * bal and ndays >= 3:
                ok = True
                break
        if ok is None:
            res["open"] += 1
            continue
        if not ok:
            res["fail"] += 1
            continue
        res["pass"] += 1
        res["dtp"].append(i - s)
        bal = peak = 0.0
        floor, wins, got = -plan["dd"], 0, 0.0
        while i < n:
            _, pnl, worst = daily[i]
            if bal + worst <= floor:
                break
            bal += pnl
            wins += pnl >= plan["win_day"]
            peak = max(peak, bal)
            floor = min(peak - plan["dd"], 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, plan["cap"]) >= 250:
                amt = min(0.5 * bal, plan["cap"])
                got += amt
                bal -= amt
                wins = 0
                peak = max(peak - amt, bal)
            i += 1
        res["usd"] += got
        res["paid"] += got > 0
    tot = n
    md = statistics.median(res["dtp"]) if res["dtp"] else float("nan")
    return (f"{100 * res['pass'] / tot:3.0f}% passed · {100 * res['fail'] / tot:3.0f}% failed · {100 * res['open'] / tot:3.0f}% unfinished · "
            f"median {md:.0f} trading days to pass · {100 * res['paid'] / tot:3.0f}% reached a payout · avg ${res['usd'] / tot:,.0f} withdrawn")


def cash(trs, start_bal, start_year, end_year=None):
    bal, pk, dd, worst_day, skipped, n = start_bal, start_bal, 0.0, 0.0, 0, 0
    for t in trs:
        if t["date"].year < start_year or (end_year and t["date"].year > end_year):
            continue
        risk = 0.02 * bal
        q = min(size(t, risk), int(0.5 * bal // 100))
        if q < 1:
            skipped += 1
            continue
        pnl = max(q * t["pnl1"], -0.10 * bal)
        worst_day = min(worst_day, pnl / bal)
        bal += pnl
        n += 1
        pk = max(pk, bal)
        dd = min(dd, bal / pk - 1)
        if bal <= 0:
            break
    yrs = ((end_year or 2026) - start_year) + (11 / 12 if not end_year else 1)
    cagr = (bal / start_bal) ** (1 / yrs) - 1 if bal > 0 else -1
    return f"${start_bal:,.0f} from {start_year} → ${bal:,.0f} · {100 * cagr:+.0f}%/yr · max drawdown {100 * dd:.0f}% · worst day {100 * worst_day:.1f}% · {n} trades, {skipped} skipped (1 contract > 2%)"


def main():
    B5 = load(sys.argv[1])
    tr, days = trades(B5)
    IS = [t for t in tr if t["date"].year < SPLIT]
    OOS = [t for t in tr if t["date"].year >= SPLIT]
    print(f"MNQ ORB · locked rules TP-ORB-forward-4 · NQ 1-minute data {days[0]} – {days[-1]} · per contract, after costs ($6.10 round trip)")
    report(IS, f"IN-SAMPLE 2010–2021")
    report(OOS, f"OUT-OF-SAMPLE 2022–2026")
    report([t for t in tr if t["date"].year >= 2018], "regime 2018–2026")
    for side, nm in ((1, "long"), (-1, "short")):
        report([t for t in OOS if t["side"] == side], f"OOS {nm}s")
    print("  by year (PF · $/trade/contract · trades):")
    for y in sorted({t["date"].year for t in tr}):
        p = [t["pnl1"] for t in tr if t["date"].year == y]
        g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
        print(f"    {y}: PF {g / lo if lo else 0:4.2f} · {statistics.mean(p):+7.2f} · {len(p)}")
    plans = {
        "Tradeify Select 50K · $400": (400, dict(target=3000, dd=2000, cons=0.40, win_day=150, cap=2500), 40),
        "Tradeify Select 150K · $900": (900, dict(target=9000, dd=4500, cons=0.40, win_day=250, cap=3000), 120),
    }
    for period, lo_, hi_ in (("all starts 2010–2026", 0, 9999), ("starts 2018–2026", 2018, 9999), ("starts 2022–2026 (OOS)", 2022, 9999)):
        print(f"\n  Prop simulation · {period}")
        dd_ = [d for d in days if lo_ <= d.year <= hi_]
        tt = [t for t in tr if lo_ <= t["date"].year <= hi_]
        for name, (risk, plan, mx) in plans.items():
            print(f"    {name:<28} {prop(tt, dd_, risk, plan, mx)}")
    print("\n  Tradovate cash accounts · 2% risk · -10% daily stop")
    for y in (2011, 2018, 2022):
        for b in (5000, 10000):
            print(f"    {cash(tr, b, y)}")


if __name__ == "__main__":
    main()
