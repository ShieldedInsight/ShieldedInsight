"""Levers to raise payout odds and pass faster (Dec 3 2026), current strategy (bot v1.8), Tradeify Select 50K,
$80 per purchase, one account followed up to 2 years. Levers fixed before running; chosen on purchases started
2018-2021, checked once on 2022-2026, plus a 2-year block bootstrap of 2018-2026.
  L0  current            $400 eval / $400 funded, payout 50% of profit, 3R normal days, half size against trend
  L1  eval $500          $500 in the evaluation, $400 funded
  L2  eval $600          $600 eval, $400 funded
  L3  funded $300        $400 eval, $300 funded
  L4  $500 / $300        $500 eval, $300 funded
  L5  coast to pass      eval: $200 once within $1,000 of the target
  L6  floor guard        $200 whenever the room to the trailing floor is under $1,000 (both phases)
  L7  payout 25%         withdraw 25% of profit (keep a bigger cushion)
  L8  1.5R everywhere    normal-day target 1.5x the range (wide days already 1.5x)
  L9  no half size       full risk even against the 5-day trend
  L10 + overnight leg    add the MNQ overnight reversal (1 contract, 2 ATR stop, exit 09:00) on top
Usage: python eval_levers.py <data_dir>"""
import os
import random
import statistics
import sys

import pandas as pd

import wide_lab as W
from payout_lab import load_days

FEE, H = 80.0, 504
RISKS = (200.0, 300.0, 400.0, 500.0, 600.0)


def streams(D, normal_k=3.0, mom_on=True):
    W.NORMAL_K = normal_k
    closes = [dd["c"] for dd in D]
    out = {}
    for r in RISKS:
        W.RISK = r
        s = []
        for i, dd in enumerate(D):
            mom = 0
            if mom_on and i >= 6:
                r5 = closes[i - 1] - closes[i - 6]
                mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
            x = W.day_result(dd, mom, "D")
            s.append(x["pnl"] if x and x["taken"] else 0.0)
        out[r] = s
    W.RISK, W.NORMAL_K = 400.0, 3.0
    return out


def overnight_leg(data, dates):
    import vwap_lab as L
    import vwap_robust as VR
    import mr_robust as MR
    d = pd.read_parquet(os.path.join(data, "nq_60m.parquet"))
    B = L.annotate([(t.to_pydatetime(), o, h, l_, c, v) for t, o, h, l_, c, v in zip(d.ts, d.open, d.high, d.low, d.close, d.volume)])
    VR.add_atr(B)
    MR.prep(B)
    P = {"tick": 0.25, "bar": 60, "cost": 2 * (1.55 / 2.0 + 0.25)}
    sig = MR.fam_signals()["Overnight rev."]["x0.0"]
    tr = MR.run(B, sig, P, "ON", "atr2", "eod", "Overnight rev.")
    by = {}
    for sid, side, pts in tr:
        by[sid] = by.get(sid, 0.0) + pts * 2.0
    return [by.get(dd, 0.0) for dd in dates]


def account(S, s, policy, extra=None):
    """S: {risk: pnl list}. policy: dict(eval, funded, coast, guard, payfrac)."""
    i, n = s, min(len(S[400.0]), s + H)
    bal = peak = best = 0.0
    floor, nd, ok = -2000.0, 0, None
    while i < n:
        r = policy["eval"]
        if policy.get("coast") and bal >= 3000 - 1000:
            r = 200.0
        if policy.get("guard") and bal - floor < 1000:
            r = 200.0
        p = S[r][i] + (extra[i] if extra else 0.0)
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
        return ("open" if ok is None else "fail"), i - s, None, 0.0
    days_pass = i - s
    bal = peak = 0.0
    floor, wins, first, paid = -2000.0, 0, None, 0.0
    while i < n:
        r = policy["funded"]
        if policy.get("guard") and bal - floor < 1000:
            r = 200.0
        p = S[r][i] + (extra[i] if extra else 0.0)
        i += 1
        if bal + p <= floor:
            break
        bal += p
        wins += p >= 150
        peak = max(peak, bal)
        floor = min(peak - 2000, 0.0)
        a = min(policy.get("payfrac", 0.5) * bal, 2500)
        if wins >= 5 and bal > 0 and a >= 250:
            paid += a
            first = first if first is not None else i - s
            bal -= a
            peak = max(peak - a, bal)
            wins = 0
    return "pass", days_pass, first, paid


def row(outs):
    n = len(outs)
    pas = [o for o in outs if o[0] == "pass"]
    paid = [o for o in outs if o[2] is not None]
    return dict(pas=100 * len(pas) / n, fail=100 * sum(o[0] == "fail" for o in outs) / n,
                dpass=statistics.median([o[1] for o in pas]) if pas else float("nan"),
                payout=100 * len(paid) / n, dpay=statistics.median([o[2] for o in paid]) if paid else float("nan"),
                usd=statistics.mean(o[3] for o in outs))


def main():
    data = sys.argv[1]
    D = load_days(data, "nq")
    dates = [dd["date"] for dd in D]
    base = streams(D)
    s15 = streams(D, normal_k=1.5)
    s_nomom = streams(D, mom_on=False)
    on = overnight_leg(data, dates)
    L = {
        "L0  current ($400/$400)": (base, dict(eval=400.0, funded=400.0), None),
        "L1  eval $500": (base, dict(eval=500.0, funded=400.0), None),
        "L2  eval $600": (base, dict(eval=600.0, funded=400.0), None),
        "L3  funded $300": (base, dict(eval=400.0, funded=300.0), None),
        "L4  eval $500 / funded $300": (base, dict(eval=500.0, funded=300.0), None),
        "L5  coast to pass": (base, dict(eval=400.0, funded=400.0, coast=True), None),
        "L6  floor guard": (base, dict(eval=400.0, funded=400.0, guard=True), None),
        "L7  payout 25%": (base, dict(eval=400.0, funded=400.0, payfrac=0.25), None),
        "L8  1.5R everywhere": (s15, dict(eval=400.0, funded=400.0), None),
        "L9  no half size": (s_nomom, dict(eval=400.0, funded=400.0), None),
        "L10 + overnight leg": (base, dict(eval=400.0, funded=400.0), on),
    }
    hdr = f"  {'lever':<30}{'pass':>6}{'fail':>6}{'days→pass':>10}{'payout':>8}{'days→1st $':>11}{'$ / purchase':>13}"
    for lab, lo, hi in (("CHOOSE · purchases started 2018-2021", 2018, 2021), ("CHECK · purchases started 2022-2026", 2022, 2026)):
        print(f"\n{lab}\n{hdr}")
        idx = [i for i, d in enumerate(dates) if lo <= d.year <= hi]
        for name, (S, pol, ex) in L.items():
            r = row([account(S, i, pol, ex) for i in idx])
            print(f"  {name:<30}{r['pas']:5.0f}%{r['fail']:5.0f}%{r['dpass']:10.0f}{r['payout']:7.0f}%{r['dpay']:11.0f}{r['usd']:13,.0f}")
    print(f"\nBOOTSTRAP · 3,000 two-year futures from 20-day blocks of 2018-2026\n{hdr}")
    i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
    for name, (S, pol, ex) in L.items():
        rng = random.Random(4)
        outs = []
        for _ in range(3000):
            idx = []
            while len(idx) < H:
                j = rng.randrange(i0, len(dates) - 20)
                idx += list(range(j, j + 20))
            idx = idx[:H]
            SS = {r: [S[r][k] for k in idx] for r in RISKS}
            outs.append(account(SS, 0, pol, [ex[k] for k in idx] if ex else None))
        r = row(outs)
        print(f"  {name:<30}{r['pas']:5.0f}%{r['fail']:5.0f}%{r['dpass']:10.0f}{r['payout']:7.0f}%{r['dpay']:11.0f}{r['usd']:13,.0f}")


if __name__ == "__main__":
    main()
