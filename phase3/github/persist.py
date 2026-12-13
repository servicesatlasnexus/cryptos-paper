"""Durable Git snapshot; never force-push or silently initialize a portfolio."""
from contextlib import closing
import argparse, hashlib, json, pathlib, sqlite3, subprocess

def git(root, *args):
    return subprocess.run(['git','-C',str(root),*args],check=True,capture_output=True,text=True).stdout.strip()

def validate(root):
    root=pathlib.Path(root)
    if json.loads((root/'owner.json').read_text()) != {'owner':'github-paper','schema':1}:
        raise ValueError('Wrong state owner')
    dbpath=root/'runtime/paper.sqlite'
    if not dbpath.is_file(): raise ValueError('Missing database: no automatic reset allowed')
    with closing(sqlite3.connect(f'file:{dbpath}?mode=rw',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Corrupt database')
        st=db.execute('SELECT body FROM state WHERE id=1').fetchone()
        if not st or json.loads(st[0]).get('mode')!='PAPER_ONLY': raise ValueError('Missing paper portfolio')

def verify(root):
    validate(root)
    manifest=json.loads((root/'checksums.json').read_text())
    actual=checksums(root)
    if actual!=manifest: raise ValueError('State checksum mismatch')

def checksums(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and '.git' not in p.parts
            and p.name not in ('checksums.json','run.lock') and not p.name.endswith(('-wal','-shm'))}

def seal(root):
    root=pathlib.Path(root);validate(root)
    with closing(sqlite3.connect(root/'runtime/paper.sqlite')) as db:
        result=db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
        if result[0]!=0: raise ValueError('Database is busy')
        db.execute('PRAGMA journal_mode=DELETE')
    (root/'checksums.json').write_text(json.dumps(checksums(root),indent=2)+'\n')

def publish(root):
    root=pathlib.Path(root);seal(root)
    if git(root,'branch','--show-current')!='paper-state': raise ValueError('Wrong branch')
    git(root,'add','--','runtime','owner.json','checksums.json')
    if git(root,'status','--porcelain'):
        git(root,'-c','user.name=cryptos-paper','-c','user.email=cryptos-paper@users.noreply.github.com',
            'commit','-m','Record paper observation')
    # A concurrent writer causes rejection. No merge, force, or old-state overwrite.
    git(root,'push','origin','HEAD:refs/heads/paper-state')
    local=git(root,'rev-parse','HEAD')
    remote=git(root,'ls-remote','origin','refs/heads/paper-state').split()[0]
    if local!=remote: raise ValueError('Remote read-back mismatch')
    return local

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('operation',choices=['verify','seal','publish']);ap.add_argument('root',type=pathlib.Path);a=ap.parse_args()
    result=globals()[a.operation](a.root)
    if result: print(result)
