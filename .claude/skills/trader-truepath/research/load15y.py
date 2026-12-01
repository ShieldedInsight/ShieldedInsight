"""Build 5-minute and 60-minute NQ / ES bars (New York time) from the 1-minute files in
TamaraKGreen/nq-futures-stats-research (read as data only; none of its code is run).
  NQ: raw_15y/nq_1min_*.parquet (naive New York time) to 2025-03-14, then the NQ research
      dataset (tz-aware) after that; the known x100 week in Feb 2012 is divided by 100.
  ES: raw_15y/es_1min_*.parquet (naive UTC).
Prices are raw front-month (roll gaps left in). Output: <out>/{nq,es}_{5m,60m}.parquet
Usage: python -I load15y.py <repo_dir> <out_dir>"""
import glob, os, sys
import pandas as pd

repo, out = sys.argv[1], sys.argv[2]
raw = os.path.join(repo, "research", "data", "raw_15y")
NY = "America/New_York"

def read_raw(sym, tz_src):
    frames = []
    for f in sorted(glob.glob(os.path.join(raw, f"{sym}_1min_*.parquet"))):
        d = pd.read_parquet(f)
        ts = pd.to_datetime(d["Date"] + " " + d["Time"])
        ts = ts.dt.tz_localize(tz_src, ambiguous="NaT", nonexistent="NaT").dt.tz_convert(NY)
        frames.append(pd.DataFrame({"ts": ts, "open": d["Open"], "high": d["High"], "low": d["Low"],
                                    "close": d["Close"], "volume": d["Volume"]}))
    df = pd.concat(frames).dropna(subset=["ts"]).drop_duplicates("ts").sort_values("ts")
    return df

nq = read_raw("nq", NY)
bad = (nq.ts >= pd.Timestamp("2012-02-05 18:00", tz=NY)) & (nq.ts <= pd.Timestamp("2012-02-10 16:14", tz=NY)) & (nq.close > 20000)
nq.loc[bad, ["open", "high", "low", "close"]] /= 100
print("NQ x100 bars fixed:", int(bad.sum()))
parts = [pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                         columns=["ts", "open", "high", "low", "close", "volume"]) for s in ("dev", "oot")]
rd = pd.concat(parts)
rd["ts"] = rd["ts"].dt.tz_convert(NY)
nq = pd.concat([nq, rd[rd.ts > nq.ts.max()]]).sort_values("ts")
es = read_raw("es", "UTC")

for sym, df in (("nq", nq), ("es", es)):
    df = df.set_index("ts")
    # sanity: OHLC consistent, price scale stable
    bad = (df.high < df[["open", "close"]].max(axis=1)) | (df.low > df[["open", "close"]].min(axis=1))
    med = df.close.rolling(20000, min_periods=1000).median()
    jump = (df.close / med - 1).abs() > 0.5
    print(f"{sym}: {len(df):,} 1m bars {df.index.min()} -> {df.index.max()} · OHLC errors {int(bad.sum())} · scale jumps {int(jump.sum())}")
    for rule, name in (("5min", "5m"), ("60min", "60m")):
        r = df.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna(subset=["open"])
        r.reset_index().to_parquet(os.path.join(out, f"{sym}_{name}.parquet"))
        print(f"   {name}: {len(r):,} bars")
