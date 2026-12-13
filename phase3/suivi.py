"""Paper-only closed-bar forward simulator. No authenticated/private API."""
import fcntl
import argparse, datetime as dt, hashlib, importlib.util, json, math, pathlib, sqlite3, time, urllib.request, uuid
P=pathlib.Path(__file__).resolve().parent
STEP=14400

def iso(t): return dt.datetime.fromtimestamp(t,dt.timezone.utc).isoformat()
def frozen():
    for name, digest in json.loads((P/'frozen/manifest.json').read_text()).items():
        if hashlib.sha256((P/'frozen'/name).read_bytes()).hexdigest()!=digest: raise ValueError('Frozen file changed: '+name)
    cfg=json.loads((P/'frozen/configuration_prospective.json').read_text())
    if hashlib.sha256((P/'frozen/moteur.py').read_bytes()).hexdigest()!=cfg['rules_sha256']: raise ValueError('Engine hash mismatch')
    sp=importlib.util.spec_from_file_location('frozen_engine',P/'frozen/moteur.py'); m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
    return cfg,m

def connect(root):
    root.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(root/'paper.sqlite',timeout=60)
    db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA synchronous=FULL')
    db.executescript('CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT); CREATE TABLE IF NOT EXISTS bars(t INTEGER PRIMARY KEY,body TEXT); CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,body TEXT); CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,body TEXT);')
    return db

def api(endpoint,root,run):
    if endpoint not in ('Time','OHLC?pair=HYPEUSD&interval=240','AssetPairs?pair=HYPEUSD'): raise ValueError('Public endpoint not allowed')
    for attempt in range(3):
        try:
            req=urllib.request.Request('https://api.kraken.com/0/public/'+endpoint,headers={'User-Agent':'CRYPTOS-paper-phase3/1'})
            raw=urllib.request.urlopen(req,timeout=25).read()
            dest=root/'raw';dest.mkdir(exist_ok=True);(dest/(run+'_'+endpoint.split('?')[0]+'.json')).write_bytes(raw)
            obj=json.loads(raw)
            if obj['error']: raise ValueError(str(obj['error']))
            return obj['result']
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)

def closed(payload,now):
    raw=next(v for k,v in payload.items() if k!='last')
    rows=[[int(r[0])]+[float(v) for v in r[1:7]]+[int(r[7])] for r in raw[:-1] if int(r[0])+STEP<=now]
    if len(rows)<121: raise ValueError('Insufficient warmup')
    for i,r in enumerate(rows):
        if not all(math.isfinite(v) for v in r) or r[0]%STEP or not 0<r[3]<=min(r[1],r[4])<=max(r[1],r[4])<=r[2] or r[6]<0 or r[7]<0: raise ValueError('Invalid candle')
        if i and r[0]-rows[i-1][0]!=STEP: raise ValueError('Candle gap/duplicate')
    if now-(rows[-1][0]+STEP)>STEP: raise ValueError('Stale market data')
    return rows

def advance(st,r,s,a,spec,cfg):
    t,o,h,l,c,*_=r; fee=cfg['fee_taker'];slip=cfg['slippage'];tick=float(spec['tick_size']);events=[];sold=False
    def close(price,reason,eventtime):
        nonlocal sold
        p=st['position'];gross=p['qty']*price;net=gross*(1-fee);pnl=net-p['cost'];st['cash']+=net;st['realized']+=pnl;st['trades']+=1
        events.append(dict(type='SELL',reason=reason,event_time=iso(eventtime),price=price,qty=p['qty'],fee_usd=gross*fee,pnl_usd=pnl));st['position']=None;sold=True
    p=st['position']
    if p:
        if o<=p['stop']: close(o*(1-slip),'gap_stop',t)
        elif s and (s['exit'] or (t-p['time'])//STEP>=p['hold']): close(o*(1-slip),'signal_temps',t)
    if st['position'] is None and not sold and s and s['entry']:
        entry=o*(1+slip);step=10**(-spec['lot_decimals']);qty=math.floor(st['cash']/(entry*(1+fee))/step)*step
        if spec.get('status','online')!='online': events.append(dict(type='NON_EXECUTION',reason='pair_not_online'))
        elif qty<float(spec['ordermin']) or qty*entry<float(spec['costmin']): events.append(dict(type='NON_EXECUTION',reason='minimum_order'))
        else:
            cost=qty*entry*(1+fee);st['cash']-=cost
            st['position']=dict(qty=qty,entry=entry,cost=cost,stop=max(math.floor((entry-s['stopdist'])/tick)*tick,entry*.7),trail=s['trail'],hold=s['hold'],time=t,peak=entry)
            events.append(dict(type='BUY',event_time=iso(t),price=entry,qty=qty,fee_usd=qty*entry*fee))
    p=st['position']
    if p:
        if l<=p['stop']: close(min(o,p['stop'])*(1-slip),'stop',t+STEP)
        elif a is not None:
            p['peak']=max(p['peak'],c);p['stop']=max(p['stop'],math.floor((p['peak']-p['trail']*a['atr'])/tick)*tick)
    if not events: events.append(dict(type='NON_EXECUTION',reason='position_held' if st['position'] else ('exit_priority' if sold else 'no_entry_signal')))
    p=st['position'];st['equity']=st['cash']+(p['qty']*c*(1-slip)*(1-fee) if p else 0)
    st['peak']=max(st['peak'],st['equity']);st['drawdown']=max(st['drawdown'],1-st['equity']/st['peak']);st['last_bar']=t
    return dict(bar_open=iso(t),bar_close=iso(t+STEP),signal_from=iso(t-STEP),signal=s,events=events,equity_usd=st['equity'],pnl_usd=st['equity']-st['initial'],realized_pnl_usd=st['realized'],drawdown_pct=st['drawdown']*100)

def process(db,rows,now,spec,cfg,m):
    db.execute('BEGIN IMMEDIATE')
    try:
        obj=db.execute('SELECT body FROM state WHERE id=1').fetchone()
        if obj: st=json.loads(obj[0])
        else:
            fx=json.loads((P/'frozen/selection.json').read_text())['fx'];initial=cfg['reference_capital_cad']/fx
            # Start at the next unopened candle: never claim the initialization history as prospective.
            start=(now//STEP+1)*STEP
            st=dict(initial=initial,cash=initial,equity=initial,peak=initial,drawdown=0,realized=0,trades=0,position=None,start=start,last_bar=start-STEP,initialized_at=iso(now))
            db.execute('INSERT INTO events VALUES (?,?)',('init',json.dumps(dict(type='INITIALIZATION',first_execution_bar=iso(start),note='History is warmup only; first signal must close after initialization.'))))
        for r in rows:
            old=db.execute('SELECT body FROM bars WHERE t=?',(r[0],)).fetchone()
            if old and json.loads(old[0])!=r: raise ValueError('Previously closed candle revised: '+iso(r[0]))
            db.execute('INSERT OR IGNORE INTO bars VALUES (?,?)',(r[0],json.dumps(r)))
        allrows=[json.loads(x[0]) for x in db.execute('SELECT body FROM bars ORDER BY t')]
        ind=m.indicators(allrows);sigs=m.signals(allrows,ind,cfg['family'],cfg['variant']);count=0
        for i,r in enumerate(allrows):
            if r[0]<=st['last_bar']: continue
            if r[0]!=st['last_bar']+STEP or i<121: raise ValueError('Unrecoverable history gap; stopped without changing portfolio')
            rec=advance(st,r,sigs[i-1],ind[i],spec,cfg);rec.update(recorded_at=iso(now),late_replay=now-(r[0]+STEP)>600,spec=spec)
            db.execute('INSERT INTO events VALUES (?,?)',(str(r[0]),json.dumps(rec)));count+=1
        st['last_success']=iso(now);st['last_market_close']=iso(rows[-1][0]+STEP)
        st['next_signal']=sigs[-1];st['mode']='PAPER_ONLY';st['processed_this_run']=count
        db.execute('INSERT OR REPLACE INTO state VALUES (1,?)',(json.dumps(st),));db.commit();return st
    except Exception: db.rollback();raise

def atomic(path,text):
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(text);temp.replace(path)
def export(db,root):
    obj=db.execute('SELECT body FROM state WHERE id=1').fetchone();st=json.loads(obj[0]) if obj else None
    runs=[json.loads(r[0]) for r in db.execute('SELECT body FROM runs ORDER BY rowid')];events=[json.loads(r[0]) for r in db.execute('SELECT body FROM events ORDER BY rowid')]
    atomic(root/'etat.json',json.dumps(dict(portfolio=st,last_run=runs[-1] if runs else None),indent=2))
    atomic(root/'journal.jsonl',''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in events))
    lines=['CRYPTOS — PHASE 3 — PAPIER UNIQUEMENT','Dernière tentative : '+json.dumps(runs[-1] if runs else {},ensure_ascii=False),'']
    if st: lines+=['Capital initial USD : %.8f'%st['initial'],'Valeur liquidative USD : %.8f'%st['equity'],'P&L net USD : %.8f'%(st['equity']-st['initial']),'Drawdown maximal de clôture : %.4f %%'%(100*st['drawdown']),'Opérations clôturées : '+str(st['trades']),'Position : '+json.dumps(st['position']),'Première bougie admissible : '+iso(st['start']),'']
    for e in events:
        lines.append(json.dumps(e,ensure_ascii=False))
    atomic(root/'journal.txt','\n'.join(lines)+'\n')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--state-dir',type=pathlib.Path,default=P/'runtime');args=ap.parse_args();root=args.state_dir;root.mkdir(parents=True,exist_ok=True);lock=(root/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX);db=connect(root);run=str(uuid.uuid4());record=dict(id=run,started_at=iso(time.time()),mode='PAPER_ONLY')
    try:
        cfg,m=frozen();now=int(api('Time',root,run)['unixtime']);rows=closed(api('OHLC?pair=HYPEUSD&interval=240',root,run),now);spec=next(iter(api('AssetPairs?pair=HYPEUSD',root,run).values()))
        if abs(now-time.time())>300: raise ValueError('Local/Kraken clock disagreement')
        state=process(db,rows,now,spec,cfg,m);record.update(status='OK',processed=state['processed_this_run'],market_close=state['last_market_close'])
    except Exception as e: record.update(status='ERROR',error=str(e))
    record['finished_at']=iso(time.time());db.execute('INSERT INTO runs VALUES (?,?)',(run,json.dumps(record)));db.commit();export(db,root);print(json.dumps(record));db.close()
    return 0 if record['status']=='OK' else 1
if __name__=='__main__': raise SystemExit(main())
