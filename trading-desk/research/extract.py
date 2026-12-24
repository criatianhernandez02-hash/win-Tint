"""Stream monthly all-US 1-min bars; keep ETF minutes, daily aggregates, and the top-50 'stocks in play' per day.
Selection for day t uses only days < t plus the 09:30-09:34 bars of day t (known at 09:35)."""
import sys, os, subprocess, duckdb, pandas as pd, time
year=int(sys.argv[1]); os.makedirs('us1m',exist_ok=True)
ETF="('SPY','QQQ','IWM','DIA','TQQQ','SQQQ','UPRO','SPXU','GLD','TLT','XLK','XLF','XLE','SMH','EEM','HYG')"
months=[f'{year-1}-12']+[f'{year}-{m:02d}' for m in range(1,13)]
con=duckdb.connect(); con.sql("set threads=1"); con.sql("set memory_limit='3GB'"); con.sql(f"set temp_directory='us1m/tmp{year}'")
hist=None; orb=[]; aggs=[]
for m in months:
    f=f'us1m/{year}_{m}.parquet'; t=time.time()
    url=f'https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{m}.parquet'
    if subprocess.run(['curl','-sfL','--retry','4','-m','300',url,'-o',f]).returncode: print(m,'missing',flush=True); continue
    con.sql(f"""create or replace temp table b as select ticker, ts::date d, ts, open,high,low,close,volume from
      (select ticker, timezone('America/New_York',timestamp) ts, open,high,low,close,volume from '{f}')
      where ts::time between '09:30' and '16:00' and extract(isodow from ts)<6""")
    if m.startswith(str(year)):
        con.sql(f"copy (select * from b where ticker in {ETF} order by ticker,ts) to 'data/etf1m/{m}.parquet'")
    a=con.sql("""select ticker,d, first(open order by ts) o, max(high) h, min(low) l, last(close order by ts) c, sum(volume) v,
        first(open order by ts) filter (ts::time<'09:35') o5, max(high) filter (ts::time<'09:35') h5, min(low) filter (ts::time<'09:35') l5,
        last(close order by ts) filter (ts::time<'09:35') c5, sum(volume) filter (ts::time<'09:35') v5
        from b where ts::time<'16:00' group by 1,2 having max(close)>=4""").df()
    x=a if hist is None else pd.concat([hist,a]); x=x.sort_values(['ticker','d']).reset_index(drop=True)
    g=x.groupby('ticker'); pc=g.c.shift(1)
    tr=pd.concat([x.h-x.l,(x.h-pc).abs(),(x.l-pc).abs()],axis=1).max(axis=1)
    x['pc']=pc
    for n,s in (('atr',tr),('av',x.v),('av5',x.v5)):
        x[n]=s.groupby(x.ticker).transform(lambda q:q.shift(1).rolling(14,min_periods=10).mean())
    x['rv']=x.v5/x.av5
    cur=x[x.d.isin(a.d.unique())]
    if m.startswith(str(year)):
        aggs.append(cur[(cur.av>=3e5)])
        s=cur[(cur.o5>5)&(cur.av>=1e6)&(cur.atr>.5)&(cur.rv>=1)].copy()
        s['rk']=s.groupby('d').rv.rank(ascending=False,method='first'); s=s[s.rk<=50]
        con.register('sel',s[['ticker','d']]); orb.append(con.sql("select b.* from b join sel using(ticker,d)").df())
    days=sorted(x.d.unique())[-20:]; hist=x[x.d.isin(days)][a.columns]
    os.remove(f); print(m,len(a),round(time.time()-t,1),'s',flush=True)
pd.concat(orb).to_parquet(f'data/orb/{year}.parquet'); pd.concat(aggs).to_parquet(f'data/agg/{year}.parquet'); print('done',year,flush=True)
