import csv, sys, random, statistics as st
F = sys.argv[1]
rows = list(csv.reader(open(F))); H = rows[0]
iO, iN = H.index("MNQ ORB v2.0"), H.index("MNQ NR4 ORB")
days = [(r[0], float(r[iO]), float(r[iN])) for r in rows[1:]]
SLIP = 3.0  # $ per active leg-day at $400 risk (≈1 extra tick/side on ~3 MNQ), same proxy as prop_150k.py
def series(lo, hi):
    out = []
    for d, o, n in days:
        y = int(d[:4])
        if lo <= y <= hi:
            out.append(((o - SLIP) if o else 0.0) + ((n - SLIP) if n else 0.0))
    return out
TARGET, DD = 9000.0, 4500.0
def run(path, R, cons, lock, halve=True, horizon=63):
    """path: daily P&L at $400 per leg. Returns ('pass'|'fail'|'open', day_index)."""
    bal = peak = 0.0; best = 0.0
    for k, p in enumerate(path[:horizon], 1):
        floor = (min(peak - DD, 0.0) if lock else peak - DD)
        scale = R / 400.0 * (0.5 if halve and bal - floor < DD / 2 else 1.0)
        pnl = p * scale; bal += pnl
        if bal <= floor: return 'fail', k
        best = max(best, pnl); peak = max(peak, bal)   # EOD trailing: peak updates on day close
        if bal >= TARGET and (cons is None or best <= cons * bal): return 'pass', k
    return 'open', horizon
def rolling(ser, **kw):
    res = [run(ser[i:], **kw) for i in range(0, len(ser) - kw.get('horizon', 63))]
    n = len(res); return {s: sum(r[0] == s for r in res) / n for s in ('pass', 'fail', 'open')}
def boot(ser, n=4000, block=10, seed=5, **kw):
    rnd = random.Random(seed); out = []
    H = kw.get('horizon', 63)
    for _ in range(n):
        path = []
        while len(path) < H:
            i = rnd.randrange(len(ser)); path += ser[i:i + block]
        out.append(run(path, **kw))
    return {s: sum(r[0] == s for r in out) / n for s in ('pass', 'fail', 'open')}
base, stress = series(2022, 2026), series(2018, 2021)
print(f"Data: ORB v2.0 + NR4 daily P&L at $400/leg (research sharpe_books_daily.csv), 2022-26 {len(base)} days, 2018-21 {len(stress)} days, minus slippage proxy")
print("Select 150K eval: $9,000 target, $4,500 EOD trailing DD, no DLL; risk halved when cushion < $2,250. Horizon = 63 trading days (one quarter).")
print("Cells: pass / fail / still open after the quarter (%), rolling historical starts | block bootstrap\n")
for lock in (False, True):
    for cons in (0.30, 0.40, 0.50, None):
        print(f"-- drawdown {'stops at start balance' if lock else 'keeps trailing'} · consistency {('%d%%' % (cons*100)) if cons else 'off'}")
        for R in (600, 800, 1000, 1200, 1500):
            a = rolling(base, R=R, cons=cons, lock=lock); b = boot(base, R=R, cons=cons, lock=lock); c = rolling(stress, R=R, cons=cons, lock=lock)
            f = lambda m: f"{100*m['pass']:3.0f}/{100*m['fail']:3.0f}/{100*m['open']:3.0f}"
            print(f"   ${R:>5}/leg  2022-26 hist {f(a)} | boot {f(b)} || 2018-21 hist {f(c)}")
