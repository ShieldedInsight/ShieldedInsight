"""TruePath risk agent: checks every pending paper proposal against the whole portfolio and
auto-approves it only if it meets every criterion. Paper money only; nothing is sent to any venue.

    python truepath/predict/risk_agent.py            # report: portfolio worst case, expectancy, verdict per proposal
    python truepath/predict/risk_agent.py --auto     # also approve the proposals that pass (logged to trader/predict/risk_log.jsonl)

How it measures risk
  Questions:   positions on the same question are grouped, including a Polymarket market and its Kalshi twin
               from trader/predict/pairs.json. Legs of a price-sum basket form one mutually exclusive group.
  Worst case:  for each group, every way it can settle (YES or NO; or which one outcome wins, or none) is
               scored, and the worst is taken. The sum over groups is the portfolio's worst case: every
               question settling against you at once. It assumes paired markets settle the same way.
  Stress:      separately, a basket's loss if its own assumption fails (venues settle differently, or more
               than one outcome wins) is its full cost.
  Expectancy:  probability-weighted P&L over each group's scenarios, with one probability per question (the
               average live YES mid across venues). A hedge that pays the same whatever happens has expectancy
               equal to its guaranteed profit; a one-sided trade bought at the ask shows the spread it paid.

Criteria (CRITERIA below; every one must pass, else the proposal stays pending for the user):
  1. it passes paper.py's own rules at approval (measurable edge; risk at most 3x profit; limits; fills in full),
     and it is not an automatic cross-venue match (pair_finder.py): those always wait for the user to confirm
  2. guaranteed profit >= $0.10 and >= 0.25% of cost (assumption holding)
  3. stress loss (assumption failing) <= $100
  4. portfolio worst case after the trade >= -$250
  5. trade expectancy at live mid prices >= $0
  6. at most 3 auto-approvals and $300 auto-approved cost per UTC day
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path
from types import SimpleNamespace

import paper
from paper import book, load, market_info

ROOT = Path(__file__).resolve().parents[2]
LOG = Path(__import__("os").environ.get("TP_RISK_LOG", ROOT / "trader" / "predict" / "risk_log.jsonl"))
PAIRS = ROOT / "trader" / "predict" / "pairs.json"
# Raised on Dec 2, 2026 at the user's request: $100 per trade (was $50), stress $100 (was $50),
# daily auto-approved cost $300 (was $150), portfolio worst-case floor -$250 (was -$150).
CRITERIA = {"min_profit_usd": 0.10, "min_profit_pct": 0.0025, "max_stress_loss": 100.0, "min_portfolio_worst": -250.0,
            "min_expectancy": 0.0, "max_auto_per_day": 3, "max_auto_cost_per_day": 300.0}


def question_key(venue: str, market: str) -> str:
    """Same question across venues -> same key (via pairs.json); else the market itself."""
    if PAIRS.exists():
        for pr in json.loads(PAIRS.read_text()).get("pairs", []):
            if market in (pr["polymarket"], pr["kalshi"]):
                return "pair:" + pr["name"]
    return f"{venue}:{market}"


_mid_cache: dict = {}


def yes_mid(venue: str, market: str) -> float | None:
    k = (venue, market)
    if k not in _mid_cache:
        try:
            b = book(market_info(venue, market), "yes")
            bid = b["bids"][0][0] if b["bids"] else None
            ask = b["asks"][0][0] if b["asks"] else None
            _mid_cache[k] = (bid + ask) / 2 if bid is not None and ask is not None else (bid or ask)
        except Exception:
            _mid_cache[k] = None
    return _mid_cache[k]


def legs_of(acct: dict, extra: dict | None = None) -> list[dict]:
    """Open positions (plus a proposal's legs, as if filled) as uniform legs."""
    out = [{"venue": p["venue"], "market": p["market"], "side": p["side"], "shares": p["shares"], "cost": p["cost"],
            "group": ("basket:" + p["basket"]) if p.get("basket") and _kind(acct, p["basket"]).startswith("buy_all") else None}
           for p in acct["positions"]]
    if extra:
        legs = extra["legs"] if extra.get("basket") else [{"venue": extra["venue"], "market": extra["market"], "side": extra["side"],
                                                            "shares": extra["quote_shares"], "cost": extra["max_loss"]}]
        grp = ("basket:" + extra["id"]) if extra.get("basket") and extra["kind"].startswith("buy_all") else None
        out += [{"venue": l["venue"], "market": l["market"], "side": l["side"], "shares": l["shares"], "cost": l["cost"], "group": grp} for l in legs]
    for l in out:
        l["q"] = question_key(l["venue"], l["market"])
    return out


def _kind(acct: dict, pid: str) -> str:
    return next((p.get("kind", "") for p in acct["proposals"] if p["id"] == pid), "")


def scenario_groups(legs: list[dict]) -> list[tuple[str, list[str], dict]]:
    """Group legs by question (and mutually exclusive baskets) and score every way each group can settle.
    Returns [(kind, questions, {scenario: (P&L, probability or None)})]."""
    by_q = defaultdict(list)
    for l in legs:
        by_q[l["q"]].append(l)
    groups, seen = [], set()
    excl = defaultdict(set)
    for l in legs:
        if l["group"]:
            excl[l["group"]].add(l["q"])
    for qs in excl.values():
        groups.append(("exclusive", sorted(qs)))
        seen |= qs
    groups += [("single", [q]) for q in by_q if q not in seen]

    def p_yes(q: str) -> float | None:
        # one probability per question: the average YES mid of its markets on every venue
        mids = [yes_mid(l["venue"], l["market"]) for l in by_q[q]]
        mids = [m for m in mids if m is not None]
        return sum(mids) / len(mids) if mids else None

    out = []
    for kind, qs in groups:
        gl = list(chain.from_iterable(by_q[q] for q in qs))
        scen = {}
        if kind == "single":
            py = p_yes(qs[0])
            for s, pr in (("YES", py), ("NO", None if py is None else 1 - py)):
                scen[s] = (sum(l["shares"] * (1.0 if l["side"].upper() == s else 0.0) - l["cost"] for l in gl), pr)
        else:
            ps = {q: p_yes(q) for q in qs}
            tot = sum(v for v in ps.values() if v is not None)
            scale = 1 / tot if tot > 1 else 1.0
            for winner in qs + ["none"]:
                pr = (ps[winner] * scale if ps[winner] is not None else None) if winner != "none" else max(0.0, 1 - tot * scale)
                scen[f"{winner} wins"] = (sum(l["shares"] * (1.0 if (l["q"] == winner) == (l["side"] == "yes") else 0.0) - l["cost"] for l in gl), pr)
        out.append((kind, qs, scen))
    return out


def worst_case(legs: list[dict]) -> tuple[float, list[str]]:
    """Every group settling the worst way for you at once."""
    total, notes = 0.0, []
    for kind, qs, scen in scenario_groups(legs):
        name, (val, _) = min(scen.items(), key=lambda kv: kv[1][0])
        total += val
        notes.append(f"{qs[0][:60]}{' (+%d)' % (len(qs) - 1) if len(qs) > 1 else ''}: worst if {name} -> {val:+.2f}")
    return round(total, 2), notes


def expectancy(legs: list[dict]) -> float | None:
    """Probability-weighted P&L over each group's scenarios, one probability per question (live mids).
    A hedge that pays the same in every scenario has expectancy equal to its guaranteed profit."""
    ev = 0.0
    for kind, qs, scen in scenario_groups(legs):
        vals = [v for v, _ in scen.values()]
        if max(vals) - min(vals) < 1e-9:
            ev += vals[0]
            continue
        if any(pr is None for _, pr in scen.values()):
            return None
        ev += sum(v * pr for v, pr in scen.values())
    return round(ev, 2)


def assess(acct: dict, prop: dict) -> dict:
    cost = prop["usd"] if prop.get("basket") else prop["max_loss"]
    payout = prop["payout_if_right"]
    profit = payout - cost
    stress = prop.get("at_risk_if_assumption_fails", prop["max_loss"])
    before, _ = worst_case(legs_of(acct))
    after, notes = worst_case(legs_of(acct, prop))
    trade_legs = legs_of({"positions": [], "proposals": []}, prop)
    ev = expectancy(trade_legs)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    done = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    done = [d for d in done if d.get("action") == "approved" and d["at"].startswith(today)]
    c = CRITERIA
    checks = {
        "edge_and_3to1": (prop.get("edge") in paper.RULES["edges"], f"edge {prop.get('edge')}; 3:1 and limits re-checked at fill"),
        "verified": (prop.get("verified", True) is not False,
                     "hand-checked question" if prop.get("verified", True) is not False else
                     "automatic cross-venue match: the user must confirm both venues settle it the same way"),
        "profit": (profit >= c["min_profit_usd"] and profit >= c["min_profit_pct"] * cost,
                   f"guaranteed ${profit:.2f} on ${cost:.2f} ({profit / max(cost, 1e-9):.2%}); needs >= ${c['min_profit_usd']:.2f} and >= {c['min_profit_pct']:.2%}"),
        "stress": (stress <= c["max_stress_loss"], f"loss if the assumption fails ${stress:.2f}; limit ${c['max_stress_loss']:.0f}"),
        "portfolio_worst": (after >= c["min_portfolio_worst"], f"portfolio worst case {before:+.2f} -> {after:+.2f}; floor {c['min_portfolio_worst']:+.0f}"),
        "expectancy": (ev is not None and ev >= c["min_expectancy"], f"trade expectancy at live mids {('n/a' if ev is None else f'{ev:+.2f}')}; needs >= {c['min_expectancy']:+.2f}"),
        "daily_caps": (len(done) < c["max_auto_per_day"] and sum(d.get("cost", 0) for d in done) + cost <= c["max_auto_cost_per_day"],
                       f"{len(done)} auto-approved today for ${sum(d.get('cost', 0) for d in done):.2f}; caps {c['max_auto_per_day']} / ${c['max_auto_cost_per_day']:.0f}"),
    }
    return {"id": prop["id"], "title": prop["title"], "cost": round(cost, 2), "profit": round(profit, 2),
            "pass": all(ok for ok, _ in checks.values()), "checks": {k: {"ok": ok, "why": why} for k, (ok, why) in checks.items()},
            "worst_after_detail": notes}


def log(rec: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(json.dumps(rec) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auto", action="store_true", help="approve proposals that pass every check")
    a = ap.parse_args()
    acct = load()
    w, notes = worst_case(legs_of(acct))
    ev = expectancy(legs_of(acct))
    print(f"Portfolio: {len(acct['positions'])} positions | worst case if every question settles against you: {w:+.2f} "
          f"(floor {CRITERIA['min_portfolio_worst']:+.0f}) | expectancy at live mids: {('n/a' if ev is None else f'{ev:+.2f}')}")
    for n in notes:
        print("   " + n)
    pend = [p for p in acct["proposals"] if p["status"] == "pending"]
    if not pend:
        print("No pending proposals.")
    for prop in pend:
        r = assess(acct, prop)
        print(f"\n{r['id']} {r['title'][:80]}: {'PASS' if r['pass'] else 'HOLD for the user'}")
        for k, v in r["checks"].items():
            print(f"   [{'ok' if v['ok'] else 'NO'}] {k}: {v['why']}")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if r["pass"] and a.auto:
            try:
                paper.cmd_approve(SimpleNamespace(id=prop["id"]))
                log({"at": now, "action": "approved", "id": prop["id"], "cost": r["cost"], "profit": r["profit"], "checks": r["checks"]})
            except SystemExit as e:
                print(f"   approval did not fill: {e}")
                log({"at": now, "action": "fill_failed", "id": prop["id"], "note": str(e), "checks": r["checks"]})
            acct = load()
        elif a.auto:
            # log a hold once per proposal, and again only if the set of failing checks changes
            failing = sorted(k for k, v in r["checks"].items() if not v["ok"])
            prev = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
            last = next((d for d in reversed(prev) if d.get("id") == prop["id"]), None)
            if not (last and last.get("action") == "held" and last.get("failing") == failing):
                log({"at": now, "action": "held", "id": prop["id"], "failing": failing, "checks": r["checks"]})


if __name__ == "__main__":
    main()
