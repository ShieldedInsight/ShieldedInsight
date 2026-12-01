"""Mean-reversion robustness grid (Dec 1 2026) on MES / MNQ / MBT, hourly Jul 2024 - Nov 2026
(in-sample before 2026, out-of-sample 2026). Grid fixed before running. All trades FADE the move.

Families (3 settings each):
  RSI extreme      RSI(2) < 10 / > 90 | RSI(3) < 15 / > 85 | RSI(5) < 20 / > 80
  Bollinger        close outside BB(20, k), k = 2 | 2.5 | 3
  Gap fade         09:00-10:00 bar closes > g x daily ATR away from the prior cash close (15:00 bar
                   close); fade at 10:00. g = 0.25 | 0.5 | 1.0 (RTH only, once a day)
  Extreme move     price > k x daily ATR from the prior cash close; fade once a day. k = 0.75 | 1 | 1.5
  Spike bar        a bar's range > m x ATR(14) and it closes in its outer third; fade. m = 2 | 2.5 | 3
  Overnight rev.   cash session (09:00 open -> 15:00 bar close) moved > x daily ATR; fade it from
                   the 18:00 open to the 09:00 open. x = 0 | 0.5 | 1.0
Stops   : 1 ATR | 2 ATR | beyond the signal bar's extreme
Exits   : 1R | 2R | session VWAP | prior cash close | end of day (overnight: 1R | 2R | 09:00 open)
Windows : RTH (10:00-15:00, flat 15:55) | full (18:00-16:30, flat 16:55) | overnight family: 18:00 -> 09:00
Costs, flat rules, at most 3 trades a day, conservative intrabar order as in vwap_robust.py."""
import itertools
import sys
import vwap_lab as L
from vwap_robust import COMM, SLIP, WINDOWS, rel, add_atr, pf, spearman, med

WIN = dict(WINDOWS, ON=(0, 60, 900))     # overnight: enter on the 18:00 bar's open only, flat by 09:00


def prep(B):
    add_atr(B)
    c = [b["c"] for b in B]
    # RSI (Wilder)
    for n in (2, 3, 5):
        ag = al = None
        for i, b in enumerate(B):
            ch = c[i] - c[i - 1] if i else 0.0
            g, l_ = max(ch, 0), max(-ch, 0)
            ag = g if ag is None else (ag * (n - 1) + g) / n
            al = l_ if al is None else (al * (n - 1) + l_) / n
            b[f"rsi{n}"] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i, b in enumerate(B):
        w = c[max(0, i - 19):i + 1]
        m = sum(w) / len(w)
        b["sma"], b["std"] = m, (sum((x - m) ** 2 for x in w) / len(w)) ** 0.5
    # per session: cash open (09:00 bar open), cash close (15:00 bar close), range -> daily ATR
    ses = {}
    for b in B:
        s = ses.setdefault(b["sid"], {"h": b["h"], "l": b["l"], "o9": None, "c15": None})
        s["h"], s["l"] = max(s["h"], b["h"]), min(s["l"], b["l"])
        if b["t"].hour == 9:
            s["o9"] = b["o"]
        if b["t"].hour == 15:
            s["c15"] = b["c"]
    sids = sorted(ses)
    trs, prev = [], {}
    for j, sd in enumerate(sids):
        if j:
            p = ses[sids[j - 1]]
            datr = sum(trs[-14:]) / len(trs[-14:]) if trs else None
            prev[sd] = {"pclose": p["c15"], "datr": datr, "o9": p["o9"], "c15": p["c15"]}
        trs.append(ses[sd]["h"] - ses[sd]["l"])
    for b in B:
        pv = prev.get(b["sid"], {})
        b["pclose"], b["datr"] = pv.get("pclose"), pv.get("datr")
        b["prev_o9"], b["prev_c15"] = pv.get("o9"), pv.get("c15")


def fam_signals():
    F = {}
    F["RSI extreme"] = {f"RSI{n}<{lo}": (lambda n, lo: lambda B, i, st: (1 if B[i][f"rsi{n}"] < lo else -1 if B[i][f"rsi{n}"] > 100 - lo else 0))(n, lo)
                        for n, lo in ((2, 10), (3, 15), (5, 20))}
    F["Bollinger"] = {f"BB{k}": (lambda k: lambda B, i, st: (1 if B[i]["c"] < B[i]["sma"] - k * B[i]["std"] else -1 if B[i]["c"] > B[i]["sma"] + k * B[i]["std"] else 0))(k)
                      for k in (2.0, 2.5, 3.0)}

    def gap(g):
        def f(B, i, st):
            b = B[i]
            if b["t"].hour != 9 or not b["pclose"] or not b["datr"]:
                return 0
            x = b["c"] - b["pclose"]
            return -1 if x > g * b["datr"] else 1 if x < -g * b["datr"] else 0
        return f
    F["Gap fade"] = {f"g{g}": gap(g) for g in (0.25, 0.5, 1.0)}

    def extreme(k):
        def f(B, i, st):
            b = B[i]
            if not b["pclose"] or not b["datr"] or st.get(("x", b["sid"])):
                return 0
            x = b["c"] - b["pclose"]
            d = -1 if x > k * b["datr"] else 1 if x < -k * b["datr"] else 0
            return d
        return f
    F["Extreme move"] = {f"k{k}": extreme(k) for k in (0.75, 1.0, 1.5)}

    def spike(m):
        def f(B, i, st):
            b = B[i]
            r = b["h"] - b["l"]
            if r <= m * b["atr"] or r <= 0:
                return 0
            pos = (b["c"] - b["l"]) / r
            return -1 if pos > 2 / 3 else 1 if pos < 1 / 3 else 0
        return f
    F["Spike bar"] = {f"m{m}": spike(m) for m in (2.0, 2.5, 3.0)}

    def overnight(x):
        def f(B, i, st):
            if i + 1 >= len(B) or B[i + 1]["t"].hour != 18:
                return 0
            nb = B[i + 1]
            if not nb["prev_o9"] or not nb["prev_c15"] or not nb["datr"]:
                return 0
            mv = nb["prev_c15"] - nb["prev_o9"]
            return 1 if mv < -x * nb["datr"] else -1 if mv > x * nb["datr"] and x > 0 else 0
        return f
    F["Overnight rev."] = {f"x{x}": overnight(x) for x in (0.0, 0.5, 1.0)}
    return F


ONCE_A_DAY = {"Gap fade", "Extreme move"}


def run(B, sig, P, win, stop, ex, fam):
    e0, e1, flat = WIN[win]
    out, per_day, st = [], {}, {}
    i, n = 20, len(B)
    while i < n - 1:
        b, nb = B[i], B[i + 1]
        d = sig(B, i, st)
        cross = win == "ON"
        if d == 0 or (nb["sid"] != b["sid"] and not cross) or not (e0 <= rel(nb["t"]) < e1) or per_day.get(nb["sid"], 0) >= 3:
            i += 1
            continue
        if fam in ONCE_A_DAY:
            if st.get(("x", nb["sid"])):
                i += 1
                continue
            st[("x", nb["sid"])] = True
        e = nb["o"]
        s = (b["l"] if d == 1 else b["h"]) - d * P["tick"] if stop == "bar" else e - d * float(stop[3:]) * b["atr"]
        risk = d * (e - s)
        if risk <= P["tick"]:
            i += 1
            continue
        tgt = None
        if ex.endswith("R"):
            tgt = e + d * float(ex[:-1]) * risk
        elif ex == "vwap":
            tgt = b["svwap"] if nb["sid"] == b["sid"] else None
        elif ex == "pclose":
            tgt = nb["pclose"]
        if tgt is not None and d * (tgt - e) <= 0:
            i += 1
            continue
        j, x = i + 1, None
        while j < n and B[j]["sid"] == nb["sid"]:
            c = B[j]
            if rel(c["t"]) + P["bar"] > flat:
                x, j = B[j - 1]["c"], j - 1
                break
            if (c["l"] <= s) if d == 1 else (c["h"] >= s):
                x = min(s, c["o"]) if d == 1 else max(s, c["o"])
                break
            if tgt is not None and ((c["h"] >= tgt) if d == 1 else (c["l"] <= tgt)):
                x = tgt
                break
            j += 1
        if x is None:
            j = min(j, n - 1)
            x = B[j]["c"]
        out.append((nb["sid"], d, d * (x - e) - P["cost"]))
        per_day[nb["sid"]] = per_day.get(nb["sid"], 0) + 1
        i = max(j, i + 1)
    return out


def main():
    STOPS = ["atr1", "atr2", "bar"]
    for sym in sys.argv[1].split(","):
        yahoo = {"MES": "ES=F", "MNQ": "NQ=F", "MBT": "BTC=F"}[sym]
        pv, tick = {"MES": 5.0, "MNQ": 2.0, "MBT": 0.1}[sym], {"MBT": 5.0}.get(sym, 0.25)
        B = L.annotate(L.T.fetch_bars(yahoo, "60m", "730d"))
        prep(B)
        P = {"tick": tick, "bar": 60, "cost": 2 * (COMM[sym] / pv + SLIP[sym] * tick)}
        print(f"\n{sym} · 1h · {B[0]['t']:%Y-%m-%d} – {B[-1]['t']:%Y-%m-%d}")
        print(f"  {'family':<15} {'window':<5} {'configs':>7} {'IS>1':>6} {'IS med':>7} {'OOS>1':>6} {'OOS med':>8} {'rank r':>7}  best-IS → OOS · median PF by side IS / OOS")
        for fam, sets in fam_signals().items():
            wins = ["ON"] if fam == "Overnight rev." else (["RTH"] if fam == "Gap fade" else ["RTH", "full"])
            exits = ["1R", "2R", "eod"] if fam == "Overnight rev." else ["1R", "2R", "vwap", "pclose", "eod"]
            for win in wins:
                rows = []
                for (lab, sig), stop, ex in itertools.product(sets.items(), STOPS, exits):
                    tr = run(B, sig, P, win, stop, ex, fam)
                    is_ = [p for d, s_, p in tr if d.year < 2026]
                    oos = [p for d, s_, p in tr if d.year == 2026]
                    if len(is_) >= 30 and len(oos) >= 10:
                        side = lambda yr, sd: pf([p for d, s_, p in tr if (d.year < 2026) == yr and s_ == sd])
                        rows.append((f"{lab}/{stop}/{ex}", pf(is_), pf(oos), len(is_), len(oos), side(True, 1), side(True, -1), side(False, 1), side(False, -1)))
                if not rows:
                    print(f"  {fam:<15} {win:<5} too few trades")
                    continue
                ip, op = [r[1] for r in rows], [r[2] for r in rows]
                best = max(rows, key=lambda r: r[1])
                print(f"  {fam:<15} {win:<5} {len(rows):7d} {100 * sum(v > 1 for v in ip) / len(rows):5.0f}% {med(ip):7.2f} "
                      f"{100 * sum(v > 1 for v in op) / len(rows):5.0f}% {med(op):8.2f} {spearman(ip, op):+7.2f}  "
                      f"{best[0]} {best[1]:.2f} ({best[3]}) → {best[2]:.2f} ({best[4]}) · "
                      f"L {med([r[5] for r in rows]):.2f}/{med([r[7] for r in rows]):.2f} S {med([r[6] for r in rows]):.2f}/{med([r[8] for r in rows]):.2f}")


if __name__ == "__main__":
    main()
