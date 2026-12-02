"""Account economics for the MNQ ORB (Dec 2 2026): which risk per trade gives the best payout ROI on
Tradeify Select 50K / 150K (Flex funded: payout after 5 winning days, 50% of profit, cap, min $250).
Risk is CHOSEN on evaluations started 2018-2021 and CHECKED on starts 2022-2026.
Winning day = the firm's threshold ($150 on 50K, $250 on 150K) and, separately, the user's $250 goal.
Usage: python orb_econ.py <data_dir>"""
import statistics, sys
import orb15 as O

def econ_period(trs, days, cut, risk, plan, max_ct, win_day):
    tmap = {t["date"]: t for t in trs}
    daily = []
    for d in days:
        t = tmap.get(d)
        q = min(O.size(t, risk), max_ct) if t else 0
        pnl = q * t["pnl1"] if t else 0.0
        worst = min(pnl, -q * (t["width"] * O.PV + O.COST) if t and t["result"] != "target" else pnl, 0.0) if t else 0.0
        daily.append((pnl, worst))
    n = len(daily)
    out = dict(pas=0, fail=0, open=0, paid_any=0, usd=0.0, npay=0, gaps=[], dtp=[], funded_days=0)
    for s in range(cut):
        bal = peak = best = 0.0; floor = -plan["dd"]; ok = None; i = s; nd = 0
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor: ok = False; break
            bal += pnl; best = max(best, pnl); nd += pnl != 0
            peak = max(peak, bal); floor = min(peak - plan["dd"], 0.0); i += 1
            if bal >= plan["target"] and best <= plan["cons"] * bal and nd >= 3: ok = True; break
        if ok is None: out["open"] += 1; continue
        if not ok: out["fail"] += 1; continue
        out["pas"] += 1; out["dtp"].append(i - s)
        bal = peak = 0.0; floor = -plan["dd"]; wins = 0; got = 0.0; last = i
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor: break
            bal += pnl; wins += pnl >= win_day; peak = max(peak, bal); floor = min(peak - plan["dd"], 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, plan["cap"]) >= 250:
                amt = min(0.5 * bal, plan["cap"]); got += amt; bal -= amt; wins = 0; peak = max(peak - amt, bal)
                out["npay"] += 1; out["gaps"].append(i - last + 1); last = i + 1
            i += 1
        out["usd"] += got; out["paid_any"] += got > 0
    tot = cut
    windays = sum(1 for p, _ in daily if p >= 250) / max(1, sum(1 for p, _ in daily if p != 0))
    return (f"pass {100*out['pas']/tot:3.0f}% fail {100*out['fail']/tot:3.0f}% · median {statistics.median(out['dtp']) if out['dtp'] else float('nan'):4.0f} days to pass · "
            f"payout {100*out['paid_any']/tot:3.0f}% of starts · {out['npay']/max(out['pas'],1):4.1f} payouts per funded acct · "
            f"median {statistics.median(out['gaps']) if out['gaps'] else float('nan'):3.0f} trading days between payouts · "
            f"${out['usd']/tot:6,.0f} withdrawn per start · {100*windays:3.0f}% of trade days ≥ $250")

tr, days = O.trades(O.load(sys.argv[1]))
PLANS = {"50K": (dict(target=3000, dd=2000, cons=0.40, cap=2500), 40, 150, (200, 300, 400, 500, 600)),
         "150K": (dict(target=9000, dd=4500, cons=0.40, cap=3000), 120, 250, (450, 700, 900, 1200, 1500))}
for name, (plan, mx, wd, risks) in PLANS.items():
    for wd_lab, wdv in ((f"firm ${wd}", wd), ("your $250", 250)):
        if name == "150K" and wd_lab.startswith("your"): continue
        print(f"\nTradeify Select {name} · winning day = {wd_lab}")
        for lab, lo, hi in (("CHOOSE  starts 2018-2021", 2018, 2021), ("CHECK   starts 2022-2026", 2022, 2026)):
            print(f"  {lab}")
            dd_ = [d for d in days if lo <= d.year]          # a start can run into later years
            st_days = [d for d in days if lo <= d.year <= hi]
            for r in risks:
                # restrict starts to the period, but let each run continue to the end of the data
                sub = [d for d in days if d >= st_days[0]]
                cut = len(st_days)
                print(f"    risk ${r:<5} {econ_period(tr, sub, cut, r, plan, mx, wdv)}")
