import json, sys, numpy as np, pandas as pd
D=sys.argv[1]
def bars(f):
    r=json.load(open(f))["chart"]["result"][0]; q=r["indicators"]["quote"][0]
    df=pd.DataFrame({"t":pd.to_datetime(r["timestamp"],unit="s",utc=True).tz_convert("America/New_York"),"o":q["open"],"h":q["high"],"l":q["low"],"c":q["close"],"v":q["volume"]}).dropna(subset=["o","h","l","c"])
    df["v"]=df.v.fillna(0); df["m"]=df.t.dt.hour*60+df.t.dt.minute
    df["sd"]=(df.t+pd.to_timedelta((df.t.dt.hour>=18).astype(int),unit="D")).dt.date   # CME session date
    return df.reset_index(drop=True)
def daily(f):
    r=json.load(open(f))["chart"]["result"][0]
    return pd.Series(r["indicators"]["quote"][0]["close"],index=pd.to_datetime(r["timestamp"],unit="s",utc=True).tz_convert("America/New_York").date).dropna()
vix,vx3=daily(f"{D}/VIX_1d.json"),daily(f"{D}/VIX3M_1d.json")
today=pd.Timestamp.now(tz="America/New_York").date()
for name,pv,cost,micro in (("NQ",2,4.10,"MNQ"),("ES",5,5.60,"MES")):
    B=bars(f"{D}/{name}_5m.json"); S=dict(tuple(B.groupby("sd")))
    days=sorted(S); prev=[d for d in days if d<today]
    full=[d for d in prev if ((S[d].m>=570)&(S[d].m<960)).sum()>=75]
    rth={d:S[d][(S[d].m>=570)&(S[d].m<960)] for d in full}
    H=np.array([rth[d].h.max() for d in full]); L=np.array([rth[d].l.min() for d in full]); C=np.array([rth[d].c.iloc[-1] for d in full]); O=np.array([rth[d].o.iloc[0] for d in full])
    W=np.array([S[d][(S[d].m>=540)&(S[d].m<600)].h.max()-S[d][(S[d].m>=540)&(S[d].m<600)].l.min() for d in full])
    g=S[today]; on=g[(g.m>=1080)|(g.m<540)]; orb=g[(g.m>=540)&(g.m<600)]; r30=g[(g.m>=570)&(g.m<600)]
    oH,oL,oO,oC=orb.h.max(),orb.l.min(),orb.o.iloc[0],orb.c.iloc[-1]; w0=oH-oL; s=np.sign(oC-oO)
    atrs=[np.mean((H[k-13:k+1]-L[k-13:k+1])) for k in range(13,len(full))]+[np.mean(H[-14:]-L[-14:])]
    atr=atrs[-1]; atr60=np.median(atrs[-47:]); nD=len(full)
    vdays=[d for d in vix.index if d<today]; v1=vix[vdays[-1]]; v6=vix[vdays[-6]]; x1=vx3[[d for d in vx3.index if d<today][-1]]
    dow=pd.Timestamp(today).dayofweek; dom=pd.Timestamp(today).day
    fz=lambda x,mu,sd,w: w*(x-mu)/sd
    fl=((on.c>on.o)*on.v-(on.c<on.o)*on.v).sum(); fd=on.v.sum()
    z=-0.22139+fz(w0/atr,0.49124,0.21534,0.11636)+fz(w0/np.median(W[-20:]),1.12863,0.50770,0.00889)+fz((on.h.max()-on.l.min())/atr,0.68575,0.36884,0.02097)\
     +fz((H[-1]-L[-1])/atr,1.02108,0.43019,-0.08177)+fz(atr/atr60,1.07075,0.33956,-0.03327)+fz(v1,18.16120,6.71172,0.07523)+fz(v1/x1,0.89356,0.07423,0.01966)\
     +fz(dow,2.00922,1.39876,0.05871)+fz(1.0 if (dom<=3 or dom>=27) else 0.0,0.23805,0.42589,-0.04021)+fz((oC-oO)/w0*s,0.51209,0.25429,0.15800)\
     +fz(((oC-oL)/w0-0.5)*s,0.29401,0.16210,-0.08132)+fz((r30.c.iloc[-1]-r30.o.iloc[0])/atr*s,0.25356,0.20905,-0.04984)+fz((r30.o.iloc[0]-C[-1])/atr*s,0.00351,0.52687,0.04521)\
     +fz((on.c.iloc[-1]-on.o.iloc[0])/atr*s,-0.00508,0.45942,0.01646)+fz((fl/fd if fd>0 else 0)*s,-0.00190,0.12556,0.08433)+fz((C[-1]-O[-1])/atr*s,-0.00343,0.67178,-0.06396)\
     +fz((C[-1]-C[-6])/atr*s,0.04493,1.81069,-0.06508)+fz((C[-1]-C[-20:].mean())/atr*s,0.04197,2.08709,0.12044)+fz((v1/v6-1)*s,0.00312,0.17775,-0.08429)+fz(s,0.08811,0.99611,0.11416)
    p=1/(1+np.exp(-z)); disp=abs(oC-oO)/atr
    # key levels
    pdH,pdL=H[-1],L[-1]; onH,onL=g[(g.m>=1080)|(g.m<570)].h.max(),g[(g.m>=1080)|(g.m<570)].l.min()
    wk=pd.Timestamp(today).isocalendar()[:2]; pw=[d for d in prev if pd.Timestamp(d).isocalendar()[:2]!=wk]
    lastwk=pd.Timestamp(pw[-1]).isocalendar()[:2]; pwd=[d for d in pw if pd.Timestamp(d).isocalendar()[:2]==lastwk]
    pwH=max(S[d].h.max() for d in pwd); pwL=min(S[d].l.min() for d in pwd)
    e=oL if s<0 else oH; lv=[pdH,pdL,onH,onL,pwH,pwL]; ahead=[x for x in lv if (x-e)*s>0]
    near=(max(ahead) if s<0 else min(ahead)) if ahead else None; room=abs(near-e)/w0 if near else float("inf")
    # trade path
    aft=g[(g.m>=600)&(g.m<1020)]; fill=None; void=False
    for _,b in aft.iterrows():
        if b.m>=900: break
        if (s<0 and b.h>=oH) or (s>0 and b.l<=oL): void=True; break
        if (s<0 and b.l<=oL) or (s>0 and b.h>=oH): fill=b; break
    print(f"\n===== {micro} (from {name}=F, Yahoo delayed) · last bar {g.t.iloc[-1]:%H:%M} ET, last {g.c.iloc[-1]:.2f}")
    print(f"ORB range 09:00-10:00 {oL:.2f}-{oH:.2f} ({w0:.2f} pts) · candle {oO:.2f}->{oC:.2f} -> {'SHORT' if s<0 else 'LONG'} side")
    print(f"ML score {p:.4f} vs threshold 0.4750 -> {'TRADE' if p>=0.475 else 'SKIP'} · features: VIX {v1:.2f}, VIX/VIX3M {v1/x1:.3f}, ATR14 {atr:.1f}, sessions {nD}")
    print(f"Displacement |body|/ATR {disp:.2f} vs 0.28 -> {'YES ($600 base)' if disp>=0.28 else 'no ($400 base)'}")
    print(f"Key levels: PD {pdL:.2f}/{pdH:.2f} · ON {onL:.2f}/{onH:.2f} · PW {pwL:.2f}/{pwH:.2f} · nearest ahead {near} · room {room:.2f} R -> tilt x{1.25 if room>=1 else 0.75}")
    if fill is not None:
        x=None; ent=e; stop=oH if s<0 else oL; tp=ent+s*3*w0
        post=g[(g.t>=fill.t)&(g.m<955)]
        for _,b in post.iterrows():
            if (s<0 and b.h>=stop) or (s>0 and b.l<=stop): x=("STOP",stop,b.t); break
            if (s<0 and b.l<=tp) or (s>0 and b.h>=tp): x=("TARGET",tp,b.t); break
        mfe=(ent-post.l.min()) if s<0 else (post.h.max()-ent)
        print(f"Fill {fill.t:%H:%M} at {ent:.2f} · stop {stop:.2f} · target {tp:.2f} · best so far {mfe:.2f} pts ({mfe/w0:.2f}R) · " + (f"{x[0]} at {x[2]:%H:%M}" if x else f"OPEN: {s*(g.c.iloc[-1]-ent):+.2f} pts ({s*(g.c.iloc[-1]-ent)/w0:+.2f}R)"))
    else:
        print("No fill" + (" (VOID: other edge first)" if void else ""))
    # NR4 ORB
    nr4=(H[-1]-L[-1])<=min(H[-4:]-L[-4:])
    print(f"NR4: yesterday's RTH range {H[-1]-L[-1]:.2f} vs last 4 min {min(H[-4:]-L[-4:]):.2f} -> {'NR4 day: 30-min ORB active' if nr4 else 'not NR4: no NR4 trade'}")
    if nr4:
        h30,l30=r30.h.max(),r30.l.min(); fx=None
        for _,b in aft.iterrows():
            if b.m>=900: break
            if b.h>=h30 and b.l<=l30: fx=("both",b); break
            if b.h>=h30: fx=("long",b); break
            if b.l<=l30: fx=("short",b); break
        print(f"  30-min range {l30:.2f}-{h30:.2f}; first break: {fx[0] if fx else 'none'} at {fx[1].t:%H:%M}" if fx else f"  30-min range {l30:.2f}-{h30:.2f}; no break yet")
    # overnight leg (last night)
    if micro=="MNQ":
        rng20=np.mean([S[d].h.max()-S[d].l.min() for d in prev[-20:]]); onb=g[(g.m>=1080)|(g.m<565)]
        e0=onb.o.iloc[0]; st=e0-0.5*rng20; x0=onb.c.iloc[-1]; hit=onb.l.min()<=st
        risk1=0.5*rng20*pv+cost
        print(f"Overnight long: entry 18:00 {e0:.2f}, stop {st:.2f} (1 MNQ risk ${risk1:.0f} {'<=' if risk1<=650 else '>'} $650 cap), exit 09:25 close {x0:.2f} -> " + ("STOPPED" if hit else f"{x0-e0:+.2f} pts = ${(x0-e0)*pv-cost:+.0f} per MNQ"))
