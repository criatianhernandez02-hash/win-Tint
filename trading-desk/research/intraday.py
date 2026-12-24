"""Published intraday rules on 1-min ETF bars. A bar stamped HH:MM covers that minute, so a decision 'at 10:00'
uses the 09:59 bar's close and is filled at the OPEN of the 10:00 bar (delay=0) or of a later bar (delay=k)."""
import pandas as pd, numpy as np, glob, sys, warnings; warnings.filterwarnings('ignore')
import pandas_market_calendars as mcal, yfinance as yf
def load(t):
    x=pd.concat([pd.read_parquet(f,filters=[('ticker','==',t)]) for f in sorted(glob.glob('data/etf1m/*.parquet'))])
    x['ts']=pd.to_datetime(x.ts); x=x.drop_duplicates('ts').sort_values('ts')
    # extend with a second source after the first ends (true out-of-sample)
    if t in('SPY','QQQ','IWM'):
        y=pd.read_parquet('hf/s1.parquet',columns=['symbol','timestamp','open','high','low','close','volume'],filters=[('symbol','==',t)])
        y['ts']=y.timestamp.dt.tz_convert('America/New_York').dt.tz_localize(None).astype(x.ts.dtype); y=y[y.ts>x.ts.max().normalize()+pd.Timedelta(days=1)]
        x=pd.concat([x,y.assign(ticker=t)])[['ts','open','high','low','close','volume']].sort_values('ts')
    return x
def grid(t):
    x=load(t); x['d']=x.ts.dt.normalize(); x['k']=(x.ts.dt.hour*60+x.ts.dt.minute-570); x=x[(x.k>=0)&(x.k<390)]
    cal=mcal.get_calendar('NYSE').schedule(str(x.d.min().date()),str(x.d.max().date()))
    nmin=((cal.market_close-cal.market_open).dt.total_seconds()/60).astype(int); nmin.index=pd.to_datetime(nmin.index)
    G={c:x.pivot(index='d',columns='k',values=c).reindex(columns=range(390)) for c in('open','high','low','close','volume')}
    days=[d for d in G['close'].index if d in nmin.index and nmin[d]==390 and G['close'].loc[d].notna().sum()>330]   # full sessions only
    n_all=len(nmin); 
    c=G['close'].loc[days].ffill(axis=1).bfill(axis=1); g={'close':c.values,'volume':G['volume'].loc[days].fillna(0).values}
    for k in('open','high','low'): g[k]=G[k].loc[days].where(G[k].loc[days].notna(),c.shift(1,axis=1) if k=='open' else c).fillna(c).values
    div=yf.Ticker(t).dividends; div.index=div.index.tz_localize(None).normalize(); 
    g['div']=div.reindex(pd.DatetimeIndex(days)).fillna(0).values; g['days']=pd.DatetimeIndex(days)
    lastc=G['close'].ffill(axis=1).iloc[:,389]                         # prior session close, including half days
    g['pc']=lastc.shift(1).loc[days].values-g['div']; print(t,len(days),'full sessions of',n_all,days[0].date(),days[-1].date(),flush=True)
    return g
def noise(g,delay=0,n=14,step=30,shorts=True):
    """'Noise area' momentum (Zarattini, Aziz, Barbon 2024). Returns per-day gross return at 1x and one-way turnover."""
    O,C,H,L,V=[g[k] for k in('open','close','high','low','volume')]; N=len(C); o=O[:,0]; pc=g['pc']
    mv=np.abs(C/o[:,None]-1); sig=pd.DataFrame(mv).shift(1).rolling(n).mean().values
    up=np.maximum(o,pc)[:,None]*(1+sig); lo=np.minimum(o,pc)[:,None]*(1-sig)
    tp=(H+L+C)/3; vw=np.cumsum(tp*V,1)/np.maximum(np.cumsum(V,1),1)
    R=np.zeros(N); TO=np.zeros(N); NT=np.zeros(N)
    for i in range(n+1,N):
        p=0; e=0.
        for k in range(step,390,step):
            j=k-1; px=C[i,j]; f=O[i,min(k+delay,389)]
            t=p
            if p==1 and px<max(up[i,j],vw[i,j]): t=0
            if p==-1 and px>min(lo[i,j],vw[i,j]): t=0
            if px>up[i,j] and px>vw[i,j]: t=1
            elif px<lo[i,j] and px<vw[i,j]: t=-1 if shorts else 0
            if t!=p:
                if p: R[i]+=p*(f/e-1); TO[i]+=1
                if t: e=f; TO[i]+=1; NT[i]+=1
                p=t
        if p: R[i]+=p*(C[i,389]/e-1); TO[i]+=1
    return R,TO,NT
def lasthalf(g,delay=0):
    """Gao, Han, Li, Zhou 2018: sign of prev close->10:00 return held 15:30->16:00."""
    s=np.sign(g['open'][:,30]/g['pc']-1); return s*(g['close'][:,389]/g['open'][:,360+delay]-1),2*np.abs(s),np.abs(s)
def orb(g,m=5,tgt=10,delay=0):
    """Zarattini & Aziz 2023 opening-range breakout: direction of first m-min candle, enter next bar, stop at other side, 10R target or close."""
    O,C,H,L=[g[k] for k in('open','close','high','low')]; N=len(C); R=np.zeros(N); T=np.zeros(N); RR=np.zeros(N)
    for i in range(N):
        s=np.sign(C[i,m-1]-O[i,0]); 
        if s==0: continue
        e=O[i,m+delay]; st=L[i,:m].min() if s>0 else H[i,:m].max(); r=(e-st)*s
        if r<=0: continue
        x=C[i,389]; tg=e+s*tgt*r
        for k in range(m+delay,390):
            if (L[i,k]<=st if s>0 else H[i,k]>=st): x=min(st,O[i,k]) if s>0 else max(st,O[i,k]); break
            if (H[i,k]>=tg if s>0 else L[i,k]<=tg): x=tg; break
        R[i]=s*(x/e-1); T[i]=2; RR[i]=r/e
    return R,T,RR
def vwaptrend(g):
    """Zarattini & Aziz 2023: long above VWAP, short below, on 1-min closes, flat at close."""
    O,C,H,L,V=[g[k] for k in('open','close','high','low','volume')]; tp=(H+L+C)/3; vw=np.cumsum(tp*V,1)/np.maximum(np.cumsum(V,1),1)
    s=np.where(C>vw,1,-1)[:,:-1]; nxt=np.concatenate([O[:,2:],C[:,-1:]],1); r=(s*(nxt/O[:,1:]-1)).sum(1); to=np.abs(np.diff(s,axis=1)).sum(1)+2; return r,to,to/2
def rep(name,r,to,days,a=None,b=None):
    d=pd.DataFrame({'r':r,'to':to},index=days).loc[a:b]; o=[name,len(d),round((d.to>0).mean()*100),round(d.to.mean(),2)]
    act=d[d.to>0]; o.append(round(1e4*d.r.sum()/max(d.to.sum(),1),2))       # break-even cost, bps per side
    for c in(0,1,2):
        x=d.r-d.to*c/1e4; e=(1+x).cumprod(); o+=[round(100*(e.iloc[-1]**(252/len(d))-1),1),round(x.mean()/x.std()*252**.5,2)]
    o.append(round(100*(e/e.cummax()-1).min(),1)); return o
if __name__=='__main__':
    P=[('all',None,None),('2007-2015','2007','2015'),('2016-Apr24','2016','2024-04-30'),('May24+ (after publication)','2024-05-01',None)]
    rows=[]; import pickle; keep={}
    for t in sys.argv[1:]:
        g=grid(t); d=g['days']
        for nm,f in(('Noise-area momentum',lambda:noise(g)[:2]),('Noise-area, filled 1 min late',lambda:noise(g,1)[:2]),('Noise-area, long only',lambda:noise(g,0,14,30,False)[:2]),('Last half hour momentum',lambda:lasthalf(g)[:2]),('5-min opening range breakout',lambda:orb(g)[:2]),('VWAP trend',lambda:vwaptrend(g)[:2])):
            r,to=f(); keep[t,nm]=(d,r,to)
            for pn,a,b in P: rows.append([t]+rep(nm,r,to,d,a,b)+[pn])
    pickle.dump(keep,open(f'data/intraday_{sys.argv[1]}.pkl','wb'))
    T=pd.DataFrame(rows,columns=['tkr','strategy','days','%active','sides/day','breakeven bps/side','CAGR@0','Sh@0','CAGR@1bp','Sh@1bp','CAGR@2bp','Sh@2bp','DD@2bp','period'])
    T.to_csv(f'data/intraday_{sys.argv[1]}.csv',index=False)
