"""Offline integration tests. Only API responses and clock are substituted.
Run: python3 validation/test_cycle.py --report validation/results
Never reads or writes the production runtime; all portfolios use TemporaryDirectory.
"""
import argparse, copy, datetime, hashlib, json, math, os, pathlib, sqlite3, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase3'))
import suivi as s
BASE=1767225600  # 2026-01-01 UTC, synthetic market, not forward-test dates
CFG,ENGINE=s.frozen()
SPEC=next(x['spec'] for x in json.loads((s.P/'frozen/selection.json').read_text())['screen'] if x['pair']=='HYPEUSD')
INITIAL=CFG['reference_capital_cad']/json.loads((s.P/'frozen/selection.json').read_text())['fx']
RESULTS={}

def rows(kind):
    data=[]
    for i in range(151):
        c=20+i*.2;data.append([BASE+i*s.STEP,c,c+.3,c-.3,c,c,1000.,100])
    tail=([(50.2,50.6,50.,50.3),(50.4,50.8,50.2,50.5),(50.6,51.,50.4,50.7),(44.,44.5,43.5,44.)] if kind=='loss' else
          [(50.2,50.6,50.,50.3),(50.4,54.3,50.2,54.),(54.,58.3,53.8,58.),(58.,62.3,57.8,62.),(60.,60.3,54.,55.)])
    for o,h,l,c in tail:data.append([BASE+len(data)*s.STEP,o,h,l,c,c,1000.,100])
    return data

def worker(root,kind,n,crash):
    data=rows(kind)[:n];now=data[-1][0]+s.STEP+120
    current=[data[-1][0]+s.STEP]+data[-1][1:]
    def fake_api(endpoint,root,run):
        payload=({'unixtime':now} if endpoint=='Time' else {'HYPEUSD':data+[current],'last':current[0]} if endpoint.startswith('OHLC') else {'HYPEUSD':SPEC})
        raw=root/'raw';raw.mkdir(exist_ok=True);(raw/(run+'_'+endpoint.split('?')[0]+'.json')).write_text(json.dumps({'error':[],'result':payload}))
        return payload
    captured=[];original=s.advance
    def observed(st,r,signal,indicator,spec,cfg):
        before=copy.deepcopy(st);rec=original(st,r,signal,indicator,spec,cfg)
        captured.append({'bar':r,'before':before,'after':copy.deepcopy(st),'record':copy.deepcopy(rec)})
        if crash=='before_commit':os._exit(78)
        return rec
    with mock.patch.object(s,'api',side_effect=fake_api),mock.patch.object(s.time,'time',return_value=now),mock.patch.object(s,'advance',side_effect=observed),mock.patch.object(sys,'argv',['suivi.py','--state-dir',str(root)]):
        rc=s.main()
    (root/'trace.json').write_text(json.dumps(captured,indent=2))
    if crash=='after_commit':os._exit(77)
    return rc

def read(root):
    with sqlite3.connect(root/'paper.sqlite') as db:
        state=json.loads(db.execute('select body from state').fetchone()[0]);events=list(db.execute('select id,body from events order by rowid'));runs=list(db.execute('select id,body from runs order by rowid'))
        assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
    assert json.loads((root/'etat.json').read_text())['portfolio']==state
    assert [json.loads(b) for _,b in events]==[json.loads(l) for l in (root/'journal.jsonl').read_text().splitlines()]
    return state,events,runs

def invoke(root,kind,n,crash='none'):
    result=subprocess.run([sys.executable,__file__,'--worker',str(root),kind,str(n),crash],capture_output=True,text=True)
    assert result.returncode==({'after_commit':77,'before_commit':78}.get(crash,0)),result.stdout+result.stderr
    return json.loads((root/'trace.json').read_text()) if crash!='before_commit' else []

def financial(st):return {k:v for k,v in st.items() if k not in ['last_success','processed_this_run']}

def ledger(root,kind):
    trace=[];invoke(root,kind,150)
    for n in range(151,len(rows(kind))+1):trace+=invoke(root,kind,n)
    return trace,read(root)

def balance(trace,st):
    buys=[(x,e) for x in trace for e in x['record']['events'] if e['type']=='BUY'];sells=[(x,e) for x in trace for e in x['record']['events'] if e['type']=='SELL']
    assert len(buys)==len(sells)==1
    bx,b=buys[0];sx,e=sells[0];q=b['qty'];buy_ref=bx['bar'][1]
    sell_ref=sx['bar'][1] if e['reason'] in ['gap_stop','signal_temps'] else min(sx['bar'][1],sx['before']['position']['stop'])
    # Independent reconciliation for the quantity actually traded (not a second sizing model).
    gross=q*(sell_ref-buy_ref);fees=b['fee_usd']+e['fee_usd'];slippage=q*((b['price']-buy_ref)+(sell_ref-e['price']));net=gross-fees-slippage
    assert math.isclose(b['price'],buy_ref*1.001,abs_tol=1e-10)
    assert math.isclose(e['price'],sell_ref*.999,abs_tol=1e-10)
    assert math.isclose(fees,.008*q*(b['price']+e['price']),abs_tol=1e-10)
    assert math.isclose(net,e['pnl_usd'],abs_tol=1e-10)
    assert math.isclose(st['cash'],INITIAL+net,abs_tol=1e-10)
    step=10**(-SPEC['lot_decimals']);assert q*b['price']*1.008<=INITIAL+1e-10 and (q+step)*b['price']*1.008>INITIAL
    for x in trace:
        p=x['after']['position'];expected=x['after']['cash']+(p['qty']*x['bar'][4]*.999*.992 if p else 0)
        assert math.isclose(x['after']['equity'],expected,abs_tol=1e-10)
        if p and x['before']['position']:assert p['stop']>=x['before']['position']['stop']
    return dict(initial=INITIAL,final=st['cash'],gross=gross,fees=fees,slippage=slippage,net=net,return_pct=100*net/INITIAL,quantity=q,exit_reason=e['reason'])

class CycleTests(unittest.TestCase):
    def test_A_loss(self):self.complete('A','loss',False)
    def test_B_profit(self):self.complete('B','win',True)
    def complete(self,key,kind,positive):
        with tempfile.TemporaryDirectory(prefix='CRYPTOS_TEST_') as t:
            trace,(st,events,runs)=ledger(pathlib.Path(t),kind)
            self.assertIsNone(st['position']);self.assertEqual(st['trades'],1)
            b=balance(trace,st);self.assertEqual(b['net']>0,positive)
            self.assertEqual(b['exit_reason'],'stop' if positive else 'gap_stop')
            data=rows(kind);ind=ENGINE.indicators(data);sig=ENGINE.signals(data,ind,CFG['family'],CFG['variant'])
            reference=ENGINE.simulate(data,ind,sig,SPEC,data[151][0],data[-1][0]+s.STEP,INITIAL,240)
            self.assertEqual(len(reference['operations']),1)
            self.assertAlmostEqual(reference['operations'][0]['pnl_usd'],b['net'],places=10)
            self.assertEqual(len(reference['curve'])-1,len(trace))
            for (_,value),point in zip(reference['curve'][1:],trace):self.assertAlmostEqual(value,point['after']['equity'],places=10)
            self.assertGreaterEqual(sum(x['after']['position'] is not None for x in trace),3)
            RESULTS[key]={'status':'PASS','trace':trace,'balance':b,'events':[json.loads(v) for _,v in events],'attempts':len(runs)}
    def test_C_interruption(self):
        with tempfile.TemporaryDirectory(prefix='CRYPTOS_TEST_') as t:
            root=pathlib.Path(t);invoke(root,'win',150);trace=invoke(root,'win',152,'after_commit');st,events,_=read(root)
            self.assertIsNotNone(st['position']);before=copy.deepcopy(st)
            self.assertEqual(invoke(root,'win',152),[]);resumed=read(root)
            self.assertEqual(financial(before),financial(resumed[0]));self.assertEqual(events,resumed[1])
            # Also terminate during the next uncommitted transaction: SQLite rolls it back.
            invoke(root,'win',153,'before_commit');self.assertEqual(read(root)[1],events);self.assertEqual(financial(read(root)[0]),financial(before))
            for n in range(153,len(rows('win'))+1):trace+=invoke(root,'win',n)
            end=read(root);self.assertEqual(end[0]['trades'],1)
            RESULTS['C']={'status':'PASS','position_before':before['position'],'position_after_restart':resumed[0]['position'],'rollback_verified':True,'balance':balance(trace,end[0]),'trace':trace}
    def test_D_duplicates(self):
        with tempfile.TemporaryDirectory(prefix='CRYPTOS_TEST_') as t:
            root=pathlib.Path(t);invoke(root,'loss',150);trace=invoke(root,'loss',152)
            first=read(root)
            for _ in range(3):self.assertEqual(invoke(root,'loss',152),[]);self.assertEqual(read(root)[1],first[1]);self.assertEqual(financial(read(root)[0]),financial(first[0]))
            for n in range(153,len(rows('loss'))+1):trace+=invoke(root,'loss',n)
            last=read(root)
            for _ in range(3):self.assertEqual(invoke(root,'loss',len(rows('loss'))),[]);self.assertEqual(read(root)[1],last[1]);self.assertEqual(financial(read(root)[0]),financial(last[0]))
            RESULTS['D']={'status':'PASS','replays_at_entry':3,'replays_after_exit':3,'events_unchanged':True,'balance':balance(trace,last[0]),'trace':trace}
    def test_E_catchup(self):
        with tempfile.TemporaryDirectory(prefix='CRYPTOS_TEST_') as t:
            root=pathlib.Path(t);seq=root/'sequential';batch=root/'batch'
            expected_trace,expected=ledger(seq,'win');invoke(batch,'win',150)
            trace=invoke(batch,'win',len(rows('win')));actual=read(batch)
            self.assertEqual(financial(actual[0]),financial(expected[0]))
            self.assertEqual([k for k,_ in actual[1]],[k for k,_ in expected[1]])
            for (_,a),(_,b) in zip(actual[1],expected[1]):
                a=json.loads(a);b=json.loads(b)
                for x in (a,b):x.pop('recorded_at',None);x.pop('late_replay',None)
                self.assertEqual(a,b)
            self.assertEqual([x['bar'][0] for x in trace],sorted(x['bar'][0] for x in trace))
            RESULTS['E']={'status':'PASS','processed_in_one_run':actual[0]['processed_this_run'],'equals_sequential':True,'balance':balance(trace,actual[0]),'trace':trace}

def report(dest):
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'results.json').write_text(json.dumps(RESULTS,indent=2)+'\n')
    (dest/'fixtures.json').write_text(json.dumps({'label':'SYNTHETIC_TEST_ONLY','loss':rows('loss'),'win':rows('win'),'spec':SPEC},indent=2)+'\n')
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [s.P/'suivi.py',*sorted((s.P/'frozen').glob('*'))] if p.is_file()}
    (dest/'engine_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    lines=['# Validation isolée du cycle HYPE/USD','', 'Données entièrement synthétiques, janvier 2026 UTC. Aucun portefeuille de production utilisé. Aucun appel réseau. Aucun signal substitué : les bougies ascendantes satisfont naturellement V2. Les seuls remplacements sont les réponses API publiques et l’horloge. `suivi.main`, `closed`, `process`, `advance`, SQLite et les exports réels sont exécutés dans des processus distincts.','', '## Règles vérifiées','', 'V2 : cassure des 30 clôtures, MA20 > MA60, cours > MA120, pente MA60 positive, efficacité > 0,25, volume ≥ 0,8 × moyenne20. ATR14, trailing 3,5 ATR, stop borné 3–15 %, durée maximale 90 bougies, sortie sous MA60 et priorité au gap sous stop. Frais 0,8 % par côté, glissement 0,1 % par côté ; quantité arrondie vers le bas selon la paire et minima contrôlés. Aucun de ces paramètres n’est modifié.','', '## Bilan fictif en USD','', '| Scénario | Résultat | Initial | Final | Brut hors coûts | Frais | Glissement | Net | Rendement |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in sorted(RESULTS.items()):
        b=v['balance'];lines.append(f"| {k} | PASS | {b['initial']:.8f} | {b['final']:.8f} | {b['gross']:.8f} | {b['fees']:.8f} | {b['slippage']:.8f} | {b['net']:.8f} | {b['return_pct']:.4f} % |")
    lines+=['','Chaque scénario est un portefeuille indépendant. C/E réutilisent le scénario gagnant ; D réutilise le perdant. Ne pas additionner leurs bénéfices. Le brut et le glissement sont décomposés à quantité réellement exécutée constante. Le glissement comprend achat et vente ; les frais sont appliqués aux prix après glissement.','', '## Preuves techniques','', '- A/B : un achat et une vente, position conservée sur plusieurs bougies, stop réel, frais et quantité vérifiés indépendamment ; exports relus depuis SQLite.','- C : arrêt brutal du processus après achat validé, reprise sans perte de position ; second arrêt au milieu de la transaction suivante et rollback vérifié.','- D : trois répétitions après achat et trois après vente ; état financier et événements strictement identiques, seules les tentatives de collecte s’ajoutent.','- E : rattrapage de cinq bougies en une exécution ; même état et mêmes opérations que cinq traitements séquentiels. Seuls recorded_at et late_replay diffèrent normalement.','']
    for k,v in sorted(RESULTS.items()):
        lines += [f'## Chronologie {k} — TEST UNIQUEMENT','', 'Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).','', '| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |','|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for x in v['trace']:
            st=x['after'];p=st['position'];prev=x['before']['position'];events=x['record']['events'];e=events[0];q=p['qty'] if p else e.get('qty',0);cost=p['cost'] if p else (prev['cost'] if prev else 0);value=st['equity']-st['cash'];latent=value-p['cost'] if p else 0;fees=sum(e.get('fee_usd',0) for e in events);slip=0
            for ev in events:
                if ev['type']=='BUY':slip+=ev['qty']*(ev['price']-x['bar'][1])
                if ev['type']=='SELL':slip+=ev['qty']*(ev['price']/.999-ev['price'])
            label=e['type']+('/'+e['reason'] if 'reason' in e else '')
            lines.append(f"| {s.iso(x['bar'][0]+s.STEP)} | {x['bar'][4]:.4f} | {label} | {e.get('price',0):.6f} | {q:.8f} | {cost:.8f} | {fees:.8f} | {slip:.8f} | {st['cash']:.8f} | {value:.8f} | {st['equity']:.8f} | {st['realized']:.8f} | {latent:.8f} | {p['stop'] if p else '—'} |")
    lines+=['','## Portée et limites','', 'Aucun défaut du moteur révélé par ces scénarios ; aucune correction de production nécessaire. Ce contrôle ne couvre pas tous les risques réseau/disque, les durées extrêmes, ni chaque chemin de sortie. Les tests existants complètent la causalité, les minima et les erreurs de données. Les stops sont simulés sur OHLC, pas sur carnet réel. Les résultats synthétiques prouvent un fonctionnement technique, pas la rentabilité de V2.','', 'Reproduction : `python3 validation/test_cycle.py --report /tmp/cryptos-cycle-results` puis `python3 -m unittest discover -s phase3 -p "test_*.py"`. Les bases sont temporaires et supprimées après tests ; results.json conserve les états avant/après et les opérations, fixtures.json les données complètes, engine_hashes.json les empreintes.']
    (dest/'RAPPORT.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    if '--worker' in sys.argv:sys.exit(worker(pathlib.Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]),sys.argv[5]))
    ap=argparse.ArgumentParser();ap.add_argument('--report',type=pathlib.Path,default=ROOT/'validation/results');args=ap.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CycleTests))
    if result.wasSuccessful():report(args.report)
    sys.exit(not result.wasSuccessful())
