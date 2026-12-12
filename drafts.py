"""Synthetic-only draft persistence with optimistic concurrency and tombstones.
Separate from official records, authenticated per workspace/account. No real data.
"""
import hashlib,json,time,secrets
MAX_DRAFTS=40
MAX_KEY=64*1024
MAX_VALUE=32*1024
TTL=24*3600

def scope(tenant,actor):
    return hashlib.sha256(json.dumps([tenant,actor]).encode()).hexdigest()

def list_drafts(store,tenant,actor,session_proof=None):
    with store.connect() as c:
        store.sql(c,'BEGIN');store.verify_session(c,tenant,actor,session_proof)
        rows=store.sql(c,'SELECT draft_key,body,version FROM demo_drafts WHERE tenant=? AND actor=? AND updated>? ORDER BY updated',(tenant,actor,int(time.time())-TTL)).fetchall()
    return {'scope':scope(tenant,actor),'drafts':[[k,json.loads(v)] for k,v,_ in rows if v!='null'],'versions':{k:ver for k,_,ver in rows}}

def update(store,tenant,actor,data,session_proof=None):
    from server import require,DraftConflict
    require(data.get('scope')==scope(tenant,actor),'Konto lub demonstracja zmieniły się')
    key=data.get('key');value=data.get('value');expected=data.get('base_version')
    require(isinstance(key,str) and 0<len(key.encode())<=MAX_KEY and key.startswith(('form:','att:')),'Nieprawidłowy klucz szkicu')
    require('base_version' in data and (expected is None or isinstance(expected,str) and 0<len(expected)<=64),'Wymagana wersja szkicu')
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False)
    require(value is None or isinstance(value,(list,dict)) and len(raw.encode())<=MAX_VALUE,'Szkic za duży lub nieprawidłowy')
    now=int(time.time())
    with store.lock,store.connect() as c:
        store.sql(c,'BEGIN IMMEDIATE');store.verify_session(c,tenant,actor,session_proof)
        require(store.sql(c,'SELECT 1 FROM tenants WHERE id=?',(tenant,)).fetchone() is not None,'Demonstracja wygasła')
        store.sql(c,'DELETE FROM demo_drafts WHERE updated<=?',(now-TTL,))
        old=store.sql(c,'SELECT body,version FROM demo_drafts WHERE tenant=? AND actor=? AND draft_key=?',(tenant,actor,key)).fetchone()
        current=old[1] if old else None
        if current!=expected:
            # Idempotent replay of identical payload, e.g. lost acknowledgement.
            if old and old[0]==raw:return {'ok':True,'version':current}
            raise DraftConflict(current,json.loads(old[0]) if old else None)
        if old is None and value is None:return {'ok':True,'version':None}
        version=secrets.token_hex(16)
        store.sql(c,'INSERT INTO demo_drafts(tenant,actor,draft_key,body,updated,version) VALUES (?,?,?,?,?,?) ON CONFLICT(tenant,actor,draft_key) DO UPDATE SET body=excluded.body,updated=excluded.updated,version=excluded.version',(tenant,actor,key,raw,now,version))
        require(store.sql(c,'SELECT COALESCE(SUM(LENGTH(body)+LENGTH(draft_key)),0) FROM demo_drafts WHERE tenant=?',(tenant,)).fetchone()[0]<=1024*1024,'Limit szkiców demonstracji')
        require(store.sql(c,"SELECT COUNT(*) FROM demo_drafts WHERE tenant=? AND actor=? AND body<>'null'",(tenant,actor)).fetchone()[0]<=MAX_DRAFTS,'Limit aktywnych szkiców; zamknij niepotrzebne formularze')
    return {'ok':True,'version':version}
