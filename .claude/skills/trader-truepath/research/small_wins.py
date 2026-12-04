"""Small, consistent wins on TruePath ML v1.9 (Dec 5 2026): do smaller targets / more size pass faster?
Same ML-kept days and v1.9 entries (exit_lab.py); targets in multiples of the stop on ALL days (normal and capped).
Fixed before running: target {0.5, 0.75, 1.0, 1.5 (= v1.9)} x risk {$400, $600}. Score per $80 Tradeify 50K purchase
(starts 2018-26 / 2022-26 / bootstrap): pass %, median trading days to PASS, paid %, median days to first payout, $.
Usage: python small_wins.py <data_dir>"""
import math, random, statistics, sys
import pandas as pd
import exit_lab as E, ml_audit as A, ml_orb as MO, wide_lab as W
from deploy_stats import FIRMS
import eval_levers as EL
from payout_lab import load_days


def trade(dd, k, risk):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return None
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    if not side:
        return None
    w, edge = hi - lo, (hi if side == 1 else lo)
    for j, x in enumerate(after):
        if x[0] >= 15 * 60:
            return None
        up, dn = x[2] >= hi, x[3] <= lo
        if not (up or dn):
            continue
        if (up and dn) or (1 if up else -1) != side:
            return None
        e = max(edge, x[1]) if side == 1 else min(edge, x[1])
        q = int(risk // (w * E.PV + E.COST))
        sd = w
        if q < 1:
            q, sd = 1, math.floor((risk - E.COST) / E.PV / E.TICK) * E.TICK
        stop, tgt = e - side * sd, e + side * k * sd
        for jj in range(j, len(after)):
            b = after[jj]
            if (b[3] <= stop) if side == 1 else (b[2] >= stop):
                px = stop if (jj == j or side * (b[1] - stop) > 0) else b[1]
                return q * (side * (px - e) * E.PV - E.COST)
            if jj > j and ((b[2] >= tgt) if side == 1 else (b[3] <= tgt)):
                return q * (side * (tgt - e) * E.PV - E.COST)
        return q * (side * (after[-1][4] - e) * E.PV - E.COST)
    return None


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    df = df[df.index.isin(D.keys())]
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    win = (base > 0).astype(float).where(base != 0)
    p, thr = MO.walk(MO.side_adjust(df), win, range(2012, 2027), "clf", keep=0.60)
    keep = p >= thr
    F = FIRMS["Tradeify"]
    print("ML v1.9 days · target as a multiple of the stop on every day · per $80 Tradeify 50K purchase")
    print("  (pass % · median trading days to pass · paid % · median days to 1st payout · $ per purchase)   |   2022-26 trades: win % · $/trade · $/day")
    for risk in (400.0, 600.0):
        for k in (0.5, 0.75, 1.0, 1.5):
            s = pd.Series({d: ((trade(D[d], k, risk) or 0.0) if keep.get(d, False) else 0.0) for d in df.index})
            dates, pnl = list(s.index), list(s.values)
            S1 = {r: pnl for r in EL.RISKS}
            pol = dict(eval=400.0, funded=400.0)
            views = [[EL.account(S1, i, pol) for i, d in enumerate(dates) if d.year >= lo] for lo in (2018, 2022)]
            i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
            bs, rng, bo = pnl[i0:], random.Random(4), []
            for _ in range(2000):
                seq = []
                while len(seq) < 504:
                    j = rng.randrange(0, len(bs) - 20)
                    seq += bs[j:j + 20]
                bo.append(EL.account({r: seq[:504] for r in EL.RISKS}, 0, pol))
            views.append(bo)
            txt = []
            for outs in views:
                n = len(outs)
                ps = [o for o in outs if o[0] == "pass"]
                paid = [o for o in outs if o[2] is not None]
                txt.append(f"{100 * len(ps) / n:3.0f}% {statistics.median([o[1] for o in ps]) if ps else float('nan'):4.0f}d · {100 * len(paid) / n:3.0f}% {statistics.median([o[2] for o in paid]) if paid else float('nan'):4.0f}d · ${statistics.mean(o[3] for o in outs):5,.0f}")
            x = s[(s.index.map(lambda d: d.year >= 2022))]
            t = x[x != 0]
            print(f"  ${risk:.0f} · {k:4}R  {' | '.join(txt)}   |   win {100 * (t > 0).mean():3.0f}% · {t.mean():+6.1f} · {x.mean():+5.1f}/day")


if __name__ == "__main__":
    main()
