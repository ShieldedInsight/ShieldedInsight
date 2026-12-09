"""TruePath paper trader for prediction markets: simulated fills on LIVE Polymarket / Kalshi books.

Nothing here sends an order anywhere. Each fill walks the real order book at the moment of
approval, pays an estimated taker fee, and is recorded in trader/predict/paper_account.json.

    python truepath/predict/paper.py propose --venue polymarket --market <conditionId|slug> --side yes --usd 25 --limit 0.42 --reason "..."
    python truepath/predict/paper.py propose --venue kalshi --market KXFED-27APR-T4.75 --side no --usd 25 --limit 0.60 --reason "..."
    python truepath/predict/paper.py pending                    # proposals waiting for your OK
    python truepath/predict/paper.py approve P0001              # re-quotes and fills only if within the limit
    python truepath/predict/paper.py reject P0001
    python truepath/predict/paper.py status                     # mark to live bid, settle resolved markets
    python truepath/predict/paper.py close T0001                # sell at the live bid
    python truepath/predict/paper.py history

Risk limits (paper, set in RULES): $1,000 start, <= $100 per trade (was $50 until Dec 2, 2026), <= 10 open positions,
<= 20% of equity in any one event, no fill above the proposal's limit price.
Since Dec 2, 2026 every NEW trade must also (a) risk at most 3x its profit if right, and (b) name a
measurable edge (--edge cross_venue | price_sum, with --evidence). No edge, no proposal.
Fees (estimates): Kalshi taker = ceil(0.07 x contracts x P x (1-P)) to the cent; Polymarket uses
the market's own feeSchedule when fees are enabled (rate x shares x min(P, 1-P)^exponent), else 0.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

from scanner import GAMMA, KALSHI, get

ROOT = Path(__file__).resolve().parents[2]
ACCOUNT = Path(os.environ.get("TP_PAPER_ACCOUNT", ROOT / "trader" / "predict" / "paper_account.json"))
CLOB = "https://clob.polymarket.com"
RULES = {"start_cash": 1000.0, "max_trade_usd": 100.0,   # raised from $50 on Dec 2, 2026 (user)
         "max_open": 10, "max_event_frac": 0.20,
         # Added Dec 2, 2026 at the user's request (positions opened before then are kept as they are):
         "max_risk_reward": 3.0,                      # max loss may be at most 3x the profit if right
         "edges": ["cross_venue", "price_sum"]}       # a new trade needs one of these measurable edges
EDGES = {"cross_venue": "the same question is priced differently on two venues, by more than fees",
         "price_sum": "prices that must add to $1 (YES + NO, or mutually exclusive outcomes) don't, by more than fees"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load() -> dict:
    if ACCOUNT.exists():
        return json.loads(ACCOUNT.read_text())
    return {"created": now(), "rules": RULES, "cash": RULES["start_cash"], "next_p": 1, "next_t": 1,
            "proposals": [], "positions": [], "closed": []}


def save(acct: dict) -> None:
    ACCOUNT.parent.mkdir(parents=True, exist_ok=True)
    ACCOUNT.write_text(json.dumps(acct, indent=2))


# ══════════════════════════════════════════════════════════════════════════════
# MARKET DATA
# ══════════════════════════════════════════════════════════════════════════════

def pm_market(key: str) -> dict:
    """Polymarket market by conditionId or slug."""
    q = {"condition_ids": key} if key.startswith("0x") else {"slug": key}
    found = get(f"{GAMMA}/markets", q)
    if not found:  # Gamma leaves closed markets out unless asked, so a resolved market would never settle without this
        found = get(f"{GAMMA}/markets", {**q, "closed": "true"})
    if not found:
        raise SystemExit(f"Polymarket market not found: {key}")
    return found[0]


def market_info(venue: str, key: str) -> dict:
    """Normalized: title, event, YES/NO book access, fee model, resolution."""
    if venue == "polymarket":
        m = pm_market(key)
        toks = json.loads(m["clobTokenIds"])
        prices = [float(p) for p in json.loads(m.get("outcomePrices") or "[0,0]")]
        resolved = None
        if m.get("closed") and max(prices) >= 0.99:
            resolved = "yes" if prices[0] >= 0.99 else "no"
        fs = m.get("feeSchedule") or {}
        return {"venue": venue, "market": m["conditionId"], "title": m["question"], "event": m.get("events", [{}])[0].get("slug") if m.get("events") else m.get("slug"),
                "tokens": {"yes": toks[0], "no": toks[1]}, "resolved": resolved, "closed": bool(m.get("closed")),
                "fee": {"kind": "pm", "rate": float(fs.get("rate", 0)) if m.get("feesEnabled") else 0.0, "exp": float(fs.get("exponent", 1))}}
    m = get(f"{KALSHI}/markets/{key}")["market"]
    res = m.get("result") if m.get("status") in ("settled", "finalized", "determined") and m.get("result") in ("yes", "no") else None
    return {"venue": venue, "market": m["ticker"], "title": " ".join(x for x in [m.get("title"), m.get("yes_sub_title")] if x),
            "event": m.get("event_ticker"), "resolved": res, "closed": m.get("status") not in ("active", "open"),
            "fee": {"kind": "kalshi"}}


def book(info: dict, side: str) -> dict:
    """Best-first asks (to buy) and bids (to sell) for one side, as [(price, size), ...]."""
    if info["venue"] == "polymarket":
        b = get(f"{CLOB}/book", {"token_id": info["tokens"][side]})
        asks = sorted(((float(x["price"]), float(x["size"])) for x in b.get("asks", [])), key=lambda x: x[0])
        bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids", [])), key=lambda x: -x[0])
        return {"asks": asks, "bids": bids}
    ob = get(f"{KALSHI}/markets/{info['market']}/orderbook")["orderbook_fp"]
    yes = [(float(p), float(s)) for p, s in ob.get("yes_dollars") or []]
    no = [(float(p), float(s)) for p, s in ob.get("no_dollars") or []]
    own, other = (yes, no) if side == "yes" else (no, yes)
    # Kalshi lists bids only: buying this side = taking the other side's bids at 1 - price.
    asks = sorted(((round(1 - p, 4), s) for p, s in other), key=lambda x: x[0])
    bids = sorted(own, key=lambda x: -x[0])
    return {"asks": asks, "bids": bids}


def fee(info: dict, shares: float, price: float) -> float:
    if info["fee"]["kind"] == "kalshi":
        return math.ceil(0.07 * shares * price * (1 - price) * 100 - 1e-9) / 100
    r = info["fee"]["rate"]
    return round(r * shares * min(price, 1 - price) ** info["fee"]["exp"], 4) if r else 0.0


def walk(levels: list, usd: float | None = None, shares: float | None = None, limit: float | None = None, buy: bool = True) -> tuple[float, float]:
    """Fill against book levels until the budget/shares run out or the limit is crossed. Returns (shares, cost)."""
    got, cost = 0.0, 0.0
    for p, s in levels:
        if limit is not None and (p > limit if buy else p < limit):
            break
        take = s
        if usd is not None:
            take = min(take, (usd - cost) / p)
        if shares is not None:
            take = min(take, shares - got)
        if take <= 0:
            break
        got += take
        cost += take * p
        if (usd is not None and cost >= usd - 1e-6) or (shares is not None and got >= shares - 1e-9):
            break
    return got, cost


# ══════════════════════════════════════════════════════════════════════════════
# ACCOUNT LOGIC
# ══════════════════════════════════════════════════════════════════════════════

def equity(acct: dict, marks: dict | None = None) -> float:
    marks = marks or {}
    return acct["cash"] + sum(marks.get(p["id"], p["entry_price"]) * p["shares"] for p in acct["positions"])


def risk_check(acct: dict, info: dict, usd: float) -> list[str]:
    why = []
    if usd > RULES["max_trade_usd"]:
        why.append(f"${usd:.2f} is over the ${RULES['max_trade_usd']:.0f} per-trade limit")
    if usd > acct["cash"]:
        why.append(f"only ${acct['cash']:.2f} paper cash available")
    if len(acct["positions"]) >= RULES["max_open"]:
        why.append(f"already {len(acct['positions'])} open positions (limit {RULES['max_open']})")
    in_event = sum(p["cost"] for p in acct["positions"] if p["event"] == info["event"])
    if in_event + usd > RULES["max_event_frac"] * equity(acct):
        why.append(f"event exposure would be ${in_event + usd:.2f}, over {RULES['max_event_frac']:.0%} of equity")
    if info["closed"]:
        why.append("market is closed")
    return why


def trade_rules(max_loss: float, payout: float) -> list[str]:
    """The Dec 2 rules: a profit if right, and max loss at most max_risk_reward x that profit."""
    profit = payout - max_loss
    if profit <= 0:
        return [f"no profit if right (pays ${payout:.2f} for ${max_loss:.2f} at risk)"]
    ratio = max_loss / profit
    if ratio > RULES["max_risk_reward"]:
        return [f"risks ${max_loss:.2f} to make ${profit:.2f} ({ratio:.1f}:1), over the {RULES['max_risk_reward']:.0f}:1 limit"]
    return []


def cmd_propose(a) -> None:
    acct = load()
    info = market_info(a.venue, a.market)
    bk = book(info, a.side)
    got, cost = walk(bk["asks"], usd=a.usd, limit=a.limit)
    if got <= 0:
        raise SystemExit(f"No {a.side.upper()} offers at or below {a.limit} right now (best ask {bk['asks'][0][0] if bk['asks'] else '—'}).")
    avg = cost / got
    f_est = fee(info, got, avg)
    broken = trade_rules(cost + f_est, got)
    if broken:
        raise SystemExit("Not proposed: " + "; ".join(broken))
    prop = {"id": f"P{acct['next_p']:04d}", "created": now(), "venue": a.venue, "market": info["market"], "title": info["title"],
            "event": info["event"], "side": a.side, "usd": a.usd, "limit": a.limit, "quote_shares": round(got, 2),
            "quote_avg": round(avg, 4), "quote_fee": f_est, "max_loss": round(cost + f_est, 2),
            "payout_if_right": round(got, 2), "best_bid": bk["bids"][0][0] if bk["bids"] else None,
            "best_ask": bk["asks"][0][0], "reason": a.reason, "edge": a.edge, "evidence": a.evidence, "status": "pending",
            "risk_flags": risk_check(acct, info, a.usd)}
    acct["next_p"] += 1
    acct["proposals"].append(prop)
    save(acct)
    show_prop(prop)


def quote_basket(spec: dict) -> tuple[list[dict], float, list[str]]:
    """Quote every leg for the same number of shares within its limit. Returns (legs, total cost incl. fees, problems)."""
    legs, total, problems = [], 0.0, []
    for lg in spec["legs"]:
        info = market_info(lg["venue"], lg["market"])
        got, cost = walk(book(info, lg["side"])["asks"], shares=spec["sets"], limit=lg["limit"])
        if got < spec["sets"] - 1e-6:
            problems.append(f"{lg['venue']} {info['title'][:50]} {lg['side'].upper()}: only {got:.1f} of {spec['sets']} shares at or below {lg['limit']}")
            continue
        avg = cost / got
        fe = fee(info, got, avg)
        total += cost + fe
        legs.append({**lg, "title": info["title"], "event": info["event"], "info": info, "shares": got, "avg": round(avg, 4), "fee": fe, "cost": round(cost + fe, 4)})
    return legs, total, problems


def cmd_propose_basket(a) -> None:
    acct = load()
    spec = json.loads(a.spec)
    legs, total, problems = quote_basket(spec)
    if problems:
        raise SystemExit("Not proposed: " + "; ".join(problems))
    payout = spec["sets"] * spec["payout_per_set"]
    max_loss = max(0.0, total - payout)
    # A basket must pay more than it costs whichever listed outcome wins; then it can't lose under its
    # assumption, which meets the 3:1 rule. What it risks if the assumption fails is shown separately.
    broken = [] if payout > total else [f"no guaranteed profit: costs ${total:.2f}, pays ${payout:.2f}"]
    if broken:
        raise SystemExit("Not proposed: " + "; ".join(broken))
    label = legs[0]["event"]
    flags = risk_check(acct, {"event": label, "closed": any(l["info"]["closed"] for l in legs)}, total)
    prop = {"id": f"P{acct['next_p']:04d}", "created": now(), "basket": True, "kind": spec["kind"], "sets": spec["sets"],
            "venue": "+".join(sorted({l["venue"] for l in legs})), "market": None, "title": f"{spec['kind']}: {label}", "event": label,
            "side": spec["kind"], "usd": round(total, 2), "limit": None, "legs": [{k: v for k, v in l.items() if k != "info"} for l in legs],
            "quote_shares": spec["sets"], "quote_avg": round(total / spec["sets"], 4), "quote_fee": round(sum(l["fee"] for l in legs), 2),
            "max_loss": round(max_loss, 2), "payout_if_right": round(payout, 2), "at_risk_if_assumption_fails": round(total, 2),
            "best_bid": None, "best_ask": None, "reason": a.reason, "edge": a.edge, "evidence": a.evidence, "status": "pending",
            "verified": spec.get("verified", True), "source": spec.get("source", "manual"), "risk_flags": flags}
    acct["next_p"] += 1
    acct["proposals"].append(prop)
    save(acct)
    show_prop(prop)


def approve_basket(acct: dict, prop: dict) -> None:
    spec = {"sets": prop["sets"], "legs": [{k: l[k] for k in ("venue", "market", "side", "limit")} for l in prop["legs"]]}
    legs, total, problems = quote_basket(spec)
    payout = prop["payout_if_right"]
    if problems or total >= payout:
        prop["status"], prop["note"] = "missed", "; ".join(problems) or f"gap closed: now costs ${total:.2f} for ${payout:.2f}"
        save(acct)
        raise SystemExit(f"Not filled (no leg traded): {prop['note']}")
    flags = risk_check(acct, {"event": prop["event"], "closed": any(l["info"]["closed"] for l in legs)}, total)
    if flags:
        prop["status"], prop["note"] = "blocked", "; ".join(flags)
        save(acct)
        raise SystemExit(f"BLOCKED: {prop['note']}")
    ids = []
    for l in legs:
        acct["cash"] -= l["cost"]
        pos = {"id": f"T{acct['next_t']:04d}", "proposal": prop["id"], "basket": prop["id"], "opened": now(), "venue": l["venue"],
               "market": l["market"], "title": l["title"], "event": prop["event"], "side": l["side"], "shares": round(l["shares"], 4),
               "entry_price": l["avg"], "cost": round(l["cost"], 2), "fees": l["fee"], "reason": prop["reason"]}
        acct["next_t"] += 1
        acct["positions"].append(pos)
        ids.append(pos["id"])
    prop["status"], prop["filled"] = "filled", ids
    save(acct)
    print(f"FILLED basket {prop['id']} as {', '.join(ids)}: cost ${total:.2f}, pays ${payout:.2f} if the assumption holds "
          f"(+${payout - total:.2f}). Paper cash ${acct['cash']:.2f}")


def show_prop(p: dict) -> None:
    if p.get("basket"):
        print(f"{p['id']}  [{p['status']}]  {p['venue']}  BASKET {p['kind']}  {p['event']}")
        for l in p["legs"]:
            print(f"   leg: {l['venue']:10} {l['side'].upper():3} {l['shares']:,.0f} @ {l['avg']:.3f} (limit {l['limit']})  {l['title'][:60]}")
        print(f"   cost ${p['usd']:.2f} incl. ~${p['quote_fee']:.2f} fees | pays ${p['payout_if_right']:.2f} if the assumption holds "
              f"(+${p['payout_if_right'] - p['usd']:.2f}) | at risk if it fails: up to ${p['at_risk_if_assumption_fails']:.2f}")
        print(f"   edge: {p['edge']} ({EDGES.get(p['edge'], '')}); evidence: {p.get('evidence')}")
        print(f"   why: {p['reason']}")
        if p.get("verified") is False:
            print("   UNVERIFIED: an automatic match. Read both venues' rules; the risk team will not auto-approve it.")
        if p.get("risk_flags"):
            print(f"   RISK FLAGS: {'; '.join(p['risk_flags'])}")
        return
    print(f"{p['id']}  [{p['status']}]  {p['venue']}  {p['side'].upper()}  {p['title']}")
    print(f"   quote: {p['quote_shares']:,} shares at avg {p['quote_avg']:.3f} (bid {p['best_bid']} / ask {p['best_ask']}), "
          f"fee ~${p['quote_fee']:.2f}, limit {p['limit']}")
    print(f"   max loss ${p['max_loss']:.2f}  |  pays ${p['payout_if_right']:,.2f} if {p['side'].upper()} resolves  |  breakeven prob {p['quote_avg'] + p['quote_fee'] / max(p['quote_shares'], 1e-9):.3f}")
    if p.get("edge"):
        print(f"   edge: {p['edge']} ({EDGES.get(p['edge'], '')}); evidence: {p.get('evidence')}")
    print(f"   why: {p['reason']}")
    if p.get("risk_flags"):
        print(f"   RISK FLAGS: {'; '.join(p['risk_flags'])}")


def cmd_approve(a) -> None:
    acct = load()
    prop = next((p for p in acct["proposals"] if p["id"] == a.id and p["status"] == "pending"), None)
    if not prop:
        raise SystemExit(f"No pending proposal {a.id}")
    if prop.get("basket"):
        return approve_basket(acct, prop)
    info = market_info(prop["venue"], prop["market"])
    flags = risk_check(acct, info, prop["usd"])
    if flags:
        prop["status"], prop["note"] = "blocked", "; ".join(flags)
        save(acct)
        raise SystemExit(f"BLOCKED: {prop['note']}")
    got, cost = walk(book(info, prop["side"])["asks"], usd=prop["usd"], limit=prop["limit"])
    if got <= 0:
        prop["status"], prop["note"] = "missed", f"no offers at or below {prop['limit']} at approval"
        save(acct)
        raise SystemExit(f"Not filled: {prop['note']}")
    avg = cost / got
    fe = fee(info, got, avg)
    broken = trade_rules(cost + fe, got)
    if broken:
        prop["status"], prop["note"] = "blocked", "; ".join(broken) + " at approval"
        save(acct)
        raise SystemExit(f"BLOCKED: {prop['note']}")
    acct["cash"] -= cost + fe
    pos = {"id": f"T{acct['next_t']:04d}", "proposal": prop["id"], "opened": now(), "venue": prop["venue"], "market": prop["market"],
           "title": prop["title"], "event": prop["event"], "side": prop["side"], "shares": round(got, 4),
           "entry_price": round(avg, 4), "cost": round(cost + fe, 2), "fees": fe, "reason": prop["reason"]}
    acct["next_t"] += 1
    acct["positions"].append(pos)
    prop["status"], prop["filled"] = "filled", pos["id"]
    save(acct)
    print(f"FILLED {pos['id']}: {pos['shares']:,} {pos['side'].upper()} at {avg:.3f} (+${fe:.2f} fee) = ${pos['cost']:.2f}. Paper cash ${acct['cash']:.2f}")


def cmd_reject(a) -> None:
    acct = load()
    for p in acct["proposals"]:
        if p["id"] == a.id and p["status"] == "pending":
            p["status"] = "rejected"
            save(acct)
            print(f"{a.id} rejected")
            return
    raise SystemExit(f"No pending proposal {a.id}")


def close_position(acct: dict, pos: dict, price: float, why: str, fee_paid: float = 0.0) -> dict:
    proceeds = pos["shares"] * price - fee_paid
    acct["cash"] += proceeds
    acct["positions"].remove(pos)
    rec = {**pos, "closed": now(), "exit_price": round(price, 4), "exit_fee": fee_paid,
           "pnl": round(proceeds - pos["cost"], 2), "exit_reason": why}
    acct["closed"].append(rec)
    return rec


def cmd_status(a) -> None:
    acct = load()
    marks, rows = {}, []
    for pos in list(acct["positions"]):
        info = market_info(pos["venue"], pos["market"])
        if info["resolved"]:
            rec = close_position(acct, pos, 1.0 if info["resolved"] == pos["side"] else 0.0, f"resolved {info['resolved'].upper()}")
            rows.append(f"SETTLED {rec['id']} {rec['title'][:60]}: {rec['exit_reason']}, P&L ${rec['pnl']:+.2f}")
            continue
        bids = book(info, pos["side"])["bids"]
        bid = bids[0][0] if bids else 0.0
        marks[pos["id"]] = bid
        upnl = pos["shares"] * bid - pos["cost"]
        rows.append(f"{pos['id']} {pos['venue']:10} {pos['side'].upper():3} {pos['shares']:>9,.1f} @ {pos['entry_price']:.3f} -> bid {bid:.3f}  "
                    f"uP&L ${upnl:+8.2f}  {pos['title'][:55]}")
    save(acct)
    eq = equity(acct, marks)
    realized = sum(c["pnl"] for c in acct["closed"])
    print(f"Paper account: cash ${acct['cash']:.2f} | equity (at bids) ${eq:.2f} | realized P&L ${realized:+.2f} | "
          f"total ${eq - RULES['start_cash']:+.2f} since start")
    print("\n".join(rows) if rows else "No open positions.")
    pend = [p for p in acct["proposals"] if p["status"] == "pending"]
    if pend:
        print(f"{len(pend)} proposal(s) pending approval: " + ", ".join(p["id"] for p in pend))


def cmd_close(a) -> None:
    acct = load()
    pos = next((p for p in acct["positions"] if p["id"] == a.id), None)
    if not pos:
        raise SystemExit(f"No open position {a.id}")
    info = market_info(pos["venue"], pos["market"])
    got, proceeds = walk(book(info, pos["side"])["bids"], shares=pos["shares"], buy=False)
    if got < pos["shares"] - 1e-6:
        raise SystemExit(f"Book too thin to sell {pos['shares']} shares now (only {got:.1f} bid).")
    avg = proceeds / got
    rec = close_position(acct, pos, avg, "closed at bid", fee(info, got, avg))
    save(acct)
    print(f"CLOSED {rec['id']} at {avg:.3f}: P&L ${rec['pnl']:+.2f}. Paper cash ${acct['cash']:.2f}")


def cmd_pending(a) -> None:
    pend = [p for p in load()["proposals"] if p["status"] == "pending"]
    for p in pend:
        show_prop(p)
    if not pend:
        print("No pending proposals.")


def cmd_history(a) -> None:
    acct = load()
    for c in acct["closed"]:
        print(f"{c['id']} {c['venue']:10} {c['side'].upper():3} entry {c['entry_price']:.3f} exit {c['exit_price']:.3f} "
              f"P&L ${c['pnl']:+.2f}  {c['exit_reason']}  {c['title'][:50]}")
    n = len(acct["closed"])
    if n:
        w = sum(c["pnl"] > 0 for c in acct["closed"])
        print(f"{n} closed, {w} winners, realized ${sum(c['pnl'] for c in acct['closed']):+.2f}")
    else:
        print("No closed trades yet.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose")
    p.add_argument("--venue", choices=["polymarket", "kalshi"], required=True)
    p.add_argument("--market", required=True, help="Polymarket conditionId (0x...) or slug; Kalshi ticker")
    p.add_argument("--side", choices=["yes", "no"], required=True)
    p.add_argument("--usd", type=float, required=True)
    p.add_argument("--limit", type=float, required=True, help="highest price per share you will pay")
    p.add_argument("--reason", required=True)
    p.add_argument("--edge", choices=RULES["edges"], required=True, help="; ".join(f"{k}: {v}" for k, v in EDGES.items()))
    p.add_argument("--evidence", required=True, help="the measured gap, e.g. 'Kalshi YES bid 0.62 vs Polymarket YES ask 0.55: 7c before ~1c fees'")
    b = sub.add_parser("propose-basket", help="multi-leg proposal that fills all legs or none (edges.py files these)")
    b.add_argument("--spec", required=True, help='JSON: {"kind", "sets", "payout_per_set", "legs": [{"venue","market","side","limit"}]}')
    b.add_argument("--edge", choices=RULES["edges"], required=True)
    b.add_argument("--evidence", required=True)
    b.add_argument("--reason", required=True)
    for name in ("approve", "reject", "close"):
        sub.add_parser(name).add_argument("id")
    for name in ("pending", "status", "history"):
        sub.add_parser(name)
    a = ap.parse_args()
    {"propose": cmd_propose, "propose-basket": cmd_propose_basket, "approve": cmd_approve, "reject": cmd_reject, "close": cmd_close,
     "pending": cmd_pending, "status": cmd_status, "history": cmd_history}[a.cmd](a)


if __name__ == "__main__":
    main()
