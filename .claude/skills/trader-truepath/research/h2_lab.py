"""Pre-registered test H2 from reports/Insider and institutional trading research.md (Dec 7 2026):
gamma-conditioned last-30-minute intraday momentum (Gao-Han-Li-Zhou 2018; Baltussen-Da-Lammers-Martens 2021).

Signal: return from the 09:30 open to the 15:30 price (close of the 15:25 5-min bar; = "15:29 bar close" on 1-min),
or to 15:45 for the later variant. If |return| >= k, enter in its direction at the next bar's open (15:30 / 15:45) and exit
at the 16:00 price (close of the 15:55 bar; the 16:00 bar is never used). Catastrophe stop only: 3 x the 20-day average
15:30-16:00 high-low range. Full regular sessions only (first bar 09:30, last 15:55). MES and MNQ tested separately.
Costs per round trip: MNQ $4.10 base (1 tick/side) / $5.10 stress (2 ticks); MES $5.60 / $8.10.
Grid (12 cells): k {0, 0.5%, 1.0%} x regime {all days, prior-day VIX/VIX3M >= 0.95} x entry {15:30, 15:45}.
Protocol: in-sample 2010-2018, out-of-sample 2019-2026, sub-periods 2010-13 / 2014-18 / 2019-22 / 2023-26; the cell with the
highest in-sample PF (base cost, >= 30 trades) is chosen, out-of-sample read once.
Pass (stand-alone, absolute, as written in the report): OOS PF >= 1.25 base and >= 1.10 stress; net > 0 in every sub-period;
>= 2/3 of in-sample cells PF > 1; chosen cell in-sample t >= 2.6; >= 100 OOS trades (else underpowered).
ORB link (MNQ): if the ORB position is still open at 15:30 and the 15:30 signal (chosen k / regime) agrees, hold to the 16:00 price
instead of the 15:55 exit; if it disagrees, exit at the 15:30 open. Scored as the change to ORB P&L (no extra commissions).
Usage: python h2_lab.py <data_dir>"""
import bisect
import math
import os
import statistics
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import forward as F  # noqa: E402
import h1h4_lab as H  # noqa: E402

SPEC = {"MNQ": dict(f="nq_5m.parquet", pv=2.0, base=4.10, stress=5.10),
        "MES": dict(f="es_5m.parquet", pv=5.0, base=5.60, stress=8.10)}
SUBS = H.SUBS
IS_END = 2018


def sessions(path):
    d = pd.read_parquet(path)
    d["t"] = d.ts.dt.tz_localize(None)
    d["day"] = d.t.dt.date
    d["m"] = d.t.dt.hour * 60 + d.t.dt.minute
    c = d[(d.m >= 570) & (d.m < 960)]
    out = {}
    for day, g in c.groupby("day"):
        if day.weekday() >= 5 or g.m.iloc[0] != 570 or g.m.iloc[-1] != 955 or len(g) != 78:
            continue
        out[day] = {int(m): (o, h, l_, cl) for m, o, h, l_, cl in zip(g.m, g.open, g.high, g.low, g.close)}
    return out


def momentum_trades(S, rmap, keys):
    """All signals for every (entry time) with raw ingredients; filtering by k/regime is done later."""
    days = sorted(S)
    rng_hist = []
    rows = []
    for d in days:
        b = S[d]
        late = [b[m] for m in range(930, 960, 5)]
        lrng = max(x[1] for x in late) - min(x[2] for x in late)
        avg = statistics.mean(rng_hist[-20:]) if len(rng_hist) >= 20 else None
        rng_hist.append(lrng)
        if avg is None:
            continue
        vr = H.prior(rmap, keys, d)
        o930 = b[570][0]
        for ent in (930, 945):
            sig_px = b[ent - 5][3]
            r = sig_px / o930 - 1
            side = 1 if r > 0 else -1 if r < 0 else 0
            if side == 0:
                continue
            e = b[ent][0]
            stop = e - side * 3 * avg
            x = b[955][3]
            for m in range(ent, 960, 5):
                o, h, l_, c = b[m]
                if (side == 1 and l_ <= stop) or (side == -1 and h >= stop):
                    x = min(stop, o) if side == 1 else max(stop, o)
                    break
            rows.append(dict(date=d, ent=ent, ret=r, side=side, pts=side * (x - e), vr=vr))
    return rows


def st(p):
    n = len(p)
    if n < 2:
        return dict(n=n, pf=float("nan"), net=sum(p), avg=float("nan"), t=float("nan"), dd=0.0)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    eq = pk = dd = 0.0
    for x in p:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    sd = statistics.stdev(p)
    return dict(n=n, pf=g / lo if lo else float("inf"), net=sum(p), avg=statistics.mean(p), t=statistics.mean(p) / (sd / math.sqrt(n)), dd=dd)


def fmt(s):
    return f"n {s['n']:4d} · PF {s['pf']:.2f} · ${s['avg']:+6.2f}/trade · net ${s['net']:+8,.0f} · t {s['t']:+.2f} · maxDD ${s['dd']:,.0f}"


def cell_ok(r, k, reg, ent):
    return r["ent"] == ent and abs(r["ret"]) >= k and (not reg or (r["vr"] is not None and r["vr"] >= 0.95))


def run_symbol(sym, data, rmap, keys):
    sp = SPEC[sym]
    S = sessions(os.path.join(data, sp["f"]))
    rows = momentum_trades(S, rmap, keys)
    print(f"\n=== H2 {sym} · {min(S)} – {max(S)} · {len(S)} full sessions ===")
    cells = {}
    for k in (0.0, 0.005, 0.010):
        for reg in (False, True):
            for ent in (930, 945):
                lab = f"k {100 * k:.1f}% · {'ratio>=0.95' if reg else 'all days  '} · entry {ent // 60}:{ent % 60:02d}"
                cells[lab] = (k, reg, ent)

    def pnl(rs, cost):
        return [(r["date"], r["pts"] * sp["pv"] - cost) for r in rs]

    res = {}
    print("  in-sample grid (base cost):")
    for lab, (k, reg, ent) in cells.items():
        rs = [r for r in rows if cell_ok(r, k, reg, ent)]
        s = st([p for d, p in pnl(rs, sp["base"]) if d.year <= IS_END])
        res[lab] = (rs, s)
        print(f"    {lab}  {fmt(s)}")
    elig = {k_: v for k_, v in res.items() if v[1]["n"] >= 30}
    best = max(elig, key=lambda k_: elig[k_][1]["pf"])
    rs = res[best][0]
    pb, ps = pnl(rs, sp["base"]), pnl(rs, sp["stress"])
    o = st([p for d, p in pb if d.year > IS_END])
    os_ = st([p for d, p in ps if d.year > IS_END])
    plateau = sum(v[1]["pf"] > 1 for v in res.values()) / len(res)
    print(f"  CHOSEN on in-sample: {best}")
    print(f"  OUT-OF-SAMPLE (read once) base {fmt(o)} · stress PF {os_['pf']:.2f}")
    subs = [sum(p for d, p in pb if a <= d.year <= b) for a, b in SUBS]
    print("  net by sub-period (base): " + " · ".join(f"{a}-{b % 100:02d} ${x:+,.0f}" for (a, b), x in zip(SUBS, subs)))
    by_year = {}
    for d, p in pb:
        by_year.setdefault(d.year, []).append(p)
    print("  by year (base, chosen cell): " + " ".join(f"{y}:{sum(v):+.0f}" for y, v in sorted(by_year.items())))
    c1 = o["pf"] >= 1.25 and os_["pf"] >= 1.10
    c2 = all(x > 0 for x in subs)
    c3 = plateau >= 2 / 3
    c4 = res[best][1]["t"] >= 2.6
    c5 = o["n"] >= 100
    print(f"  OOS PF >= 1.25 base & >= 1.10 stress: {'PASS' if c1 else 'FAIL'} · every sub-period > 0: {'PASS' if c2 else 'FAIL'} · "
          f"plateau {100 * plateau:.0f}% of cells PF>1: {'PASS' if c3 else 'FAIL'} · in-sample t {res[best][1]['t']:+.2f} >= 2.6: "
          f"{'PASS' if c4 else 'FAIL'} · OOS trades {o['n']}: {'PASS' if c5 else 'UNDERPOWERED'}")
    print(f"  VERDICT H2 stand-alone {sym}: {'PASS' if all((c1, c2, c3, c4, c5)) else 'FAIL'}")
    return S, rows, cells[best]


def orb_link(S, rows, chosen, data):
    k, reg, _ = chosen
    sig = {r["date"]: r for r in rows if r["ent"] == 930}
    B5 = H.orb15.load(data)
    m = dict(F.MARKETS["MNQ"], risk=1e9)
    byday = {}
    for b in B5:
        byday.setdefault(b[0].date(), []).append(b)
    deltas, base = [], []
    n_agree = n_dis = 0
    for d in sorted(x for x in byday if x.weekday() < 5):
        r = F.settle_day(byday[d], d, m, 0)
        if not r or r.get("result") not in ("target", "stop", "end of day"):
            continue
        pnl = float(r["pnl1"]) + 2.0                          # base cost ($4.10)
        base.append((d, pnl))
        s = sig.get(d)
        hh, mm = map(int, r["entry_time"].split(":"))
        xh, xm = map(int, r["exit_time"].split(":"))
        open_at_1530 = hh * 60 + mm < 930 and (r["result"] == "end of day" or xh * 60 + xm >= 930)
        if not (s and d in S and open_at_1530 and cell_ok(s, k, reg, 930)):
            deltas.append((d, 0.0))
            continue
        side = 1 if r["side"] == "long" else -1
        b = S[d]
        if s["side"] == side:
            n_agree += 1
            if r["result"] != "end of day":
                deltas.append((d, 0.0))
                continue
            o, h, l_, c = b[955]
            x = c
            if (side == 1 and l_ <= r["stop"]) or (side == -1 and h >= r["stop"]):
                x = r["stop"]
            elif (side == 1 and h >= r["target"]) or (side == -1 and l_ <= r["target"]):
                x = r["target"]
            deltas.append((d, side * (x - r["exit"]) * 2.0))
        else:
            n_dis += 1
            x = b[930][0]
            deltas.append((d, side * (x - r["exit"]) * 2.0))
    new = [(d, p + dl) for (d, p), (_, dl) in zip(base, deltas)]
    print(f"\n=== H2 ORB link (MNQ ORB, base cost; signal = chosen k/regime at 15:30): agree {n_agree} · disagree {n_dis} ===")
    for lab, a, b_ in (("in-sample 2010-18", 2010, IS_END), ("out-of-sample 2019-26", IS_END + 1, 2026)):
        s0 = st([p for d, p in base if a <= d.year <= b_])
        s1 = st([p for d, p in new if a <= d.year <= b_])
        print(f"  {lab}: ORB {fmt(s0)}")
        print(f"  {lab}: +link {fmt(s1)} · ΔPF {s1['pf'] - s0['pf']:+.2f}")
    subs = [sum(x for d, x in deltas if a <= d.year <= b_) for a, b_ in SUBS]
    print("  change in net by sub-period: " + " · ".join(f"{a}-{b_ % 100:02d} ${x:+,.0f}" for (a, b_), x in zip(SUBS, subs)))
    s0 = st([p for d, p in base if d.year > IS_END])
    s1 = st([p for d, p in new if d.year > IS_END])
    f1 = s1["pf"] >= s0["pf"] + 0.10 and s1["dd"] >= s0["dd"]
    f2 = all(x >= 0 for x in subs)
    print(f"  F1 OOS ΔPF >= +0.10 & DD no worse: {'PASS' if f1 else 'FAIL'} · F2 no sub-period worse: {'PASS' if f2 else 'FAIL'}")
    print(f"  VERDICT H2 ORB link: {'PASS' if f1 and f2 else 'FAIL'}")


def main():
    data = sys.argv[1]
    rmap = H.vix_ratio(data)
    keys = sorted(rmap)
    out = {}
    for sym in ("MNQ", "MES"):
        out[sym] = run_symbol(sym, data, rmap, keys)
    S, rows, chosen = out["MNQ"]
    orb_link(S, rows, chosen, data)


if __name__ == "__main__":
    main()
