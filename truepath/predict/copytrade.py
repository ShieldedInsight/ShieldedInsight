"""Copy-trade paper book: mirror one Polymarket leader's new trades on simulated money.

    python truepath/predict/copytrade.py start --user 0x... --name "..." [--stake 20]   # create the book (no backfill)
    python truepath/predict/copytrade.py run                                         # settle, copy new trades, mark
    python truepath/predict/copytrade.py status [--json]

Separate from the main paper account (trader/predict/paper_account.json, whose rules and pause are untouched):
this book lives in trader/predict/copy_account.json with its own $1,000. Nothing is sent to any venue.

Each run:
  1. settles positions whose market resolved, and sells ours at the live bid when the leader sold that outcome;
  2. reads the leader's trades since the last run (public data-api.polymarket.com/v2/trades);
  3. for each outcome the leader BOUGHT that we don't hold yet: buy $stake of the same outcome at the live ask,
     walking the real book, up to CHASE (10c) above the leader's own price. Past that, the trade is taken anyway
     only if it grades A+: at least 2 of these 3 (user, Dec 9, 2026):
       conviction  the leader holds >= $5,000 of this outcome (or this fill alone is >= $5,000)
       payoff      at our price, risk <= 2x reward (0.03 <= ask <= 0.667)
       news        X (x.com) posts back the move: >= 5 recent posts on the market's subject since 2 hours before the
                   leader's fill, and for a named outcome (a team, a player, Over/Under) >= 3 of them name it.
                   Needs an X API key saved for api.x.com; without one this check fails, so A+ then needs the other two.
     Grades: A+ = 2 or 3 of 3, B = 1, C = 0. Record, crowd, liquidity and freshness are still measured and logged
     as context, but no longer decide the grade.
  4. marks open positions at the live bid.
Limits: $stake per copy (default $20, never over $100), <= 40 open copies, leader fill >= $100, price 0.03-0.97
(an A+ override still never pays above 0.97).
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import whales
from paper import book, fee, market_info, now, walk

ROOT = Path(__file__).resolve().parents[2]
BOOK = ROOT / "trader" / "predict" / "copy_account.json"
RULES = {"start_cash": 1000.0, "stake": 20.0, "max_stake": 100.0, "max_open": 40,
         "chase": 0.10,              # was 0.02 until Dec 9, 2026 (user)
         "aplus_override": True,     # past the chase limit, an A+ grade still takes the trade (user, Dec 9)
         "aplus_rule": "2 of 3: conviction, payoff <= 2R, X news",  # redefined by the user, Dec 9, 2026
         "min_leader_usd": 100.0, "min_price": 0.03, "max_price": 0.97}


def load() -> dict:
    if not BOOK.exists():
        raise SystemExit("No copy book yet: run `copytrade.py start --user 0x... --name ...` first.")
    b = json.loads(BOOK.read_text())
    for k in ("chase", "aplus_override", "aplus_rule"):  # rule changes made in code reach the saved book (stake stays as started)
        if b["rules"].get(k) != RULES[k]:
            log(b, "rules", f"rule {k}: {b['rules'].get(k)} -> {RULES[k]}")
            b["rules"][k] = RULES[k]
    return b


def save(b: dict) -> None:
    BOOK.parent.mkdir(parents=True, exist_ok=True)
    BOOK.write_text(json.dumps(b, indent=1))


def log(b: dict, kind: str, text: str, **extra) -> None:
    b["log"].append({"at": now(), "kind": kind, "text": text, **extra})
    b["log"] = b["log"][-400:]


def close(b: dict, pos: dict, price: float, why: str, fee_paid: float = 0.0) -> dict:
    proceeds = pos["shares"] * price - fee_paid
    b["cash"] += proceeds
    b["positions"].remove(pos)
    rec = {**pos, "closed": now(), "exit_price": round(price, 4), "exit_fee": fee_paid,
           "pnl": round(proceeds - pos["cost"], 2), "exit_reason": why}
    b["closed"].append(rec)
    log(b, "closed", f"{rec['id']} {why}: P&L ${rec['pnl']:+.2f} - {rec['title'][:70]}", ref=rec["id"], pnl=rec["pnl"])
    return rec


def sell_at_bid(b: dict, pos: dict, why: str) -> None:
    info = market_info("polymarket", pos["market"])
    got, proceeds = walk(book(info, pos["side"])["bids"], shares=pos["shares"], buy=False)
    if got < pos["shares"] - 1e-6 or got <= 0:
        log(b, "skip", f"{pos['id']} leader sold but our bid side is too thin to exit; holding", ref=pos["id"])
        return
    avg = proceeds / got
    close(b, pos, avg, why, fee(info, got, avg))


def cmd_start(a) -> None:
    if BOOK.exists() and not a.force:
        raise SystemExit(f"{BOOK} exists; pass --force to start over.")
    stake = min(a.stake, RULES["max_stake"])
    b = {"created": now(), "leader": {"user": a.user.lower(), "name": a.name, "why": a.why},
         "rules": {**RULES, "stake": stake}, "cash": RULES["start_cash"], "next_c": 1,
         "last_seen_ts": int(time.time()), "positions": [], "closed": [], "log": []}
    log(b, "start", f"Copy book started: following {a.name} with ${stake:.0f} per copy. Only trades from now on are copied.")
    save(b)
    print(f"Copy book created at {BOOK}. Following {a.name} ({a.user}).")


def settle_and_mirror_exits(b: dict, leader_sells: set[str]) -> None:
    for pos in list(b["positions"]):
        try:
            info = market_info("polymarket", pos["market"])
        except SystemExit:
            continue
        if info["resolved"]:
            close(b, pos, 1.0 if info["resolved"] == pos["side"] else 0.0, f"resolved {pos['outcome']} {'won' if info['resolved'] == pos['side'] else 'lost'}")
        elif pos["token"] in leader_sells:
            sell_at_bid(b, pos, "leader sold; sold at bid")


class Context:
    """Leader/whale data fetched lazily, at most once per run, only when a trade is past the chase limit."""

    def __init__(self, leader: str):
        self.leader = leader
        self._open = self._record = self._crowd = None

    def leader_open(self) -> dict[str, float]:
        if self._open is None:
            self._open = {p["token_id"]: float(p.get("current_value") or 0) for p in whales.open_positions(self.leader)}
        return self._open

    def record(self) -> dict[str, list[int]]:
        if self._record is None:
            self._record = {}
            for r in whales.closed_since(self.leader, int(time.time()) - 30 * 86400, max_rows=10000):
                k = kind_of(r.get("slug") or r.get("event_slug") or "")
                w = self._record.setdefault(k, [0, 0])
                w[0] += float(r.get("realized_pnl") or 0) > 0
                w[1] += 1
        return self._record

    def crowd(self) -> dict[str, float]:
        """token_id -> largest holding among this month's top-10 traders other than the leader."""
        if self._crowd is None:
            self._crowd = {}
            for r in whales.leaders("MONTH", 10):
                if r["user_id"].lower() == self.leader:
                    continue
                for p in whales.open_positions(r["user_id"], max_rows=1000):
                    v = float(p.get("current_value") or 0)
                    self._crowd[p["token_id"]] = max(v, self._crowd.get(p["token_id"], 0))
        return self._crowd


def kind_of(slug: str) -> str:
    """Market family from its slug: 'nba-bos-atl-...' -> 'nba', 'will-bitcoin-...' -> 'will'."""
    return (slug.split("-") or [""])[0].lower()


X_SEARCH = "https://api.x.com/2/tweets/search/recent"
STOP = {"will", "the", "a", "an", "of", "in", "on", "by", "be", "to", "vs", "vs.", "and", "or", "for", "at", "win", "after",
        "before", "end", "next", "than", "more", "less", "o/u", "spread", "yes", "no", "who", "what", "is", "does", "do"}


def x_terms(title: str) -> list[str]:
    words = [w.strip("?:,.()'\"") for w in title.replace("/", " ").split()]
    keep = [w for w in words if w and w.lower() not in STOP and not w.replace(".", "").isdigit() and len(w) > 2
            and not w.startswith("$")
            and not (len(w) == 10 and w[4] == "-")]
    return keep[:4]


def x_news(t: dict) -> tuple[bool, str]:
    """Recent X posts on the market's subject since 2h before the leader's fill (X API v2 recent search)."""
    import urllib.error
    import urllib.parse
    import urllib.request
    terms = x_terms(t.get("title", ""))
    if not terms:
        return False, "X news: no search terms in the title"
    start = datetime.fromtimestamp(max(t["timestamp"] - 7200, time.time() - 6 * 86400), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = " ".join(terms) + " -is:retweet lang:en"
    url = f"{X_SEARCH}?{urllib.parse.urlencode({'query': q, 'start_time': start, 'max_results': 50, 'tweet.fields': 'created_at'})}"
    # The environment's network proxy puts the saved X key in this header; the value here is a placeholder.
    req = urllib.request.Request(url, headers={"Authorization": "Bearer placeholder", "User-Agent": "truepath-copytrade"})
    try:
        posts = json.load(urllib.request.urlopen(req, timeout=20)).get("data") or []
    except urllib.error.HTTPError as e:
        return False, f"X news unavailable (HTTP {e.code}{': no X API key saved' if e.code in (401, 403) else ''})"
    except Exception as e:
        return False, f"X news unavailable ({type(e).__name__})"
    out = (t.get("outcome") or "").strip()
    named = out.lower() not in ("yes", "no", "")
    hits = sum(out.lower() in p.get("text", "").lower() for p in posts) if named else len(posts)
    ok = len(posts) >= 5 and (hits >= 3 if named else True)
    return ok, f"{len(posts)} X posts on '{' '.join(terms)}'" + (f", {hits} name {out}" if named else "")


def grade(t: dict, levels_asks: list, levels_bids: list, stake: float, ctx: Context) -> tuple[str, dict]:
    """A+ = at least 2 of 3 core checks (conviction, payoff <= 2R, X news). The rest is context for the log."""
    ask = levels_asks[0][0] if levels_asks else 1.0
    bid = levels_bids[0][0] if levels_bids else 0.0
    notional = float(t["size"]) * float(t["price"])
    held = ctx.leader_open().get(t["token_id"], 0.0)
    w, n = ctx.record().get(kind_of(t.get("slug") or t.get("event_slug") or ""), [0, 0])
    got, cost = walk(levels_asks, usd=stake, limit=ask + 0.01)
    age_min = (time.time() - t["timestamp"]) / 60
    core = {"conviction": (held >= 5000 or notional >= 5000, f"leader holds ${held:,.0f}, fill ${notional:,.0f}"),
            "payoff": (0.03 <= ask <= 2 / 3, f"ask {ask:.3f}: risk {ask / (1 - ask):.2f}R" if levels_asks and ask < 1 else "no sellers"),
            "news": x_news(t)}
    context = {"record": (n >= 20 and w / n >= 0.65, f"{w}/{n} won in '{kind_of(t.get('slug') or '')}' markets" if n else "no recent record here"),
               "liquidity": (ask - bid <= 0.03 and cost >= stake * 0.99, f"spread {ask - bid:.3f}, ${cost:.0f} fillable within 1c"),
               "fresh": (age_min < 60, f"leader filled {age_min:.0f} min ago")}
    k = sum(ok for ok, _ in core.values())
    return ("A+" if k >= 2 else "B" if k == 1 else "C"), {**core, **{f"ctx {k2}": v for k2, v in context.items()}}


def copy_new(b: dict, fills: list[dict]) -> int:
    r = b["rules"]
    held = {p["token"] for p in b["positions"]}
    done, n = set(), 0
    ctx = Context(b["leader"]["user"])
    for t in sorted(fills, key=lambda x: x["timestamp"]):
        if t["side"] != "BUY" or t["token_id"] in held or t["token_id"] in done:
            continue
        done.add(t["token_id"])
        lead_px, notional = float(t["price"]), float(t["size"]) * float(t["price"])
        title = t.get("title", "")
        why = None
        if notional < r["min_leader_usd"]:
            why = f"leader fill only ${notional:,.0f}"
        elif not r["min_price"] <= lead_px <= r["max_price"]:
            why = f"leader price {lead_px:.3f} outside {r['min_price']}-{r['max_price']}"
        elif len(b["positions"]) >= r["max_open"]:
            why = f"{r['max_open']} copies already open"
        elif b["cash"] < r["stake"]:
            why = f"only ${b['cash']:.2f} cash"
        if why:
            log(b, "skip", f"skipped {t.get('outcome')} @ {lead_px:.3f} ({why}) - {title[:70]}")
            continue
        try:
            info = market_info("polymarket", t["condition_id"])
        except SystemExit:
            log(b, "skip", f"skipped: market not found - {title[:70]}")
            continue
        side = "yes" if int(t.get("outcome_index", 0)) == 0 else "no"
        if info["tokens"][side] != t["token_id"] or info["closed"]:
            log(b, "skip", f"skipped: {'market closed' if info['closed'] else 'token mismatch'} - {title[:70]}")
            continue
        limit = round(min(lead_px + r["chase"], r["max_price"]), 4)
        bk = book(info, side)
        shares, cost = walk(bk["asks"], usd=r["stake"], limit=limit)
        tag, why_grade = None, None
        if shares <= 0 or cost < r["stake"] * 0.5:
            g, conf = grade(t, bk["asks"], bk["bids"], r["stake"], ctx)
            detail = "; ".join(f"{'+' if ok else '-'}{name}: {txt}" for name, (ok, txt) in conf.items())
            if g == "A+" and r.get("aplus_override", False):
                limit = r["max_price"]
                shares, cost = walk(bk["asks"], usd=r["stake"], limit=limit)
                tag, why_grade = "A+", detail
            if not tag or shares <= 0 or cost < r["stake"] * 0.5:
                log(b, "skip", f"skipped {t.get('outcome')}: leader paid {lead_px:.3f}, ask now above {limit:.3f}; grade {g} ({detail}) - {title[:70]}",
                    grade=g)
                continue
        avg = cost / shares
        f = fee(info, shares, avg)
        cid = f"C{b['next_c']:04d}"
        b["next_c"] += 1
        b["cash"] -= cost + f
        pos = {"id": cid, "venue": "polymarket", "market": info["market"], "token": t["token_id"], "side": side,
               "outcome": t.get("outcome") or side.upper(), "title": title, "event": t.get("event_slug"),
               "shares": round(shares, 4), "entry_price": round(avg, 4), "cost": round(cost + f, 2), "opened": now(),
               "leader_price": lead_px, "leader_at": datetime.fromtimestamp(t["timestamp"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "grade": tag, "confluences": why_grade}
        b["positions"].append(pos)
        held.add(t["token_id"])
        n += 1
        over = f", A+ override past the {r['chase'] * 100:.0f}c limit" if tag else ""
        log(b, "copied", f"{cid} bought {pos['outcome']} {shares:,.1f} @ {avg:.3f} (leader {lead_px:.3f}{over}) for ${cost + f:.2f} - {title[:70]}",
            ref=cid, cost=pos["cost"])
    return n


def marks(b: dict) -> dict:
    m = {}
    for pos in b["positions"]:
        try:
            bids = book(market_info("polymarket", pos["market"]), pos["side"])["bids"]
            m[pos["id"]] = bids[0][0] if bids else 0.0
        except (Exception, SystemExit):  # a market the lookup can't find keeps its entry price as the mark
            m[pos["id"]] = pos["entry_price"]
    return m


def summary(b: dict, m: dict) -> dict:
    eq = b["cash"] + sum(m.get(p["id"], p["entry_price"]) * p["shares"] for p in b["positions"])
    realized = sum(c["pnl"] for c in b["closed"])
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    wins = sum(c["pnl"] > 0 for c in b["closed"])
    return {"updated": now(), "leader": b["leader"]["name"], "cash": round(b["cash"], 2), "equity": round(eq, 2),
            "total_pnl": round(eq - b["rules"]["start_cash"], 2), "realized_pnl": round(realized, 2),
            "realized_today": round(sum(c["pnl"] for c in b["closed"] if c["closed"].startswith(today)), 2),
            "open_positions": len(b["positions"]), "copied": b["next_c"] - 1, "closed": len(b["closed"]),
            "win_rate": round(wins / len(b["closed"]), 3) if b["closed"] else None,
            "skipped_today": sum(1 for x in b["log"] if x["kind"] == "skip" and x["at"].startswith(today))}


def cmd_run(a) -> None:
    b = load()
    lead = b["leader"]["user"]
    since = b["last_seen_ts"]
    fills = whales.paged("trades", 5000, stop=lambda r: r["timestamp"] <= since, user=lead, limit=500)
    sells = {t["token_id"] for t in fills if t["side"] == "SELL"}
    settle_and_mirror_exits(b, sells)
    n = copy_new(b, fills)
    if fills:
        b["last_seen_ts"] = max(t["timestamp"] for t in fills)
    m = marks(b)
    s = summary(b, m)
    b["last_summary"] = s
    save(b)
    print(f"Leader fills since last run: {len(fills)} | new copies: {n} | open {s['open_positions']} | "
          f"cash ${s['cash']:.2f} | equity ${s['equity']:.2f} | realized ${s['realized_pnl']:+.2f} | total ${s['total_pnl']:+.2f}")


def cmd_status(a) -> None:
    b = load()
    m = marks(b)
    s = summary(b, m)
    if a.json:
        rows = [{"id": p["id"], "title": p["title"], "outcome": p["outcome"], "entry": p["entry_price"], "leader_price": p["leader_price"],
                 "bid": m.get(p["id"]), "cost": p["cost"], "upnl": round(m.get(p["id"], 0) * p["shares"] - p["cost"], 2), "opened": p["opened"]}
                for p in b["positions"]]
        print(json.dumps({"summary": s, "positions": rows, "recent": b["log"][-30:]}, indent=1))
        return
    print(json.dumps(s, indent=1))
    for p in b["positions"]:
        bid = m.get(p["id"], 0)
        print(f"{p['id']} {p['outcome'][:10]:<10} {p['shares']:>8.1f} @ {p['entry_price']:.3f} (leader {p['leader_price']:.3f}) bid {bid:.3f} "
              f"uP&L ${bid * p['shares'] - p['cost']:+6.2f}  {p['title'][:60]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--user", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--why", default="")
    s.add_argument("--stake", type=float, default=RULES["stake"])
    s.add_argument("--force", action="store_true")
    sub.add_parser("run")
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    a = ap.parse_args()
    {"start": cmd_start, "run": cmd_run, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
