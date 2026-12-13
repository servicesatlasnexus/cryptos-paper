"""Kraken spot research. Offline by default; Python standard library only."""
import json,pathlib,math,statistics,random,datetime
P=pathlib.Path(__file__).resolve().parent
FAMILIES=['range','moyenne','tendance_filtree','adaptative','momentum_lent']
def iso(t):return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
def mean(v):return sum(v)/len(v) if v else 0.
def indicators(rows):
 out=[];cs=[r[4] for r in rows]
 for j,r in enumerate(rows):
  if j<120:out.append(None);continue
  c=cs[j];win=cs[j-19:j+1];sd=statistics.pstdev(win);moves=[cs[k]-cs[k-1] for k in range(j-13,j+1)]
  up=sum(max(0,a) for a in moves);down=sum(max(0,-a) for a in moves);rsi=100*up/(up+down) if up+down else 50
  atr=mean([max(rows[k][2]-rows[k][3],abs(rows[k][2]-cs[k-1]),abs(rows[k][3]-cs[k-1])) for k in range(j-13,j+1)])
  variation=sum(abs(cs[k]-cs[k-1]) for k in range(j-19,j+1));er=abs(c-cs[j-20])/variation if variation else 0
  ma={n:mean(cs[j-n+1:j+1]) for n in [20,50,60,120]};old60=mean(cs[j-69:j-9]);slope=ma[60]/old60-1
  regime='haussier' if c>ma[120] and slope>0 else ('baissier' if c<ma[120] and slope<-.015 else 'lateral')
  out.append(dict(c=c,ma=ma,z=(c-ma[20])/sd if sd else 0,rsi=rsi,atr=atr,er=er,slope=slope,regime=regime,ret60=c/cs[j-60]-1,volume=r[6],volmean=mean([a[6] for a in rows[j-19:j+1]])))
 return out

def signals(rows,ind,family,variant):
 out=[]
 for j,a in enumerate(ind):
  if a is None:out.append(None);continue
  c=a['c'];atr=a['atr'];ma=a['ma'];reg=a['regime'];v=variant;kind=family
  if family=='adaptative':kind='tendance_filtree' if reg=='haussier' else ('moyenne' if reg=='lateral' and a['er']<.3 else 'cash')
  entry=False;target=None;trail=None;hold=30;stopdist=max(.025*c,min(.12*c,2.5*atr));exit_signal=False
  if kind=='range':
   n=[30,40,60][v];support=min(r[3] for r in rows[j-n+1:j+1]);resistance=max(r[2] for r in rows[j-n+1:j+1]);width=resistance-support
   target=resistance-.15*width;stopdist=max(.025*c,min(.12*c,c-support+atr));hold=n//2
   entry=a['er']<[.2,.25,.3][v] and abs(a['slope'])<.03 and c<=support+.2*width and a['rsi']<45 and target/c-1>.04
   exit_signal=c>=target or a['er']>.55
  elif kind=='moyenne':
   target=ma[20];hold=[10,20,30][v];entry=a['z']<-[1.5,2,2.5][v] and a['rsi']<35 and c>ma[120]*.85 and target/c-1>.025
   exit_signal=c>=ma[20]
  elif kind=='tendance_filtree':
   n=[10,20,30][v];entry=c>max(r[4] for r in rows[j-n:j]) and ma[20]>ma[60] and c>ma[120] and a['slope']>0 and a['er']>.25 and a['volume']>=.8*a['volmean']
   trail=[2.5,3,3.5][v];stopdist=max(.03*c,min(.15*c,trail*atr));hold=90;exit_signal=c<ma[60]
  elif kind=='momentum_lent':
   entry=ma[50]>ma[120] and c>ma[120] and a['ret60']>[0,.03,.06][v];trail=[3,4,5][v];stopdist=max(.04*c,min(.18*c,3*atr));hold=180;exit_signal=c<ma[50]
  else:exit_signal=True
  # Adaptive regime switching closes a held position on a bearish classification.
  if family=='adaptative' and reg=='baissier':exit_signal=True
  out.append(dict(entry=entry,target=target,stopdist=stopdist,trail=trail,hold=hold,exit=exit_signal,regime=reg,atr=atr))
 return out

def metrics(curve,trades,initial):
 peak=initial;dd=0
 for _,v in curve:peak=max(peak,v);dd=max(dd,1-v/peak)
 wins=sum(max(0,t['pnl_usd']) for t in trades);losses=-sum(min(0,t['pnl_usd']) for t in trades)
 return dict(net_pct=(curve[-1][1]/initial-1)*100,win_pct=100*sum(t['pnl_usd']>0 for t in trades)/len(trades) if trades else None,profit_factor=wins/losses if losses else None,pf_status='finite' if losses else ('no_losses' if trades else 'no_trades'),drawdown_pct=dd*100,trades=len(trades),avg_trade_pct=mean([t['return_pct'] for t in trades]) if trades else None,avg_pnl_usd=mean([t['pnl_usd'] for t in trades]) if trades else None,avg_duration_days=mean([t['duration_days'] for t in trades]) if trades else None,final_usd=curve[-1][1])

def simulate(rows,ind,sigs,spec,start,end,initial,interval,fee=.008,slip=.001,maker=False,penetration=.001,delay=0):
 cash=initial;position=None;trades=[];curve=[(start,initial)];unfilled=0;rejected=0;ambiguous=0
 def close(price,t,reason):
  nonlocal cash,position
  proceeds=position['qty']*price*(1-fee);pnl=proceeds-position['cost'];cash+=proceeds
  trades.append(dict(entry=iso(position['time']),exit=iso(t),entry_timestamp=position['time'],exit_timestamp=t,entry_price=position['entry'],exit_price=price,qty=position['qty'],cost_usd=position['cost'],proceeds_usd=proceeds,pnl_usd=pnl,return_pct=100*pnl/position['cost'],duration_days=(t-position['time'])/86400,reason=reason,regime=position['regime']))
  position=None
 for i,r in enumerate(rows):
  t,o,h,l,c,_,vol,count=r
  if not start<=t<end:continue
  si=i-1-delay;s=sigs[si] if si>=0 else None; sold=False;just_entered=False
  if position:
   # Stops active before open take precedence over planned signal exits.
   if o<=position['stop']:close(o*(1-slip),t,'gap_stop');sold=True
   elif s and (s['exit'] or i-position['index']>=position['hold']):close(o*(1-slip),t,'signal_temps');sold=True
  if position is None and not sold and s and s['entry']:
   if maker:
    tick=float(spec['tick_size']);limit=math.floor(rows[si][4]*.995/tick)*tick
    if o<=limit or l>limit*(1-penetration):unfilled+=1;curve.append((t+interval*60,cash));continue
    entry=limit;entryfee=.004
   else:entry=o*(1+slip);entryfee=fee
   tick=float(spec['tick_size']);target=math.ceil(s['target']/tick)*tick if s['target'] is not None else None;stop=math.floor((entry-s['stopdist'])/tick)*tick
   if target is not None and target<=entry*1.02:rejected+=1;curve.append((t+interval*60,cash));continue
   step=10**(-spec['lot_decimals']);qty=math.floor(cash/(entry*(1+entryfee))/step)*step
   if qty<float(spec['ordermin']) or qty*entry<float(spec['costmin']):rejected+=1;curve.append((t+interval*60,cash));continue
   cost=qty*entry*(1+entryfee);cash-=cost
   position=dict(qty=qty,entry=entry,cost=cost,stop=max(stop,entry*.7),target=target,trail=s['trail'],hold=s['hold'],index=i,time=t,regime=s['regime'],peak=entry);just_entered=True
  if position:
   hitstop=l<=position['stop'];hittarget=position['target'] is not None and h>=position['target']
   if hitstop and hittarget:ambiguous+=1
   if hitstop:close(min(o,position['stop'])*(1-slip),t+interval*60,'stop')
   elif hittarget and not (maker and just_entered):close(position['target']*(1-slip),t+interval*60,'tp')
   elif position['trail'] is not None and ind[i] is not None:
    # Highest close, not high: avoids inventing a within-bar event sequence.
    position['peak']=max(position['peak'],c)
    position['stop']=max(position['stop'],math.floor((position['peak']-position['trail']*ind[i]['atr'])/float(spec['tick_size']))*float(spec['tick_size']))
  curve.append((t+interval*60,cash+(position['qty']*c*(1-slip)*(1-fee) if position else 0)))
 if position:
  r=next(r for r in reversed(rows) if start<=r[0]<end);close(r[4]*(1-slip),r[0]+interval*60,'fin_fenetre');curve[-1]=(curve[-1][0],cash)
 return dict(**metrics(curve,trades,initial),curve=curve,operations=trades,unfilled=unfilled,rejected=rejected,ambiguous=ambiguous)

def buyhold(rows,spec,start,end,initial,interval):
 rr=[r for r in rows if start<=r[0]<end];entry=rr[0][1]*1.001;qty=math.floor(initial/(entry*1.008)*10**spec['lot_decimals'])/10**spec['lot_decimals'];cash=initial-qty*entry*1.008
 if qty<float(spec['ordermin']) or qty*entry<float(spec['costmin']):return dict(net_pct=0,drawdown_pct=0)
 curve=[(start,initial)]+[(r[0]+interval*60,cash+qty*r[4]*.999*.992) for r in rr]
 return metrics(curve,[],initial)

def stitch(runs,initial):
 curve=[];trades=[]
 for r in runs:curve+=r['curve'];trades+=r['operations']
 return dict(**metrics(curve,trades,initial),curve=curve,operations=trades,unfilled=sum(r['unfilled'] for r in runs),rejected=sum(r['rejected'] for r in runs),ambiguous=sum(r['ambiguous'] for r in runs))

def bootstrap(curve,seed,iterations=1999):
 # One observation per UTC day, including idle days.
 days={}
 for t,v in curve:days[int(t)//86400]=v
 vals=list(days.values());rets=[math.log(vals[i]/vals[i-1]) for i in range(1,len(vals))];n=len(rets)
 if not n or all(abs(r)<1e-14 for r in rets):return dict(p=1.,low_mean_daily=0,high_mean_daily=0,n=n)
 avg=mean(rets);rng=random.Random(seed);samples=[]
 for _ in range(iterations):
  k=rng.randrange(n);total=0
  for j in range(n):
   if rng.random()<.1:k=rng.randrange(n)
   else:k=(k+1)%n
   total+=rets[k]
  samples.append(total/n)
 # Null-centered one-sided test H0 expected daily log return <= 0.
 p=(1+sum(s-avg>=avg for s in samples))/(iterations+1);samples.sort()
 return dict(p=p,low_mean_daily=samples[int(.025*iterations)],high_mean_daily=samples[int(.975*iterations)],n=n)
