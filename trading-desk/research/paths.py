"""Minute-by-minute P&L (as % of notional) of each day-trading rule, so a prop firm's trailing drawdown can be applied to open profit too."""
import sys; sys.path.insert(0,'research'); from intraday import *; from numba import njit
def nq():
    x=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('nq/*.parquet'))]); ts=x.timestamp.dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.tz_localize(None)
    x['ts']=ts; x=x.drop_duplicates('ts').sort_values('ts'); x['d']=x.ts.dt.normalize(); x['k']=x.ts.dt.hour*60+x.ts.dt.minute-570; x=x[(x.k>=0)&(x.k<390)]
    G={c:x.pivot(index='d',columns='k',values=c).reindex(columns=range(390)) for c in('open','high','low','close','volume')}
    cal=mcal.get_calendar('NYSE').schedule(str(x.d.min().date()),str(x.d.max().date())); n=((cal.market_close-cal.market_open).dt.total_seconds()/60).astype(int); n.index=pd.to_datetime(n.index)
    days=[d for d in G['close'].index if d in n.index and n[d]==390 and G['close'].loc[d].notna().sum()>330]; c=G['close'].loc[days].ffill(axis=1).bfill(axis=1)
    g={'close':c.values,'volume':G['volume'].loc[days].fillna(0).values}
    for k in('open','high','low'): g[k]=G[k].loc[days].where(G[k].loc[days].notna(),c).values
    g['pc']=G['close'].ffill(axis=1).iloc[:,389].shift(1).loc[days].values; g['div']=np.zeros(len(days)); g['days']=pd.DatetimeIndex(days); return g
@njit
def _path(O,C,up,lo,vw,cost,n0,delay,step):
    N=C.shape[0]; P=np.zeros((N,390)); S=np.zeros(N)
    for i in range(n0,N):
        p=0; e=0.; real=0.
        for k in range(390):
            if k>=step+delay and (k-delay)%step==0:
                j=k-delay-1; px=C[i,j]; t=p
                if p==1 and px<max(up[i,j],vw[i,j]): t=0
                if p==-1 and px>min(lo[i,j],vw[i,j]): t=0
                if px>up[i,j] and px>vw[i,j]: t=1
                elif px<lo[i,j] and px<vw[i,j]: t=-1
                if t!=p:
                    f=O[i,k]
                    if p!=0: real+=p*(f/e-1)-cost; S[i]+=1
                    if t!=0: e=f; real-=cost; S[i]+=1
                    p=t
            P[i,k]=real+(p*(C[i,k]/e-1) if p!=0 else 0.)
        if p!=0: P[i,389]-=cost; S[i]+=1
    return P,S
def noise_path(g,cost,delay=0,step=30):
    O,C,H,L,V=[g[k] for k in('open','close','high','low','volume')]; o=O[:,0]; pc=np.nan_to_num(g['pc'],nan=o[0]); mv=np.abs(C/o[:,None]-1); sig=pd.DataFrame(mv).shift(1).rolling(14).mean().values
    tp=(H+L+C)/3; vw=np.cumsum(tp*V,1)/np.maximum(np.cumsum(V,1),1); return _path(O,C,np.maximum(o,pc)[:,None]*(1+sig),np.minimum(o,pc)[:,None]*(1-sig),vw,cost,15,delay,step)
if __name__=='__main__':
    sh=lambda x:round(x.mean()/x.std()*252**.5,2); out={}
    for nm,g in(('NQ futures',nq()),('QQQ',grid('QQQ')),('SPY',grid('SPY'))):
        d=g['days']
        for dl in(0,1):
            for c in(0,.35e-4,.7e-4):
                P,S=noise_path(g,c,dl); x=pd.Series(P[:,-1],index=d); o=x['2024-05':]
                if c==.35e-4: out[nm,dl]=(d,P)
                print(nm,'delay',dl,'cost bps/side',c*1e4,'| all: %/yr',round(x.mean()*25200,1),'Sh',sh(x),'| May24+: %/yr',round(o.mean()*25200,1),'Sh',sh(o),'t',round(o.mean()/o.std()*len(o)**.5,2),'n',len(o),'| win days%',round(100*(x>0).mean()),'day sd%',round(100*x.std(),2),'worst day%',round(100*x.min(),1),'worst open dip%',round(100*P.min(),1))
        print('  by year',(100*x.groupby(x.index.year).sum()).round(1).to_dict())
    pickle=__import__('pickle'); pickle.dump(out,open('data/paths.pkl','wb'))
