"""Deployment statistics for the CURRENT strategy (bot v1.8 defaults, Dec 3 2026):
MNQ ORB, $400 fixed risk (half against the 5-day trend), first-break rule, 3R on normal days,
capped stop + 1.5x target on ranges too wide for 1 contract. 15-year NQ 5-minute data.

Part 1  Edge statistics with block-bootstrap 95% confidence intervals (20-day blocks).
Part 2  Per evaluation PURCHASE ($80), one account followed for up to 2 years (504 trading days):
        pass / fail / still in evaluation, payout probability, trading days from purchase to first
        payout, total paid per purchase, return per $80. Two ways:
          history   a purchase on every trading day of 2018-2026 and of 2022-2026
          bootstrap 4,000 purchases on 2-year futures rebuilt from 20-day blocks of 2018-2026
Firms (third-party 2026 summaries, modelled): Tradeify Select 50K, Lucid Flex 50K, TPT 50K (manual, +1 tick/side).
Usage: python deploy_stats.py <data_dir>"""
import math
import random
import statistics
import sys

from payout_lab import load_days
from wide_lab import day_result

FEE, H = 80.0, 504
FIRMS = {
    "Tradeify": dict(cons=0.40, win=150, cap=2500, split=1.0, slip=0),
    "Lucid":    dict(cons=0.50, win=150, cap=2000, split=0.9, slip=0),
    "TPT":      dict(cons=0.50, win=150, cap=2000, split=0.8, slip=1),
}


def account(pnl, s, F):
    """One purchase starting at day s. Returns (outcome, days_to_first_payout or None, total_paid, n_payouts)."""
    i, n = s, min(len(pnl), s + H)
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
        if bal >= 3000 and best <= F["cons"] * bal and nd >= 3:
            ok = True
            break
    if ok is None:
        return "open", None, 0.0, 0
    if not ok:
        return "fail", None, 0.0, 0
    bal = peak = 0.0
    floor, wins, first, paid, npay = -2000.0, 0, None, 0.0, 0
    while i < n:
        p = pnl[i]
        i += 1
        if bal + p <= floor:
            break
        bal += p
        wins += p >= F["win"]
        peak = max(peak, bal)
        floor = min(peak - 2000, 0.0)
        if wins >= 5 and bal > 0 and min(0.5 * bal, F["cap"]) >= 250:
            a = min(0.5 * bal, F["cap"])
            paid += a * F["split"]
            npay += 1
            first = first if first is not None else i - s
            bal -= a
            peak = max(peak - a, bal)
            wins = 0
    return "pass", first, paid, npay


def summarize(outs, label):
    n = len(outs)
    pas = sum(o[0] == "pass" for o in outs)
    fail = sum(o[0] == "fail" for o in outs)
    paid = [o for o in outs if o[1] is not None]
    days = [o[1] for o in paid]
    ev = statistics.mean(o[2] for o in outs)
    roi = (ev - FEE) / FEE
    win_purchase = 100 * sum(o[2] > FEE for o in outs) / n
    d50 = statistics.median(days) if days else float("nan")
    davg = statistics.mean(days) if days else float("nan")
    print(f"    {label:<26} pass {100 * pas / n:3.0f}% · fail {100 * fail / n:3.0f}% · open {100 * (n - pas - fail) / n:3.0f}% · "
          f"payout {100 * len(paid) / n:3.0f}% of purchases · first payout median {d50:4.0f} / avg {davg:4.0f} trading days "
          f"(≈{davg * 7 / 5:.0f} calendar) · paid per purchase avg ${ev:,.0f} · ROI {100 * roi:+.0f}% · purchases that earn back the fee {win_purchase:.0f}%")
    return ev, len(paid) / n


def main():
    D = load_days(sys.argv[1], "nq")
    closes = [dd["c"] for dd in D]
    res = {}
    for i, dd in enumerate(D):
        mom = 0
        if i >= 6:
            r5 = closes[i - 1] - closes[i - 6]
            mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
        res[dd["date"]] = day_result(dd, mom, "D")
    dates = [dd["date"] for dd in D]

    # ── Part 1: edge statistics ──
    print("PART 1 · EDGE (current rules, $400 sizing, real contracts, after costs)")
    rng = random.Random(1)
    for lab, lo, hi in (("2018-2026", 2018, 2026), ("2022-2026", 2022, 2026), ("last 12 months", None, None)):
        if lo:
            ds = [d for d in dates if lo <= d.year <= hi]
        else:
            ds = dates[-252:]
        day_p = [res[d]["pnl"] if res.get(d) and res[d]["taken"] else 0.0 for d in ds]
        tr = [p for d, p in zip(ds, day_p) if res.get(d) and res[d]["taken"]]
        n = len(tr)
        m, sd = statistics.mean(tr), statistics.stdev(tr)
        g, l_ = sum(x for x in tr if x > 0), -sum(x for x in tr if x < 0)
        eq = pk = dd = 0.0
        for x in day_p:
            eq += x
            pk = max(pk, eq)
            dd = min(dd, eq - pk)
        bm, bpf = [], []
        for _ in range(2000):
            seq = []
            while len(seq) < len(day_p):
                j = rng.randrange(0, max(1, len(day_p) - 20))
                seq += day_p[j:j + 20]
            t2 = [x for x in seq[:len(day_p)] if x != 0]
            if len(t2) > 5:
                bm.append(statistics.mean(t2))
                g2, l2 = sum(x for x in t2 if x > 0), -sum(x for x in t2 if x < 0)
                bpf.append(g2 / l2 if l2 else 9)
        q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
        print(f"  {lab:<15} {n} trades ({n / len(ds) * 100:.0f}% of days) · win {100 * sum(x > 0 for x in tr) / n:.0f}% · "
              f"${m:+.2f}/trade (95% CI {q(bm, .025):+.0f} to {q(bm, .975):+.0f}) · PF {g / l_:.2f} (CI {q(bpf, .025):.2f}–{q(bpf, .975):.2f}) · "
              f"t {m / (sd / math.sqrt(n)):+.2f} · P(edge ≤ 0) {100 * sum(x <= 0 for x in bm) / len(bm):.1f}% · max drawdown ${dd:,.0f} · net ${sum(tr):+,.0f}")

    # ── Part 2: per purchase ──
    print("\nPART 2 · PER $80 EVALUATION PURCHASE (one account, followed up to 2 years)")
    for name, F in FIRMS.items():
        print(f"  {name}")
        pnl_all = []
        for d in dates:
            r = res.get(d)
            pnl_all.append((r["pnl"] - (F["slip"] * 2 * 0.25 * 2.0 * r["q"])) if r and r["taken"] else 0.0)
        for lab, lo in (("history, starts 2018-2026", 2018), ("history, starts 2022-2026", 2022)):
            idx = [i for i, d in enumerate(dates) if d.year >= lo]
            outs = [account(pnl_all, i, F) for i in idx]
            summarize(outs, lab)
        base = [p for d, p in zip(dates, pnl_all) if d.year >= 2018]
        rng = random.Random(9)
        outs, evs = [], []
        for b in range(20):                              # 20 batches of 200 -> spread of the estimate
            bo = []
            for _ in range(200):
                seq = []
                while len(seq) < H:
                    j = rng.randrange(0, len(base) - 20)
                    seq += base[j:j + 20]
                bo.append(account(seq[:H], 0, F))
            outs += bo
            evs.append(statistics.mean(o[2] for o in bo))
        ev, _ = summarize(outs, "bootstrap, 4,000 futures")
        print(f"    {'':<26} avg paid per purchase across batches: ${min(evs):,.0f} – ${max(evs):,.0f} (fee $80)")


if __name__ == "__main__":
    main()
