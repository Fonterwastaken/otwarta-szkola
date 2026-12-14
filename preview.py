"""Bounded isolated public preview, restricted to synthetic SQLite workspaces.
No external identity providers, actual pupil data, or cross-visitor role switching.
"""
import hashlib,secrets,time
from seed import preview_seed
from storage import upgrade

TTL=7200
MAX_WORKSPACES=100

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest() if isinstance(token,str) and 20<=len(token)<=128 else ''

def lookup(store,token):
    with store.connect() as c:
        row=store.sql(c,'SELECT tenant FROM demo_workspaces WHERE digest=? AND expires>?',(digest(token),int(time.time()))).fetchone()
        return row[0] if row else None

def cleanup(store,c,now):
    tenants=[x[0] for x in store.sql(c,'SELECT tenant FROM demo_workspaces WHERE expires<=?',(now,)).fetchall()]
    for tenant in tenants: remove(store,c,tenant)

def remove(store,c,tenant):
    store.sql(c,'DELETE FROM auth_sessions_v2 WHERE tenant=?',(tenant,))
    store.sql(c,'DELETE FROM tenants WHERE id=?',(tenant,))

def allocate(store,max_workspaces=MAX_WORKSPACES):
    if store.pg:raise ValueError('Public preview currently requires SQLite')
    now=int(time.time());token=secrets.token_urlsafe(32);tenant='preview-'+secrets.token_hex(16)
    with store.lock,store.connect() as c:
        store.sql(c,'BEGIN IMMEDIATE');cleanup(store,c,now)
        if store.sql(c,'SELECT COUNT(*) FROM demo_workspaces').fetchone()[0]>=max_workspaces:raise ValueError('Limit aktywnych demonstracji. Spróbuj później.')
        store.insert(c,tenant,upgrade(preview_seed()))
        store.sql(c,'INSERT INTO demo_workspaces VALUES (?,?,?)',(tenant,digest(token),now+TTL))
    return tenant,token

def reset(store,token):
    with store.lock,store.connect() as c:
        store.sql(c,'BEGIN IMMEDIATE');row=store.sql(c,'SELECT tenant FROM demo_workspaces WHERE digest=?',(digest(token),)).fetchone()
        if row:remove(store,c,row[0])
