"""Encrypted SQLite backup and verified restore, synthetic deployments only.
Key: exactly 32 random bytes in a private file, managed separately from backup.
Restore never overwrites an existing database; sessions are revoked.
"""
import argparse, os, sqlite3, tempfile, secrets
from contextlib import closing
from pathlib import Path
from backup import backup
MAGIC=b'SKEDIO-BACKUP-1\n'
MAX=256*1024*1024

def private_write(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    except Exception:
        Path(path).unlink(missing_ok=True);raise

def key(path):
    k=Path(path).read_bytes()
    if len(k)!=32:raise ValueError('Key must contain 32 random bytes')
    return k

def encrypt_backup(source,target,keyfile):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    k=key(keyfile)
    with tempfile.TemporaryDirectory() as tmp:
        snapshot=Path(tmp)/'snapshot.sqlite';backup(source,snapshot)
        if snapshot.stat().st_size>MAX:raise ValueError('Use operator-managed encrypted backup for larger databases')
        nonce=secrets.token_bytes(12);private_write(target,MAGIC+nonce+AESGCM(k).encrypt(nonce,snapshot.read_bytes(),MAGIC))

def restore(source,target,keyfile):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    src=Path(source)
    if src.stat().st_size>MAX+1024:raise ValueError('Backup too large')
    raw=src.read_bytes()
    if not raw.startswith(MAGIC):raise ValueError('Unknown format')
    offset=len(MAGIC);data=AESGCM(key(keyfile)).decrypt(raw[offset:offset+12],raw[offset+12:],MAGIC)
    with tempfile.TemporaryDirectory() as tmp:
        snapshot=Path(tmp)/'restore.sqlite';private_write(snapshot,data)
        with closing(sqlite3.connect(snapshot)) as c, c:
            c.execute('PRAGMA foreign_keys=ON')
            if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Integrity check failed')
            for table in ('auth_sessions','auth_sessions_v2','oidc_flows','auth_limits'):
                if c.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?',('table',table)).fetchone():c.execute('DELETE FROM '+table)
            # Preview cookies are bearer credentials too. A restore must not revive them.
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='demo_workspaces'").fetchone():
                c.execute('DELETE FROM tenants WHERE id IN (SELECT tenant FROM demo_workspaces)')
        backup(snapshot,target)

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['keygen','backup','restore']);p.add_argument('source');p.add_argument('target',nargs='?');p.add_argument('--key');a=p.parse_args()
    if a.action=='keygen':private_write(a.source,secrets.token_bytes(32))
    elif not a.target or not a.key:p.error('target and --key required')
    elif a.action=='backup':encrypt_backup(a.source,a.target,a.key)
    else:restore(a.source,a.target,a.key)
    print('Operation completed')
if __name__=='__main__':main()
