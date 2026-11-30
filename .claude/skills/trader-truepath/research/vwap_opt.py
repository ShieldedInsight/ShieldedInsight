"""Optimize the VWAP reclaim / trap (Nov 30 2026). Grid fixed in advance:
filter {none, weekly, weekly+monthly} x target {1, 1.5, 2, 3}R x max trades a day {1, 3}.
Choose on in-sample (before 2026) only; then print out-of-sample (2026) and the 5-minute check."""
import math, sys, itertools
import vwap_lab as L
T = L.T

def sig(B, i, P, mode, R):
    if i < 2 or B[i - 2]["sid"] != B[i]["sid"]:
        return None
    a, m, b = B[i - 2], B[i - 1], B[i]
    for d in (1, -1):
        if d * (a["c"] - a["svwap"]) > 0 and d * (m["c"] - m["svwap"]) < 0 and d * (b["c"] - b["svwap"]) > 0:
            if "w" in mode and d * (b["c"] - b["wvwap"]) <= 0: continue
            if "m" in mode and d * (b["c"] - b["mvwap"]) <= 0: continue
            ext = min(m["l"], b["l"]) if d == 1 else max(m["h"], b["h"])
            return (d, ext - d * P["tick"], "R", R)
    return None

def st(tr):
    n = len(tr)
    if n < 2: return dict(n=n, pf=0, t=0, r=0, pts=0)
    p = [t["pts"] for t in tr]; mu = sum(p) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in p) / (n - 1))
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return dict(n=n, pf=g / lo if lo else 9.99, t=mu / (sd / math.sqrt(n)) if sd else 0, r=sum(t["R"] for t in tr) / n, pts=mu)

grid = list(itertools.product(["none", "w", "wm"], [1.0, 1.5, 2.0, 3.0], [1, 3]))
for sym in sys.argv[1].split(","):
    data = {}
    for tf, rng, bar, flat in (("1h", "730d", 60, 960), ("5m", "60d", 5, 955)):
        B = L.annotate(T.fetch_bars(L.YAHOO[sym], "60m" if tf == "1h" else "5m", rng))
        data[tf] = (B, {"tick": 0.25, "bar": bar, "flat": flat, "cost_pts": 2 * (1.55 / L.PV[sym] + 0.25), "flip_n": 6})
    rows = []
    for mode, R, mx in grid:
        res = {}
        for tf in ("1h", "5m"):
            B, P = data[tf]
            run_sig = lambda B_, i, P_, s_: sig(B_, i, P_, mode, R)
            tr = L.run(B, P, run_sig, mx)
            res[tf] = tr
        rows.append((mode, R, mx, res))
    print(f"\n{sym} · IN-SAMPLE (Jul 2024 – Dec 2025, 1h) · sorted by in-sample t")
    def IS(r): return st([t for t in r[3]["1h"] if t["date"].year < 2026])
    def H(r, y): return st([t for t in r[3]["1h"] if t["date"].year == y])
    rows.sort(key=lambda r: -IS(r)["t"])
    for r in rows:
        s = IS(r); a, b = H(r, 2024), H(r, 2025)
        print(f"  {r[0]:>4} {r[1]:>3}R max{r[2]}  n {s['n']:3d}  {s['pts']:+6.2f} pts  R {s['r']:+.3f}  PF {s['pf']:.2f}  t {s['t']:+.2f}   (2024 PF {a['pf']:.2f} · 2025 PF {b['pf']:.2f})")
    globals().setdefault("ROWS", {})[sym] = rows

# ── out-of-sample check of the shortlist (fixed from the in-sample table above) ──
SHORT = {"MNQ": [("none", 2.0, 1), ("none", 2.0, 3), ("w", 2.0, 3)]}
for sym, picks in SHORT.items():
    if sym not in ROWS: continue
    print(f"\n{sym} · OUT-OF-SAMPLE · shortlist chosen on in-sample")
    for r in ROWS[sym]:
        if (r[0], r[1], r[2]) in picks:
            o = st([t for t in r[3]["1h"] if t["date"].year == 2026]); f = st(r[3]["5m"])
            print(f"  {r[0]:>4} {r[1]:>3}R max{r[2]}  2026 1h: n {o['n']:3d} {o['pts']:+6.2f} pts R {o['r']:+.3f} PF {o['pf']:.2f} t {o['t']:+.2f}"
                  f"   |  5m Sep–Nov: n {f['n']:3d} {f['pts']:+6.2f} pts PF {f['pf']:.2f}")
