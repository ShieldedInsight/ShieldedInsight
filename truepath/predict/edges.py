"""Find the two edges the paper trader accepts, using public data only.

    python truepath/predict/edges.py              # print edges, write trader/predict/edges.json
    python truepath/predict/edges.py --propose    # also file a multi-leg paper proposal for each edge (never approves)

price_sum  In an event where exactly one listed outcome can win (Polymarket negRisk, Kalshi
           mutually_exclusive):
             buy every NO  when the YES bids add to more than $1: costs sum(NO asks), pays n-1
                           (or n if no listed outcome wins), so it is safe even if the list is incomplete.
             buy every YES when the YES asks add to less than $1: costs sum(YES asks), pays 1, but ONLY if
                           the list covers every result. Polymarket events that can gain outcomes later
                           (negRiskAugmented) are skipped, and Kalshi lists, which are often partial,
                           are logged as unverified and never proposed.
cross_venue  The same question on Polymarket and Kalshi (pairs in trader/predict/pairs.json, matched by
           hand): buy YES on one and NO on the other when that costs less than $1. Pays $1 for sure
           only if both venues settle the question the same way.

An edge counts when the guaranteed profit per $1 set, after estimated fees, is at least --min-edge.
Prices are the venues' best quotes; depth is checked again when a proposal is made and approved.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from scanner import GAMMA, KALSHI, f, get

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "trader" / "predict" / "edges.json"
PAIRS = ROOT / "trader" / "predict" / "pairs.json"
UNVERIFIED: list[dict] = []   # buy-every-YES gaps on lists that may not cover every result (not edges)


def kalshi_fee(p: float) -> float:          # per contract, before rounding up to the cent per order
    return 0.07 * p * (1 - p)


def pm_fee(p: float, m: dict) -> float:
    if not m.get("feesEnabled"):
        return 0.0
    fs = m.get("feeSchedule") or {}
    return float(fs.get("rate", 0)) * min(p, 1 - p) ** float(fs.get("exponent", 1))


# ══════════════════════════════════════════════════════════════════════════════
# PRICE-SUM EDGES
# ══════════════════════════════════════════════════════════════════════════════

def polymarket_events(n: int) -> list[dict]:
    out = []
    for offset in range(0, n, 100):
        page = get(f"{GAMMA}/events", {"limit": 100, "offset": offset, "active": "true", "closed": "false",
                                       "order": "volume24hr", "ascending": "false"})
        if not page:
            break
        for e in page:
            if not e.get("negRisk") or e.get("negRiskAugmented"):
                continue
            legs = []
            for m in e.get("markets") or []:
                if m.get("closed") or not m.get("active", True) or not m.get("acceptingOrders", True):
                    legs = None
                    break
                bid, ask = f(m.get("bestBid")), f(m.get("bestAsk"))
                if bid is None or ask is None:
                    legs = None
                    break
                legs.append({"venue": "polymarket", "market": m["conditionId"], "label": m.get("groupItemTitle") or m.get("question"),
                             "yes_bid": bid, "yes_ask": ask, "fee_yes": pm_fee(ask, m), "fee_no": pm_fee(1 - bid, m)})
            if legs and len(legs) >= 2:
                out.append({"venue": "polymarket", "event": e.get("title"), "id": e.get("slug"), "exhaustive": True,
                            "volume_24h": f(e.get("volume24hr")) or 0, "legs": legs})
    return out


def kalshi_events(pages: int) -> list[dict]:
    out, cursor = [], None
    for _ in range(pages):
        params = {"status": "open", "with_nested_markets": "true", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        page = get(f"{KALSHI}/events", params, tries=8)
        for e in page.get("events", []):
            if not e.get("mutually_exclusive"):
                continue
            legs = []
            for m in e.get("markets") or []:
                if m.get("status") not in ("active", "open"):
                    continue
                bid, ask = f(m.get("yes_bid_dollars")), f(m.get("yes_ask_dollars"))
                if not ask:
                    legs = None
                    break
                legs.append({"venue": "kalshi", "market": m["ticker"], "label": m.get("yes_sub_title") or m["ticker"],
                             "yes_bid": bid or 0.0, "yes_ask": ask, "fee_yes": kalshi_fee(ask), "fee_no": kalshi_fee(1 - (bid or 0.0))})
            if legs and len(legs) >= 2:
                out.append({"venue": "kalshi", "event": e.get("title"), "id": e.get("event_ticker"), "exhaustive": False,
                            "volume_24h": None, "legs": legs})
        cursor = page.get("cursor")
        if not cursor:
            break
        time.sleep(1.0)
    return out


def price_sum_edges(events: list[dict], min_edge: float) -> list[dict]:
    found = []
    for e in events:
        n = len(e["legs"])
        # buy every NO: NO ask = 1 - YES bid; pays n - 1 (n if no listed outcome wins)
        if all(l["yes_bid"] > 0 for l in e["legs"]):
            cost = sum(1 - l["yes_bid"] for l in e["legs"]) + sum(l["fee_no"] for l in e["legs"])
            edge = (n - 1) - cost
            if edge >= min_edge:
                found.append({"edge": "price_sum", "kind": "buy_all_no", "venue": e["venue"], "event": e["event"], "id": e["id"],
                              "profit_per_set": round(edge, 4), "cost_per_set": round(cost, 4), "payout_per_set": n - 1,
                              "assumption": "at most one listed outcome wins (the venue marks the event mutually exclusive)",
                              "legs": [{"venue": l["venue"], "market": l["market"], "label": l["label"], "side": "no",
                                        "price": round(1 - l["yes_bid"], 4)} for l in e["legs"]]})
        # buy every YES: pays 1 only if the listed outcomes cover every result. Kalshi lists are often
        # partial (a "next Pope" event with 7 names), so those gaps are logged as unverified, never proposed.
        cost = sum(l["yes_ask"] for l in e["legs"]) + sum(l["fee_yes"] for l in e["legs"])
        edge = 1 - cost
        if edge >= min_edge and not e["exhaustive"]:
            UNVERIFIED.append({"venue": e["venue"], "event": e["event"], "id": e["id"], "gap_per_set": round(edge, 4), "outcomes_listed": n})
        elif edge >= min_edge:
            found.append({"edge": "price_sum", "kind": "buy_all_yes", "venue": e["venue"], "event": e["event"], "id": e["id"],
                          "profit_per_set": round(edge, 4), "cost_per_set": round(cost, 4), "payout_per_set": 1,
                          "assumption": "exactly one listed outcome wins"
                          + ("" if e["exhaustive"] else " (NOT verified: Kalshi may not list every result; read the rules first)"),
                          "legs": [{"venue": l["venue"], "market": l["market"], "label": l["label"], "side": "yes",
                                    "price": round(l["yes_ask"], 4)} for l in e["legs"]]})
    return found


# ══════════════════════════════════════════════════════════════════════════════
# CROSS-VENUE EDGES
# ══════════════════════════════════════════════════════════════════════════════

def cross_venue_edges(min_edge: float) -> list[dict]:
    if not PAIRS.exists():
        return []
    found = []
    for pr in json.loads(PAIRS.read_text()).get("pairs", []):
        try:
            pm = get(f"{GAMMA}/markets", {"condition_ids": pr["polymarket"]})[0]
            km = get(f"{KALSHI}/markets/{pr['kalshi']}", tries=8)["market"]
        except Exception as ex:
            print(f"pair {pr['name']}: skipped ({ex})")
            continue
        if pm.get("closed") or km.get("status") not in ("active", "open"):
            continue
        pm_bid, pm_ask = f(pm.get("bestBid")), f(pm.get("bestAsk"))
        k_bid, k_ask = f(km.get("yes_bid_dollars")), f(km.get("yes_ask_dollars"))
        if None in (pm_bid, pm_ask, k_bid, k_ask):
            continue
        options = [
            ("polymarket", "yes", pm_ask, pm_fee(pm_ask, pm), "kalshi", "no", 1 - k_bid, kalshi_fee(1 - k_bid)),
            ("kalshi", "yes", k_ask, kalshi_fee(k_ask), "polymarket", "no", 1 - pm_bid, pm_fee(1 - pm_bid, pm)),
        ]
        for v1, s1, p1, f1, v2, s2, p2, f2 in options:
            if not p1 or not p2:
                continue
            cost = p1 + f1 + p2 + f2
            if 1 - cost >= min_edge:
                mk = {"polymarket": pr["polymarket"], "kalshi": pr["kalshi"]}
                found.append({"edge": "cross_venue", "kind": f"{s1}@{v1}+{s2}@{v2}", "venue": "both", "event": pr["name"], "id": pr["name"],
                              "profit_per_set": round(1 - cost, 4), "cost_per_set": round(cost, 4), "payout_per_set": 1,
                              "assumption": "both venues settle this question the same way: " + pr.get("note", "check both rulebooks"),
                              "legs": [{"venue": v1, "market": mk[v1], "label": pr["name"], "side": s1, "price": round(p1, 4)},
                                       {"venue": v2, "market": mk[v2], "label": pr["name"], "side": s2, "price": round(p2, 4)}]})
    return found


# ══════════════════════════════════════════════════════════════════════════════

def propose(edge: dict, budget: float) -> str:
    """File one multi-leg paper proposal sized to the budget. Never approves; skips an edge already pending."""
    from paper import load
    want = sorted((l["venue"], l["market"], l["side"]) for l in edge["legs"])
    for p in load()["proposals"]:
        if p.get("basket") and p["status"] == "pending" and sorted((l["venue"], l["market"], l["side"]) for l in p["legs"]) == want:
            return f"already pending as {p['id']}; not filed again"
    # 2% headroom: the fill walks the book and adds fees, so the best-quote cost runs a little low
    sets = max(1, math.floor(0.98 * budget / max(edge["cost_per_set"], 0.01)))
    legs = [{"venue": l["venue"], "market": l["market"], "side": l["side"], "limit": round(min(0.999, l["price"] + 0.005), 4)} for l in edge["legs"]]
    spec = {"kind": edge["kind"], "sets": sets, "payout_per_set": edge["payout_per_set"], "legs": legs,
            "verified": edge.get("verified", True), "source": edge.get("source", "edges.py")}
    evidence = (f"{edge['event']}: {edge['kind']} costs {edge['cost_per_set']:.4f} per set incl. est. fees, pays "
                f"{edge['payout_per_set']} -> +{edge['profit_per_set']:.4f} per set at the best quotes")
    cmd = [sys.executable, str(Path(__file__).with_name("paper.py")), "propose-basket", "--spec", json.dumps(spec),
           "--edge", edge["edge"], "--evidence", evidence, "--reason", f"Locked-in price gap if the assumption holds: {edge['assumption']}."]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-edge", type=float, default=0.005, help="guaranteed profit per $1 set after fees (0.005 = half a cent)")
    ap.add_argument("--pm-events", type=int, default=1000)
    ap.add_argument("--kalshi-pages", type=int, default=12)
    ap.add_argument("--propose", action="store_true")
    ap.add_argument("--budget", type=float, default=100.0, help="max paper dollars per proposal")
    a = ap.parse_args()

    events, errors = [], []
    for name, fn in (("polymarket", lambda: polymarket_events(a.pm_events)), ("kalshi", lambda: kalshi_events(a.kalshi_pages))):
        try:
            events += fn()
        except Exception as ex:
            errors.append(f"{name}: {ex}")
    edges = price_sum_edges(events, a.min_edge) + cross_venue_edges(a.min_edge)
    edges.sort(key=lambda e: -e["profit_per_set"])
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"checked": stamp, "events_checked": len(events), "min_edge": a.min_edge, "errors": errors, "edges": edges,
                               "unverified_not_edges": UNVERIFIED}, indent=2))
    print(f"{stamp}: checked {len(events)} mutually exclusive events + {len(json.loads(PAIRS.read_text())['pairs']) if PAIRS.exists() else 0} cross-venue pairs; "
          f"{len(edges)} edge(s) >= {a.min_edge:.3f} per set; {len(UNVERIFIED)} buy-every-YES gap(s) skipped because the "
          f"outcome list may be incomplete" + (f"; errors: {errors}" if errors else ""))
    for e in edges:
        print(f"  {e['edge']:11} {e['kind']:22} +{e['profit_per_set']:.4f}/set  {e['venue']:10} {e['event'][:70]}")
        if a.propose:
            print("    " + propose(e, a.budget).replace("\n", "\n    "))


if __name__ == "__main__":
    main()
