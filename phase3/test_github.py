import json,pathlib,sqlite3,subprocess,tempfile,unittest
from github.persist import verify,seal,publish,git
from github.snapshot import snapshot
import suivi

class PersistenceTests(unittest.TestCase):
 def seed(self,base):
  source=base/'local';source.mkdir();db=suivi.connect(source)
  cfg,m=suivi.frozen();rows=json.loads((suivi.P/'fixtures/HYPEUSD_240_merged.json').read_text())[:150]
  spec=next(x['spec'] for x in json.loads((suivi.P/'frozen/selection.json').read_text())['screen'] if x['pair']=='HYPEUSD')
  suivi.process(db,rows,rows[-1][0]+suivi.STEP+120,spec,cfg,m);db.close()
  dest=base/'state';snapshot(source,dest);return source,dest
 def test_backup_integrity_and_fail_closed(self):
  with tempfile.TemporaryDirectory() as tmp:
   source,dest=self.seed(pathlib.Path(tmp));before=(source/'paper.sqlite').read_bytes();verify(dest)
   (dest/'runtime/journal.txt').write_text('tampered')
   with self.assertRaises(ValueError):verify(dest)
   self.assertEqual(before,(source/'paper.sqlite').read_bytes())
   (dest/'runtime/paper.sqlite').unlink()
   with self.assertRaises(ValueError):verify(dest)
 def test_remote_roundtrip_and_concurrent_push_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=pathlib.Path(tmp);_,dest=self.seed(base);remote=base/'remote.git'
   subprocess.run(['git','init','--bare',str(remote)],check=True,capture_output=True)
   git(dest,'init','-b','paper-state');git(dest,'add','.');git(dest,'-c','user.name=test','-c','user.email=test@example.invalid','commit','-m','seed');git(dest,'remote','add','origin',str(remote));publish(dest)
   other=base/'other';subprocess.run(['git','clone','-b','paper-state',str(remote),str(other)],check=True,capture_output=True);verify(other)
   (other/'runtime/journal.txt').write_text('new writer');publish(other)
   (dest/'runtime/journal.txt').write_text('stale writer')
   with self.assertRaises(subprocess.CalledProcessError):publish(dest)
   self.assertEqual(git(other,'rev-parse','HEAD'),git(dest,'ls-remote','origin','refs/heads/paper-state').split()[0])
 def test_wal_snapshot_contains_committed_state(self):
  with tempfile.TemporaryDirectory() as tmp:
   source,dest=self.seed(pathlib.Path(tmp));db=suivi.connect(source)
   db.execute('INSERT INTO runs VALUES (?,?)',('wal-test',json.dumps({'status':'OK'})));db.commit()
   newer=pathlib.Path(tmp)/'newer';snapshot(source,newer)
   with sqlite3.connect(newer/'runtime/paper.sqlite') as backup:
    self.assertEqual(backup.execute('SELECT count(*) FROM runs WHERE id=?',('wal-test',)).fetchone()[0],1)
   db.close();verify(newer)
if __name__=='__main__':unittest.main()
