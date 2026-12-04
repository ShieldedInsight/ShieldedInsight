"""How often do payouts arrive? (Dec 5 2026) TruePath ML v1.9 (ML-kept days, wide days 1.5x, $400), Tradeify Select 50K,
$80 per evaluation, slots re-bought after a fail / breach, copy-traded (every account takes the same trade).
Payout policies (third-party 2026 summaries, modelled):
  Flex   payout after 5 winning days >= $150 (not consecutive): 50% of profit, cap $2,500, min $250
  Daily  payout any day the profit is above a $2,100 buffer: withdraw (profit - $2,100), cap $1,250, min $250;
         after the first payout each cycle must add new profit
Portfolios: 5, 10 and 20 slots, starts staggered 10 trading days apart. History 2018-2026 and 2022-2026.
Reports: payouts a month, share of 2-week windows with at least one payout, median gap between payouts (any account),
median gap between payouts of one funded account, net $ a year after fees.
Usage: python payout_cadence.py <data_dir>"""
import statistics
import sys

import pandas as pd

import exit_lab as E
import ml_audit as A
import ml_orb as MO
import wide_lab as W
from payout_lab import load_days

FEE = 80.0


def slot(pnl, s, policy):
    ev, i, n = [], s, len(pnl)
    acct_gaps = []
    while i < n:
        ev.append((i, -FEE))
        bal = peak = best = 0.0
        floor, nd, ok = -2000.0, 0, None
        while i < n:
            p = pnl[i]
            i += 1
            if bal + p <= floor:
                ok = False
                break
            bal += p
            best = max(best, p)
            nd += p != 0
            peak = max(peak, bal)
            floor = min(peak - 2000, 0.0)
            if bal >= 3000 and best <= 0.4 * bal and nd >= 3:
                ok = True
                break
        if not ok:
            continue
        bal = peak = 0.0
        floor, wins, last, cyc0, paid_once = -2000.0, 0, None, 0.0, False
        while i < n:
            p = pnl[i]
            i += 1
            if bal + p <= floor:
                break
            bal += p
            wins += p >= 150
            peak = max(peak, bal)
            floor = min(peak - 2000, 0.0)
            amt = 0.0
            if policy == "Flex" and wins >= 5 and bal > 0:
                amt = min(0.5 * bal, 2500)
            if policy == "Daily" and bal > 2100 and (not paid_once or bal > cyc0):
                amt = min(bal - 2100, 1250)
            if amt >= 250:
                ev.append((i - 1, amt))
                if last is not None:
                    acct_gaps.append(i - 1 - last)
                last = i - 1
                bal -= amt
                peak = max(peak - amt, bal)
                wins, cyc0, paid_once = 0, bal, True
    return ev, acct_gaps


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    df = df[df.index.isin(D.keys())]
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    win = (base > 0).astype(float).where(base != 0)
    p, thr = MO.walk(MO.side_adjust(df), win, range(2012, 2027), "clf", keep=0.60)
    keep = p >= thr
    s = pd.Series({d: ((E.trade(D[d], "V1") or 0.0) if keep.get(d, False) else 0.0) for d in df.index})
    print("TruePath ML v1.9 (wide 1.5x) · Tradeify Select 50K · $80 evaluations · copy-traded slots, staggered 10 days")
    for lo in (2018, 2022):
        idx = [i for i, d in enumerate(s.index) if d.year >= lo]
        pnl = [s.iloc[i] for i in idx]
        dates = [s.index[i] for i in idx]
        yrs = len(dates) / 252
        print(f"\n  history from {lo} ({yrs:.1f} years)")
        for policy in ("Flex", "Daily"):
            for k in (5, 10, 20):
                evs, gaps1 = [], []
                for j in range(k):
                    e, g = slot(pnl, 10 * j, policy)
                    evs += e
                    gaps1 += g
                pays = sorted(i for i, v in evs if v > 0)
                net = sum(v for _, v in evs)
                fees = -sum(v for _, v in evs if v < 0)
                windows = [(w, w + 10) for w in range(0, len(dates) - 10, 10)]
                hit = sum(1 for a, b in windows if any(a <= x < b for x in pays))
                gaps = [b - a for a, b in zip(pays, pays[1:]) if b > a]
                print(f"    {policy:<5} {k:2d} slots: {len(pays) / (yrs * 12):4.1f} payouts/month · 2-week windows with a payout {100 * hit / len(windows):3.0f}% · "
                      f"median gap (any account) {statistics.median(gaps) if gaps else float('nan'):3.0f} trading days · one account {statistics.median(gaps1) if gaps1 else float('nan'):3.0f} · "
                      f"net ${net / yrs:+8,.0f}/yr (fees ${fees / yrs:,.0f}/yr)")


if __name__ == "__main__":
    main()
