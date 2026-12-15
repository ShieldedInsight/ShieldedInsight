import json, sys, pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
D, OUT, DAY = sys.argv[1], sys.argv[2], pd.Timestamp("2026-12-15").date()
def bars(f):
    r=json.load(open(f))["chart"]["result"][0]; q=r["indicators"]["quote"][0]
    df=pd.DataFrame({"t":pd.to_datetime(r["timestamp"],unit="s",utc=True).tz_convert("America/New_York"),"o":q["open"],"h":q["high"],"l":q["low"],"c":q["close"]}).dropna()
    df["m"]=df.t.dt.hour*60+df.t.dt.minute
    df["sd"]=(df.t+pd.to_timedelta((df.t.dt.hour>=18).astype(int),unit="D")).dt.date
    return df[df.sd==DAY].reset_index(drop=True)
BG,FG,GR,UP,DN="#131722","#d1d4dc","#2a2e39","#26a69a","#ef5350"
def trade(df, side, entry, stop, tgt, t_in, flat_m, pv, cost, q):
    post=df[(df.t>=t_in)&(df.m<flat_m)&(df.m>=0)]
    if flat_m<600: post=df[(df.t>=t_in)&((df.m>=1080)|(df.m<flat_m))]
    for _,b in post.iterrows():
        if (side<0 and b.h>=stop) or (side>0 and b.l<=stop): return "LOSS · stopped", stop, b.t
        if (side<0 and b.l<=tgt) or (side>0 and b.h>=tgt): return "WIN · target", tgt, b.t
    last=post.iloc[-1]; nxt=df[df.t>last.t]
    done=len(nxt)>0
    x=nxt.iloc[0].o if done else last.c
    if done: return ("WIN" if side*(x-entry)>0 else "LOSS")+" · flat at the time exit", x, nxt.iloc[0].t
    return ("OPEN · in profit" if side*(x-entry)>0 else "OPEN · under water")+" (marked to market, flat at 15:55)", x, last.t
def chart(df, title, side, entry, stop, tgt, t_in, flat_m, pv, cost, q, fn, rng=None, note=""):
    res,x,tx=trade(df,side,entry,stop,tgt,t_in,flat_m,pv,cost,q)
    pts=side*(x-entry); usd=q*(pts*pv-cost); R=pts/abs(entry-stop)
    win = res.startswith("WIN") or "in profit" in res
    v=df[(df.m>=1080)|(df.m<600)] if flat_m<600 else df[(df.m>=480)&(df.m<1000)]
    fig,ax=plt.subplots(figsize=(13,6.5),dpi=110); fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
    xs=np.arange(len(v))
    for i,(_,b) in zip(xs,v.iterrows()):
        col=UP if b.c>=b.o else DN
        ax.vlines(i,b.l,b.h,color=col,lw=0.8); ax.add_patch(plt.Rectangle((i-0.35,min(b.o,b.c)),0.7,max(abs(b.c-b.o),1e-9),color=col))
    ix=lambda t: int(np.argmin(abs((v.t-t).dt.total_seconds()).values))
    i0,i1=ix(t_in),ix(tx)
    if rng: ax.axhspan(rng[0],rng[1],xmin=0,xmax=1,color="#5b9cf6",alpha=0.06); ax.axhline(rng[0],color="#5b9cf6",lw=0.8,ls=":"); ax.axhline(rng[1],color="#5b9cf6",lw=0.8,ls=":")
    notgt = abs(tgt-entry) > 20*abs(entry-stop)
    if not notgt: ax.fill_between([i0,len(v)-1],entry,tgt,color=UP,alpha=0.12)
    ax.fill_between([i0,len(v)-1],entry,stop,color=DN,alpha=0.12)
    for y,c,lab in ((entry,FG,f"Entry {entry:,.2f}"),(stop,DN,f"Stop {stop:,.2f}")) + (() if notgt else ((tgt,UP,f"Target {tgt:,.2f}"),)):
        ax.hlines(y,i0,len(v)-1,color=c,lw=1.2); ax.text(len(v)-0.5,y,lab,color=c,va="center",fontsize=9)
    ax.plot([i0],[entry],marker="v" if side<0 else "^",ms=12,color="#f7c948"); ax.plot([i1],[x],marker="X",ms=12,color=UP if win else DN)
    lo,hi=min(v.l.min(),stop,(entry if notgt else tgt)),max(v.h.max(),stop,(entry if notgt else tgt)); pad=(hi-lo)*0.04; ax.set_ylim(lo-pad,hi+pad)
    step=max(1,len(v)//12); ax.set_xticks(xs[::step]); ax.set_xticklabels([t.strftime("%H:%M") for t in v.t.iloc[::step]],color=FG,fontsize=8)
    ax.tick_params(colors=FG,labelsize=8); [s.set_color(GR) for s in ax.spines.values()]; ax.grid(color=GR,lw=0.5)
    head=f"{title}\n{res}: {pts:+,.2f} pts ({R:+.2f}R) = ${usd:+,.0f} on {q} contract(s), costs in · {'last' if res.startswith('OPEN') else 'exit'} {x:,.2f} at {tx:%H:%M} ET"
    head=head.replace("$",r"\$"); note=note.replace("$",r"\$")
    ax.set_title(head,color=UP if win else DN,fontsize=11,loc="left")
    if note: ax.text(0.01,0.02,note,transform=ax.transAxes,color=FG,fontsize=8.5,va="bottom",bbox=dict(fc=BG,ec=GR))
    fig.tight_layout(); fig.savefig(f"{OUT}/{fn}",facecolor=BG); plt.close(fig)
    print(fn, res, f"{pts:+.2f} pts {R:+.2f}R ${usd:+,.0f}")
nq,es=bars(f"{D}/NQ_5d.json"),bars(f"{D}/ES_5d.json")
t10=lambda df: df[df.m==600].t.iloc[0]
chart(nq,"MNQ ORB short (Key-Level ORB v2.1) · Tue Dec 15 2026",-1,26303.25,26544.00,25581.00,t10(nq),955,2,4.10,1,"1_MNQ_ORB_short.png",(26303.25,26544.00),
      "Plain ORB rule: candle side short, first break 10:00, stop = range high, 3R.\nv2.1 SKIPPED it: ML score 0.432 < 0.475 (Python estimate; TradingView panel is authoritative). Key-level tilt would be x0.75.")
chart(es,"MES ORB short · Tue Dec 15 2026",-1,7050.25,7105.25,6885.25,t10(es),955,5,5.60,1,"2_MES_ORB_short.png",(7050.25,7105.25),
      "Not in the deploy plan (MES ORB lost in 2018-21); ML score 0.436 < 0.475. Forward-test (frozen rule) leg only.")
chart(nq,"MNQ NR4 ORB short (30-min range, 2R) · Tue Dec 15 2026",-1,26303.25,26544.00,26303.25-2*240.75,t10(nq),955,2,4.10,1,"3_MNQ_NR4_short.png",(26303.25,26544.00),
      "NR4 day (yesterday's range narrowest of 4). Growth 150K plan: NR4 risk $450 < $486 for 1 MNQ -> skipped. 50K fast ($600): 1 MNQ.")
e0=nq.o.iloc[0]
chart(nq,"MNQ overnight long (18:00 -> 09:30) · Mon Dec 14 evening -> Tue Dec 15",1,e0,np.floor((e0-0.5*861.66)*4)/4,e0+1e6,nq.t.iloc[0],565,2,4.10,1,"4_MNQ_overnight_long.png",None,
      "No target: exits before the 09:30 cash open. 1 MNQ needed $866 of risk (> $650 cap) -> skipped by the deploy settings.")
