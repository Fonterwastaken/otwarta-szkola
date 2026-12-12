"""Offline admin command for SQLite test instances: consistent snapshot and integrity check.
Keep backups private. Restore only with the application stopped. Not encrypted by itself.
"""
import argparse,sqlite3,os
from pathlib import Path

def backup(source,target):
    if not Path(source).is_file() or Path(target).exists():raise ValueError('Source must exist and destination must not exist')
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    try:
        a=sqlite3.connect(source);b=sqlite3.connect(target)
        try:
            a.backup(b)
            if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Integrity check failed')
        finally:a.close();b.close()
    except Exception:
        Path(target).unlink(missing_ok=True);raise
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('target');a=p.parse_args();backup(a.source,a.target);print('Snapshot verified')
