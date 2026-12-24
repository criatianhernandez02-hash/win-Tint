"""Push real minute-by-minute day paths through a prop firm's rules: test -> funded -> payouts, with fees and repeat attempts.
All dollar rules come from a dict so each firm's verified numbers can be dropped in."""
import numpy as np
from numba import njit
KEYS=['fee','monthly','activation','target','dd','trail','lock','dll','dll_hard','days_eval','cons_eval','dd_f','trail_f','lock_f','dll_f','cons_f','pay_days','qual','buffer','pay_min','pay_max','max_pay','share','split','snap','cushion']
# trail: 0 static, 1 end-of-day, 2 intraday (open profit counts). lock: floor stops rising at start+lock. dll: 0 = none. pay_max may be a flat cap. share: max fraction of profit withdrawable.
DEF=dict(monthly=0,activation=0,dll=0,dll_hard=0,days_eval=1,cons_eval=1.0,dll_f=0,cons_f=1.0,pay_days=5,qual=0,buffer=0,pay_min=0,pay_max=1e9,max_pay=99,share=1.0,split=.9,lock=1e9,lock_f=100,snap=0,cushion=0)
def vec(d):
    m={**DEF,**d}; m.setdefault('dd_f',m['dd']); m.setdefault('trail_f',m['trail']); return np.array([float(m[k]) for k in KEYS])
@njit
def day(path,usd,bal,peak,dd,trail,lock,dll,hard):
    """returns new balance, new peak, alive"""
    floor=min(peak-dd,lock)
    for k in range(path.shape[0]):
        v=bal+path[k]*usd
        if v<=floor: return floor,peak,False
        if dll>0 and path[k]*usd<=-dll:
            if hard>0: return bal-dll,peak,False
            v=bal-dll
            return (floor,peak,False) if v<=floor else (v,peak if trail!=1 else max(peak,v),True)
        if trail==2 and v>peak: peak=v; floor=min(peak-dd,lock)
    v=bal+path[-1]*usd
    if trail==1 and v>peak: peak=v
    return v,peak,True
@njit
def life(P,seq,p,ue,uf,horizon,max_tries):
    """one trader-year (balances are measured from the starting balance = 0). Returns net cash, payouts, tries, funded accounts, first payout day"""
    fee,mon,act,tgt,dd,tr,lk,dll,hard,de,ce,ddf,trf,lkf,dllf,cf,pdays,qual,buf,pmin,pmax,maxp,share,split,snap,cush=p
    cash=0.; pays=0; tries=0; funded=0; first=-1; t=0
    while t<horizon and tries<max_tries:
        tries+=1; cash-=fee; bal=0.; pk=0.; best=0.; n=0; start=t; ok=False
        while t<horizon:
            b0=bal; bal,pk,al=day(P[seq[t]],ue,bal,pk,dd,tr,lk,dll,hard); t+=1; g=bal-b0; 
            if P[seq[t-1]][-1]!=0: n+=1
            if mon>0 and (t-start)%21==0: cash-=fee
            if g>best: best=g
            if not al: break
            if bal>=tgt and n>=de and best<=ce*bal+1e-9: ok=True; break
        if not ok: continue
        funded+=1; cash-=act; bal=0.; pk=0.; best=0.; q=0; cyc=0.; npay=0; since=0
        while t<horizon:
            b0=bal; bal,pk,al=day(P[seq[t]],uf,bal,pk,ddf,trf,lkf,dllf,0); t+=1; g=bal-b0; since+=1; cyc+=g
            if g>best: best=g
            if g>=qual and P[seq[t-1]][-1]!=0: q+=1
            if not al: break
            fl=min(pk-ddf,lkf) if snap==0 else lkf
            room=min(bal-buf,share*bal,pmax,bal-fl-cush)
            if q>=pdays and room>=max(pmin,1.) and cyc>0 and best<=cf*cyc+1e-9:
                bal-=room; cash+=room*split; pays+=1; npay+=1; q=0; cyc=0.; best=0.
                if snap>0: pk=max(pk,lkf+ddf)         # some firms move the floor up to its lock level after a payout
                if first<0: first=t
                if npay>=maxp: break
    return cash,pays,tries,funded,first
@njit
def sims(P,seqs,p,ue,uf,horizon,max_tries):
    o=np.zeros((seqs.shape[0],5))
    for i in range(seqs.shape[0]):
        a,b,c,d,e=life(P,seqs[i],p,ue,uf,horizon,max_tries); o[i,0]=a; o[i,1]=b; o[i,2]=c; o[i,3]=d; o[i,4]=e
    return o
def boot(n,paths,horizon,block=10,seed=1):
    r=np.random.default_rng(seed); s=r.integers(0,n-block,(paths,horizon//block+1)); return (s[:,:,None]+np.arange(block)).reshape(paths,-1)[:,:horizon]
def table(P,plan,notional,ce,cf,paths=4000,horizon=252,tries=12,keep=1.0,seed=1):
    """keep: fraction of the average edge retained (1 as tested, .5 halved, 0 none). Removes the rest evenly across the minutes held."""
    Q=P if keep==1 else P-(1-keep)*P[:,-1].mean()*np.linspace(1/P.shape[1],1,P.shape[1])*(P[:,-1:]!=0)/max((P[:,-1]!=0).mean(),1e-9)
    o=sims(Q,boot(len(Q),paths,horizon,seed=seed),vec(plan),ce*notional,cf*notional,horizon,tries); c=o[:,0]
    return dict(mean_mo=c.mean()/12,median_yr=np.median(c),p_loss=(c<0).mean(),p_12k=(c>=12000).mean(),p_payout=(o[:,1]>0).mean(),payouts=o[:,1].mean(),tests=o[:,2].mean(),worst5=np.percentile(c,5))
if __name__=='__main__':
    # hand-checkable cases
    flat=np.zeros(390); up=np.linspace(0,.01,390); dn=-up; spike=np.concatenate([np.linspace(0,.02,195),np.linspace(.02,.0,195)])
    P=np.array([up,dn,spike]); pl=dict(fee=100,target=1500,dd=2000,trail=2,pay_days=1,buffer=0,lock_f=1e9)
    assert day(up,100000.,0.,0.,2000.,2,1e9,0.,0.)==(1000.,1000.,True) or abs(day(up,100000.,0.,0.,2000.,2,1e9,0.,0.)[0]-1000)<1e-6
    assert not day(spike,150000.,0.,0.,2000.,2,1e9,0.,0.)[2]            # +3000 open profit then back to 0 breaks a 2000 intraday trail
    assert day(spike,150000.,0.,0.,2000.,1,1e9,0.,0.)[2]               # same day survives an end-of-day trail
    assert not day(dn,250000.,0.,0.,2000.,0,1e9,0.,0.)[2]              # -2500 breaks a 2000 static limit
    b=day(dn,150000.,0.,0.,2000.,1,1e9,1000.,0.); assert abs(b[0]+1000)<1e-6 and b[2]       # soft daily limit caps the day at -1000
    c=life(P,np.array([0]*4),vec(pl),100000.,100000.,4,3); assert abs(c[0]-(-100+.9*2000))<1e-6 and c[1]==2 and c[3]==1, c   # pass in 2 days, then two $1000 payouts at 90%
    c=life(P,np.array([1]*6),vec(pl),100000.,100000.,6,2); assert c[0]==-200 and c[1]==0, c                                    # two failed tests cost two fees
    c=life(P,np.array([0]*4),vec({**pl,'lock_f':100,'snap':1,'cushion':500}),100000.,100000.,4,3); assert abs(c[0]-(-100+.9*(400+1000)))<1e-6 and c[1]==2, c   # floor snaps to +100, 500 kept above it
    print('engine checks pass')
