"""Build 1/3/5/15-minute NQ and ES bars (New York time) for Dec 2021 onward from the TamaraKGreen 1-minute files
(read as data only). Same sources and fixes as ../load15y.py. Output: <out>/{nq,es}_{1,3,5,15}m.parquet
Usage: python -I build_bars.py <repo_dir> <out_dir>"""
import glob, os, sys
import pandas as pd
repo, out = sys.argv[1], sys.argv[2]
raw = os.path.join(repo, "research", "data", "raw_15y")
NY = "America/New_York"
START = pd.Timestamp("2021-11-29", tz=NY)          # one week of warm-up before Dec 2021

def read_raw(sym, tz_src):
    fr = []
    for f in sorted(glob.glob(os.path.join(raw, f"{sym}_1min_*.parquet"))):
        if int(f[-12:-8]) < 2021:
            continue
        d = pd.read_parquet(f)
        ts = pd.to_datetime(d["Date"] + " " + d["Time"]).dt.tz_localize(tz_src, ambiguous="NaT", nonexistent="NaT").dt.tz_convert(NY)
        fr.append(pd.DataFrame({"ts": ts, "open": d["Open"], "high": d["High"], "low": d["Low"], "close": d["Close"], "volume": d["Volume"]}))
    return pd.concat(fr).dropna(subset=["ts"]).drop_duplicates("ts").sort_values("ts")

nq = read_raw("nq", NY)
rd = pd.concat([pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                                columns=["ts", "open", "high", "low", "close", "volume"]) for s in ("dev", "oot")])
rd["ts"] = rd["ts"].dt.tz_convert(NY)
nq = pd.concat([nq, rd[rd.ts > nq.ts.max()]]).sort_values("ts")
es = read_raw("es", "UTC")
os.makedirs(out, exist_ok=True)
for sym, df in (("nq", nq), ("es", es)):
    df = df[df.ts >= START].set_index("ts")
    df = df[(df.high >= df[["open", "close"]].max(axis=1)) & (df.low <= df[["open", "close"]].min(axis=1))]
    for m in (1, 3, 5, 15):
        r = df if m == 1 else df.resample(f"{m}min", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
        r.reset_index().to_parquet(os.path.join(out, f"{sym}_{m}m.parquet"))
        print(sym, m, len(r), r.index[0], r.index[-1])
