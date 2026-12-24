"""5-min ORB on 'stocks in play' (Zarattini, Barbon, Aziz 2024): price>$5, 14d avg vol>=1M, ATR14>$0.50, top-20 relative opening volume.
Stop-entry at 5-min range high/low in direction of first candle, stop = 10% of ATR, exit at close, 1% risk each /20 slots, gross cap 4x."""
import pandas as pd, numpy as np, glob, sys
from numba import njit
TOP=20; Y0=int(sys.argv[1]) if len(sys.argv)>1 else 2007
@njit
def sim(o,h,l,c,trig,st_dist,s,slip,pess):
    n=len(o); inpos=False; e=0.; st=0.
    for k in range(n):
        if not inpos:
            hit=h[k]>=trig if s>0 else l[k]<=trig
            if not hit: continue
            e=max(trig,o[k]) if s>0 else min(trig,o[k]); e*=1+s*slip; st=e-s*st_dist; inpos=True
            if pess==1 and (l[k]<=st if s>0 else h[k]>=st): return e,st*(1-s*slip)      # adverse: entry bar may hit stop
            if pess==0 and (c[k]<=st if s>0 else c[k]>=st): return e,st*(1-s*slip)      # neutral: only if entry bar CLOSES through it
            continue
        if (l[k]<=st if s>0 else h[k]>=st):
            x=min(st,o[k]) if s>0 else max(st,o[k]); return e,x*(1-s*slip)
    if inpos: return e,c[-1]*(1-s*slip)
    return np.nan,np.nan
def prep():
    A=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('data/agg/*.parquet')) if int(f[-12:-8])>=Y0]); A['d']=pd.to_datetime(A.d)
    s=A[(A.o5>5)&(A.av>=1e6)&(A.atr>.5)&(A.rv>=1)].copy(); 
    s=s[((s.o/s.pc-1).abs()<.45)]                       # drop likely split days (prices are unadjusted)
    s['rk']=s.groupby('d').rv.rank(ascending=False,method='first'); s=s[(s.rk<=TOP)&(s.c5!=s.o5)]
    import duckdb; con=duckdb.connect(); con.sql("set memory_limit='3GB'; set threads=2"); con.register('sel',s[['ticker','d']])
    G={}
    for f in sorted(glob.glob('data/orb/*.parquet')):
        if int(f[-12:-8])<Y0: continue
        B=con.sql(f"select b.ticker,b.d::timestamp d,open,high,low,close from '{f}' b join sel on b.ticker=sel.ticker and b.d::date=sel.d::date where ts::time>='09:35' and ts::time<'16:00' order by b.ticker,b.d,ts").df()
        v=B[['open','high','low','close']].values; k=(B.ticker!=B.ticker.shift())|(B.d!=B.d.shift()); st=np.flatnonzero(k.values); en=np.append(st[1:],len(B))
        for i,j in zip(st,en): G[(B.ticker.iat[i],pd.Timestamp(B.d.iat[i]))]=v[i:j]
    out=[]
    for r in s.itertuples():
        q=G.get((r.ticker,pd.Timestamp(r.d)))
        if q is None: continue
        sg=1 if r.c5>r.o5 else -1; out.append((r.d,r.ticker,sg,r.h5 if sg>0 else r.l5,r.atr*.1,r.o5,q))
    print('candidates',len(s),'with minutes',len(out),'days',s.d.nunique()); return out,pd.DatetimeIndex(sorted(A.d.unique()))
def run(out,days,slip,comm=.0035,pess=0):
    rec=[]
    for d,t,s,tr,sd,o5,q in out:
        e,x=sim(q[:,0],q[:,1],q[:,2],q[:,3],tr,sd,s,slip,pess)
        if e!=e: continue
        lev=min(.01/(sd/e),4/TOP*1.0)                    # 1% risk per name, each name capped at 4x/20 = 20% of equity
        rec.append((d,t,s,(s*(x-e)-2*comm)/e,lev,(s*(x-e)-2*comm)/sd))
    T=pd.DataFrame(rec,columns=['d','t','s','ret','lev','R']); r=(T.ret*T.lev).groupby(T.d).sum().reindex(days).fillna(0); return T,r
if __name__=='__main__':
    out,days=prep(); rows=[]; keep={}
    for pess in(0,1):
        for slip in(0,.0002,.0005,.001):
            T,r=run(out,days,slip,pess=pess); keep[pess,slip]=(T,r)
            for nm,a,b in(('2007-2015',None,'2015'),('2016-2023 (paper period)','2016','2023'),('2024-Mar26 (after publication)','2024',None)):
                q=r.loc[a:b]
                if not len(q): continue
                u=T[(T.d>=q.index[0])&(T.d<=q.index[-1])]; e=(1+q).cumprod()
                rows.append(('entry bar can stop out' if pess else 'neutral',slip*1e4,nm,len(u),round((u.R>0).mean()*100,1),round(u.R.mean(),3),round(100*(e.iloc[-1]**(252/len(q))-1),1),round(q.mean()/q.std()*252**.5,2),round(100*(e/e.cummax()-1).min(),1)))
    X=pd.DataFrame(rows,columns=['fill model','slip bps/side','period','trades','win%','avg R','CAGR%','Sharpe','MaxDD%']); X.to_csv('data/sip_table.csv',index=False); print(X.to_string())
    pd.to_pickle(keep,'data/sip.pkl')
