# TruePath ORB in PyneCore (Project 2: Strategy factory)

`tporb.py` is the TruePath ORB (rules TP-ORB-forward-4) written directly in PyneCore's Python
syntax, so it needs no PyneComp key or conversion. Checked on Nov 29 2026 against `forward.py`
on 5-minute ES=F bars, Oct 19 – Nov 25: 13 of 13 trades identical (day, side, entry time,
contracts, exit); net $589 vs $581 (PyneCore puts slippage in the fill price).

## Run it

```bash
uv pip install "pynesys-pynecore[cli]"
mkdir -p work/data work/scripts && cp tporb.py work/scripts/
# 1) a CSV of 5-minute bars with columns time,open,high,low,close,volume (time in New York)
pyne -w work data convert-from work/data/MES_5.csv --symbol MES --provider cme --timezone America/New_York
# 2) in work/data/MES_5.toml set:  type = "futures"   pointvalue = 5.0   (MNQ: 2.0)
pyne -w work run scripts/tporb.py data/MES_5.ohlcv
# trades: work/output/tporb_trade.csv · settings to edit: work/scripts/tporb.toml
```

Inputs: risk per trade ($400), range filter (1.5× the 20-day median; set 0 for MNQ), half size
against the 5-day trend (on). Early-close days are in the `EARLY` tuple at the top; update
them from the CME holiday calendar each year.

Notes
- `margin_long=0, margin_short=0` are required: with the default 100% margin a $50K account
  cannot hold 2+ MES and those trades are silently rejected (as in TradingView).
- The range filter and the 5-day trend need 20 sessions of history before the first trade.
- Next check (guide step 7): run the same dates in TradingView (TruePath_Bot_v1.5, MES1!, 5m)
  and compare the List of Trades with `tporb_trade.csv`.
