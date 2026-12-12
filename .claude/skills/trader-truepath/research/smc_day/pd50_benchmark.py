"""How does price interact with the PRIOR-DAY 50% zone? ES / NQ 5-min, 2012-2026.
Zone: midpoint of the previous trading day's high-low range (CME day 18:00-17:00, and RTH 09:30-16:00 variant),
height 10% of that range (as in the indicator). Active for the whole trading day until 16:55.
Control: identical zone at a random fraction of the prior-day range (0.15-0.40 or 0.60-0.85).
Usage: python pd50_benchmark.py <data15_dir>"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

K, RACE = 12, 24
CATS = ("Reject (bounced >= 0.5 x max(ATR, zone))", "Clean break-through", "Break-through, retest & go", "Failed break-through", "Chop / no resolution")


def day_ranges(B, rth):
    hi, lo, first = {}, {}, {}
    for i in range(B.n):
        d = B.day[i]
        first.setdefault(d, i)
        if rth and not (570 <= B.m[i] < 960):
            continue
        hi[d] = max(hi.get(d, -1e18), B.H[i])
        lo[d] = min(lo.get(d, 1e18), B.L[i])
    days = sorted(first)
    out = []
    for d0, d1 in zip(days, days[1:]):
        if d0 in hi and d1 in B.full:
            last = max(j for j in range(first[d1], min(first[d1] + 400, B.n)) if B.day[j] == d1 and B.m[j] < 955 or j == first[d1])
            out.append((d1, hi[d0], lo[d0], first[d1], last))
    return out


def race(B, i, d, a, end):
    c = B.C[i]
    up, dn = c + d * a, c - d * a
    for k in range(i + 1, min(i + 1 + RACE, end + 1)):
        hu = B.H[k] >= up if d == 1 else B.L[k] <= up
        hd = B.L[k] <= dn if d == 1 else B.H[k] >= dn
        if hu and hd:
            return None
        if hu:
            return 1
        if hd:
            return 0
    return None


def to_extremes(B, i, ph, pl, end):
    """From close of bar i, which prior-day extreme is reached first today? returns ('PDH'|'PDL'|None, p_rw_PDH)."""
    c = B.C[i]
    if not (pl < c < ph):
        return None, None
    p_rw = (c - pl) / (ph - pl)
    for k in range(i + 1, end + 1):
        hh, hl = B.H[k] >= ph, B.L[k] <= pl
        if hh and hl:
            return None, None
        if hh:
            return "PDH", p_rw
        if hl:
            return "PDL", p_rw
    return "neither", p_rw


def study(B, zones):
    rows, trig = [], []
    for d, ph, pl, st, en, frac in zones:
        rng = ph - pl
        if rng <= 0 or en - st < 20:
            continue
        mid = pl + frac * rng
        half = 0.05 * rng
        top, bot = mid + half, mid - half
        a = B.atr[st - 1] if st > 0 else np.nan
        if np.isnan(a) or a <= 0:
            continue
        if B.L[st] <= top and B.H[st] >= bot:
            rows.append(dict(day=d, cat="Opened inside the zone", sess=None, yr=d.year, frac=frac))
            continue
        t = None
        for j in range(st + 1, en + 1):
            if B.H[j] >= bot and B.L[j] <= top:
                t = j
                break
        if t is None:
            rows.append(dict(day=d, cat="Not touched", sess=None, yr=d.year, frac=frac))
            continue
        appr = 1 if B.C[t - 1] < bot else -1           # +1 came from below (zone = resistance), -1 from above (support)
        near, far = (bot, top) if appr == 1 else (top, bot)
        a = B.atr[t - 1]
        zh = top - bot
        a = max(a, zh)                                  # moves are measured in max(ATR, zone height) so a bounce must clear the zone's own size
        beyond_far = lambda j: (B.C[j] > far) if appr == 1 else (B.C[j] < far)      # noqa: E731
        back_near = lambda j: (B.C[j] < near) if appr == 1 else (B.C[j] > near)     # noqa: E731
        away_appr = lambda j, x: (B.L[j] <= near - x * a) if appr == 1 else (B.H[j] >= near + x * a)  # noqa: E731
        run_far = lambda j, x: (B.H[j] >= far + x * a) if appr == 1 else (B.L[j] <= far - x * a)       # noqa: E731
        reenter = lambda j: (B.L[j] <= far) if appr == 1 else (B.H[j] >= far)        # noqa: E731
        cat, tr, cb, retest, failed = CATS[4], {}, None, False, None
        for j in range(t, min(t + K, en + 1)):
            if cb is None:
                if beyond_far(j):
                    cb = j
                    tr["first close through"] = (j, appr)
                    continue
                if away_appr(j, 0.5):
                    tr["reject confirmed"] = (j, -appr)
                    cat = CATS[0]
                    break
            elif failed is None:
                if back_near(j):
                    failed = j
                    tr["failed break (closed back)"] = (j, -appr)
                    continue
                if reenter(j) and j > cb:
                    if not retest:
                        tr["retest held"] = (j, appr) if beyond_far(j) else tr.get("retest held", None)
                    retest = True
                if run_far(j, 1.0):
                    cat = CATS[2] if retest else CATS[1]
                    break
            else:
                if away_appr(j, 0.5):
                    cat = CATS[3]
                    break
                if beyond_far(j):
                    failed, cb = None, j
        sess = V.session_of(B, B.m[t]) or ("Pre-NY" if 300 <= B.m[t] < 570 else "Other")
        ext, p_rw = to_extremes(B, t, ph, pl, en)
        rows.append(dict(day=d, cat=cat, sess=sess, yr=d.year, frac=frac, appr=appr, ext=ext, p_rw=p_rw,
                         ext_dir=(None if ext in (None, "neither") else (1 if ext == "PDH" else -1)), mins=B.m[t]))
        for k_, v in tr.items():
            if v is None:
                continue
            j, dr = v
            r = race(B, j, dr, max(B.atr[j], zh), en)
            if r is not None:
                trig.append(dict(trig=k_, win=r, sess=sess, yr=d.year))
    return pd.DataFrame(rows), pd.DataFrame(trig)


def P(x):
    return f"{100 * x:5.1f}%"


def main():
    rng = np.random.default_rng(50)
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), sp)
        for rth, lab in ((False, "CME full-session prior day"), (True, "RTH 09:30-16:00 prior day")):
            base = [z for z in day_ranges(B, rth) if z[0].year >= 2012]
            key = [z + (0.5,) for z in base]
            ctl = [z + (float(rng.choice([rng.uniform(0.15, 0.40), rng.uniform(0.60, 0.85)])),) for z in base]
            dk, tk = study(B, key)
            dc, tc = study(B, ctl)
            print(f"\n################ {name} · zone = 50% of the {lab} range (height 10% of range) · {len(dk):,} days 2012-2026")
            print(f"  touched today: {P((~dk.cat.isin(['Not touched', 'Opened inside the zone'])).mean())} · opened inside: "
                  f"{P((dk.cat == 'Opened inside the zone').mean())} · not touched: {P((dk.cat == 'Not touched').mean())}"
                  f"   (control level: touched {P((~dc.cat.isin(['Not touched', 'Opened inside the zone'])).mean())})")
            t = dk[~dk.cat.isin(["Not touched", "Opened inside the zone"])]
            tcx = dc[~dc.cat.isin(["Not touched", "Opened inside the zone"])]
            print("  first touch by session: " + " · ".join(f"{k} {P(v)}" for k, v in t.sess.value_counts(normalize=True).items()))
            print(f"  approached from below {P((t.appr == 1).mean())} / from above {P((t.appr == -1).mean())}")
            print(f"\n  WHAT PRICE DOES AT THE ZONE (next 12 bars after the first touch)   {'PD 50%':>8} {'2012-21':>8} {'2022-26':>8} {'control':>8}")
            for c in CATS:
                print(f"    {c:<36} {P((t.cat == c).mean()):>8} {P((t[t.yr <= 2021].cat == c).mean()):>8} "
                      f"{P((t[t.yr >= 2022].cat == c).mean()):>8} {P((tcx.cat == c).mean()):>8}")
            print("    by session (PD 50%): " + " | ".join(
                f"{s_}: " + " ".join(f"{c.split()[0]} {100 * (g.cat == c).mean():.0f}%" for c in CATS) for s_, g in t.groupby("sess") if len(g) >= 100))
            print(f"\n  WHAT HAPPENS NEXT (+1 ATR the implied way before -1 ATR; random = 50%)    {'n':>6} {'PD 50%':>7} {'2012-21':>8} {'2022-26':>8} {'control':>8}")
            for k_ in ("reject confirmed", "first close through", "retest held", "failed break (closed back)"):
                g, gc = tk[tk.trig == k_], tc[tc.trig == k_]
                if len(g) < 30:
                    continue
                print(f"    {k_:<64} {len(g):6d} {P(g.win.mean()):>7} {P(g[g.yr <= 2021].win.mean()):>8} "
                      f"{P(g[g.yr >= 2022].win.mean()):>8} {P(gc.win.mean()) if len(gc) else '   n/a':>8}")
            e = t[t.ext.isin(["PDH", "PDL"])]
            ec = tcx[tcx.ext.isin(["PDH", "PDL"])]
            # did it go to the extreme on the side it came FROM (bounce) or the far side (through)?
            back_side = ((e.ext == "PDL") & (e.appr == -1)) | ((e.ext == "PDH") & (e.appr == 1))
            print(f"\n  ZONE -> LEVEL: after the first touch, which prior-day extreme is reached first today?")
            print(f"    reached one: {P(len(e) / len(t))} of touches · the extreme on the side price CAME FROM: {P(1 - back_side.mean())} "
                  f"· the far side (went through the 50%): {P(back_side.mean())}")
            pdh = (e.ext == "PDH").mean()
            print(f"    PDH first {P(pdh)} vs random-walk expectation {P(e.p_rw.mean())} (control level: {P((ec.ext == 'PDH').mean())} vs {P(ec.p_rw.mean())})")


if __name__ == "__main__":
    main()
