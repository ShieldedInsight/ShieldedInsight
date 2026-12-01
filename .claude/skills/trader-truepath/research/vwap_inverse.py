"""What happens on the OTHER side of the popular VWAP setups (Dec 1 2026).
For every variant in vwap_lab.py: the gross result before costs, the result after costs, and the
exact mirror trade (enter the opposite way at the same price, with the original stop as the target
and the original target as the stop). Mirror net = -(gross) - costs, because both sides pay costs.
Markets: MES, MNQ, MBT (Yahoo BTC=F as the proxy; 0.1 BTC per contract)."""
import math, sys
import vwap_lab as L

L.YAHOO["MBT"], L.PV["MBT"], L.TICK["MBT"] = "BTC=F", 0.1, 5.0
COMM = {"MES": 1.55, "MNQ": 1.55, "MBT": 2.50}
SLIP = {"MES": 1, "MNQ": 1, "MBT": 2}

def st(p):
    n = len(p)
    if n < 2: return f"{n:4d} tr"
    mu = sum(p) / n; sd = math.sqrt(sum((x - mu) ** 2 for x in p) / (n - 1))
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return f"{n:4d} tr · {mu:+8.2f} pts · PF {g / lo if lo else 9.99:4.2f} · t {mu / (sd / math.sqrt(n)) if sd else 0:+5.2f}"

for sym in sys.argv[1].split(","):
    cost = 2 * (COMM[sym] / L.PV[sym] + SLIP[sym] * L.TICK[sym])
    for tf, rng, bar, flat in (("1h", "730d", 60, 16 * 60 + 55), ("5m", "60d", 5, 16 * 60 + 55)):
        B = L.annotate(L.T.fetch_bars(L.YAHOO[sym], "60m" if tf == "1h" else "5m", rng))
        P = {"tick": L.TICK[sym], "bar": bar, "flat": 15 * 60 + 55 if sym != "MBT" else flat, "cost_pts": cost, "flip_n": 3 if tf == "1h" else 6}
        print(f"\n{sym} · {tf} · {B[0]['t']:%Y-%m-%d} – {B[-1]['t']:%Y-%m-%d} · costs {cost:.2f} pts (${cost * L.PV[sym]:.2f}) a round trip")
        print(f"  {'variant':<36} {'GROSS (before costs)':<44} {'MIRROR after costs (all)':<44} mirror by year (PF)")
        for name, sig in L.VARIANTS:
            tr = L.run(B, P, sig)
            gross = [t["pts"] + cost for t in tr]
            mirror = [-g - cost for g in gross]
            yrs = ""
            if tf == "1h":
                for y in (2024, 2025, 2026):
                    m = [-(t["pts"] + cost) - cost for t in tr if t["date"].year == y]
                    g_, l_ = sum(x for x in m if x > 0), -sum(x for x in m if x < 0)
                    yrs += f"{y % 100}: {g_ / l_ if l_ else 0:4.2f} " if m else f"{y % 100}:  -   "
            print(f"  {name:<36} {st(gross):<44} {st(mirror):<44} {yrs}")
