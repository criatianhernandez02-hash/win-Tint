import sys; sys.path.insert(0,'research'); from prop import *; import pickle, itertools
o=pickle.load(open('data/paths.pkl','rb')); d,P=o['NQ futures',1]; P=P[15:]; NOT=2*28000     # one micro Nasdaq contract today; fills one minute late, $1.96/side cost
dq,Q=o['QQQ',1]; Q15=Q[dq>='2015-01-01']; Qs=Q[dq>='2024-05-01']
E50=dict(target=3000,dd=2000,trail=1,dd_f=2000,trail_f=1)
F={'Lucid Flex 50K':(dict(E50,fee=105,cons_eval=.40,lock_f=100,snap=1,pay_days=5,qual=150,pay_min=500,pay_max=2000,share=.5,max_pay=5,split=.9,days_eval=3),0),
 'MyFundedFutures Builder 50K':(dict(E50,fee=107,lock=100,dll=1000,dll_f=1000,lock_f=100,cons_f=.5,pay_days=2,buffer=2100,pay_min=500,pay_max=2000,max_pay=5,split=.8),0),
 'MyFundedFutures Rapid EOD 50K':(dict(E50,fee=137.5,cons_eval=.30,days_eval=4,lock=100,lock_f=100,pay_days=0,buffer=2100,pay_min=500,split=.9),0),
 'Topstep 50K':(dict(E50,fee=49,monthly=1,activation=149,lock=0,cons_eval=.55,days_eval=2,lock_f=0,snap=1,pay_days=5,qual=150,pay_min=125,pay_max=2000,share=.5,split=.9),29*12),
 'Apex 50K EOD (by hand only)':(dict(E50,fee=59.9,activation=139,dll=1000,dll_f=1000,lock_f=100,cons_f=.499,pay_days=5,qual=250,buffer=2100,pay_min=500,pay_max=2000,max_pay=6,split=1.0),0)}
nm=list(F)[int(sys.argv[1])]; plan,extra=F[nm]
res=[]
for ce,cf,cu in itertools.product((1,2,3,4,6),(1,2,3),(500,1000,2000) if plan.get('snap') else (0,)):
    r=table(P,{**plan,'cushion':cu},NOT,ce,cf,paths=1000,keep=.5); res.append((r['mean_mo'],ce,cf,cu))
res.sort(reverse=True); _,ce,cf,cu=res[0]; pl={**plan,'cushion':cu}
print(f'== {nm}: best size on the half-edge case = {ce} micro in the test, {cf} funded, keep ${cu} cushion')
for lab,X,k in(('edge as tested',P,1),('half the edge',P,.5),('no edge',P,0),('QQQ 2015-Sep26, half',Q15,.5),('QQQ since publication, as is',Qs,1)):
    r=table(X,pl,NOT,ce,cf,paths=4000,keep=k,seed=2); print(f"   {lab:30s} avg/mo ${r['mean_mo']-extra/12:6.0f} | median year ${r['median_yr']-extra:6.0f} | lose money {100*r['p_loss']:.0f}% | any payout {100*r['p_payout']:.0f}% | $12k+ {100*r['p_12k']:.1f}% | tests {r['tests']:.1f} | payouts {r['payouts']:.1f} | bad yr ${r['worst5']-extra:.0f}")
