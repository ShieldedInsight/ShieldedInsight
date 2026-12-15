import sys, statistics as st
src = open(sys.argv[2]).read(); g = {}; sys.argv = [sys.argv[0], sys.argv[1]]
exec(src[:src.index("base, stress =")], g)
base, stress = g['series'](2022, 2026), g['series'](2018, 2021); run = g['run']
FEE = 258.0   # Select 150K evaluation with code (list $369); reset/replacement assumed = buying a new evaluation
D = [(0, 800), (10, 1000), (20, 1200)]
def slot(ser, start, R, H, lock):
    """One account slot: buy an eval at `start`; if it fails, buy a new one the next day; stop at first pass or horizon."""
    t = start; bought = 0
    while t < H:
        bought += 1
        r, k = run(ser[t:], R=R, cons=None, lock=lock, horizon=H - t)
        if r == 'pass': return 1, bought, t + k
        if r == 'open': return 0, bought, None
        t += k   # failed on day t+k; next eval starts the following day
    return 0, bought, None
for lock in (False, True):
    print(f"\n### drawdown {'stops at start balance' if lock else 'keeps trailing (conservative)'} · no consistency · halving on · setup D (stagger 0/10/20, $800/$1,000/$1,200 per leg)")
    for H, lab in ((63, "1 quarter"), (126, "2 quarters")):
        for per, ser in (("2022-26", base), ("2018-21", stress)):
            P = []; B = []; days = []
            for i in range(0, len(ser) - H - 1):
                p = b = 0
                for off, R in D:
                    ps, bt, dd = slot(ser[i:], off, R, H, lock); p += ps; b += bt
                    if dd: days.append(dd - off)
                P.append(p); B.append(b)
            n = len(P); dist = [sum(x == k for x in P) / n for k in range(4)]
            print(f"  {lab:10s} {per}: funded accounts 0/1/2/3 = {', '.join(f'{100*d:3.0f}%' for d in dist)} | P(>=1) {100*(1-dist[0]):3.0f}% | avg funded {st.mean(P):.2f} | evals bought avg {st.mean(B):.1f} (90th pct {sorted(B)[int(.9*n)]}) = ${FEE*st.mean(B):,.0f} fees | median days to pass {st.median(days) if days else '-'}")
