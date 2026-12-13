import copy,json,pathlib,tempfile,unittest
import suivi as s
class Tests(unittest.TestCase):
 def setUp(self):
  self.cfg,self.m=s.frozen();self.rows=json.loads((s.P/'fixtures/HYPEUSD_240_merged.json').read_text());self.spec=next(x['spec'] for x in json.loads((s.P/'frozen/selection.json').read_text())['screen'] if x['pair']=='HYPEUSD');self.initial=50/1.44039
 def state(self):return dict(initial=self.initial,cash=self.initial,equity=self.initial,peak=self.initial,drawdown=0,realized=0,trades=0,position=None)
 def test_full_history_matches_original_every_bar(self):
  ind=self.m.indicators(self.rows);sig=self.m.signals(self.rows,ind,'tendance_filtree',2);st=self.state();curve=[]
  for i in range(121,len(self.rows)):curve.append(s.advance(st,self.rows[i],sig[i-1],ind[i],self.spec,self.cfg)['equity_usd'])
  ref=self.m.simulate(self.rows,ind,sig,self.spec,self.rows[121][0],self.rows[-1][0]+s.STEP,self.initial,240)
  for a,b in zip(curve,[v for _,v in ref['curve'][1:]]):self.assertAlmostEqual(a,b,places=10)
  self.assertEqual(len(curve),len(ref['curve'])-1)
 def test_no_lookahead(self):
  a=self.m.signals(self.rows,self.m.indicators(self.rows),'tendance_filtree',2)
  for n in (150,300,800):self.assertEqual(a[:n],self.m.signals(self.rows[:n],self.m.indicators(self.rows[:n]),'tendance_filtree',2))
 def test_idempotence_restart_gap_revision(self):
  with tempfile.TemporaryDirectory() as t:
   db=s.connect(pathlib.Path(t));rows=self.rows[:150];now=rows[-1][0]+s.STEP+120
   st=s.process(db,rows,now,self.spec,self.cfg,self.m);self.assertEqual(st['trades'],0)
   future=self.rows[:154];now=future[-1][0]+s.STEP+120
   s.process(db,future,now,self.spec,self.cfg,self.m);count=db.execute('select count(*) from events').fetchone()[0];db.close();db=s.connect(pathlib.Path(t))
   s.process(db,future,now,self.spec,self.cfg,self.m);self.assertEqual(count,db.execute('select count(*) from events').fetchone()[0])
   bad=copy.deepcopy(future);bad[10][6]+=1
   with self.assertRaises(ValueError):s.process(db,bad,now,self.spec,self.cfg,self.m)
   with self.assertRaises(ValueError):s.process(db,self.rows[160:290],self.rows[289][0]+s.STEP,self.spec,self.cfg,self.m)
   self.assertEqual(count,db.execute('select count(*) from events').fetchone()[0]);db.close()
 def test_partial_and_gap(self):
  rows=self.rows[:150];payload={'HYPEUSD':rows,'last':0};out=s.closed(payload,rows[-1][0]+100);self.assertEqual(out[-1],rows[-2])
  with self.assertRaises(ValueError):s.closed({'HYPEUSD':rows[:80]+rows[81:],'last':0},rows[-1][0]+100)
 def test_minimum_gap_stop_and_costs(self):
  st=self.state();sig=dict(entry=True,exit=False,stopdist=5,trail=3.5,hold=90);a={'atr':1};r=[0,50,51,49,50,0,100,1]
  spec=dict(self.spec,ordermin='10000');rec=s.advance(st,r,sig,a,spec,self.cfg);self.assertEqual(rec['events'][0]['reason'],'minimum_order')
  s.advance(st,r,sig,a,self.spec,self.cfg);p=copy.deepcopy(st['position']);self.assertAlmostEqual(p['entry'],50.05)
  rec=s.advance(st,[s.STEP,40,42,39,41,0,100,1],sig,a,self.spec,self.cfg);self.assertEqual(rec['events'][0]['reason'],'gap_stop');self.assertIsNone(st['position']);self.assertAlmostEqual(rec['events'][0]['price'],39.96)
if __name__=='__main__':unittest.main(verbosity=2)
