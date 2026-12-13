"""Copy the local portfolio consistently, without sharing its writable directory."""
import argparse, fcntl, json, pathlib, shutil, sqlite3, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import suivi
from github.persist import seal

def snapshot(source,dest):
    source=pathlib.Path(source).resolve();dest=pathlib.Path(dest).resolve()
    if dest.exists(): raise ValueError('Destination must not exist')
    if source==dest or source in dest.parents: raise ValueError('Separate destination required')
    with (source/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        dest.mkdir(parents=True);runtime=dest/'runtime';runtime.mkdir()
        src=sqlite3.connect(f'file:{source}/paper.sqlite?mode=ro',uri=True)
        dst=sqlite3.connect(runtime/'paper.sqlite');src.backup(dst);src.close()
        suivi.export(dst,runtime);dst.close()
        if (source/'raw').exists(): shutil.copytree(source/'raw',runtime/'raw')
        (dest/'owner.json').write_text(json.dumps({'owner':'github-paper','schema':1})+'\n')
        (dest/'.gitignore').write_text('*-wal\n*-shm\nrun.lock\n*.tmp\n')
        seal(dest)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source');ap.add_argument('dest');a=ap.parse_args();snapshot(a.source,a.dest)
