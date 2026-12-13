"""Tenant-scoped record storage; SQLite for demo and optional PostgreSQL.
Records are split by entity type; JSON payloads retain the v0.1 domain contract.
This is an intermediate relational schema, not final fully normalized production DDL.
"""
import json, sqlite3, threading, time
from contextlib import contextmanager
from seed import seed

COLLECTIONS=('users','subjects','teachers','students','groups','rooms','requirements','schedule','schedule_history','lessons','grades','assessments','messages','requests','substitutions','absences','documents','personal_tasks','audit','enrollments','classifications','materials','terms','archives','appointments','outbox','import_jobs','command_receipts','conduct','calendar_days','promotion_decisions','message_attachments','curriculum','form_templates','grade_columns','school_tasks','learning_progress')
DEFAULTS={'policy':{'scale':'numeric','profile':'liceum','term':'1','max_assessments_per_day':2},'preferences':{},'availability':[],'locks':[]}

def migrate_grade_columns(s):
    # Reconstruct only unambiguous series. Do not rewrite or reinterpret historical grades.
    cols=s.setdefault('grade_columns',[]);known={x['id'] for x in cols};groups={}
    for g in s.get('grades',[]):
        if g.get('column_id') and g['column_id'] not in known:groups.setdefault(g['column_id'],[]).append(g)
    for cid,rows in groups.items():
        first=rows[0];meta=lambda g:(g.get('teacher_id'),g.get('group_id'),g.get('subject_id'),g.get('column_title',g['title']),g.get('column_weight',g['weight']),g.get('kind','numeric'),g.get('maximum'))
        if len({meta(g) for g in rows})!=1 or len({g['student_id'] for g in rows})!=len(rows):continue
        teacher,group,subject,title,weight,kind,maximum=meta(first)
        if not all((teacher,group,subject,title)) or kind not in ('numeric','points','symbol','descriptive') or (kind=='points' and not maximum):continue
        cols.append({'id':cid,'teacher_id':teacher,'group_id':group,'subject_id':subject,'title':title,'weight':weight,'kind':kind,'maximum':maximum,'assessment_id':None,'date':first['date'],'version':1})
def upgrade(s):
    for key in COLLECTIONS:s.setdefault(key,[])
    for key,value in DEFAULTS.items():s.setdefault(key,json.loads(json.dumps(value)))
    migrate_grade_columns(s)
    return s

class Storage:
    def __init__(self,path):
        self.path=path; self.lock=threading.RLock();self.pg=path.startswith(('postgresql://','postgres://'))
        if not self.pg:
            with self.connect() as c:c.execute('PRAGMA journal_mode=WAL')
        with self.connect() as c:
            self.sql(c,'CREATE TABLE IF NOT EXISTS tenants (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, metadata TEXT NOT NULL)')
            for k in COLLECTIONS:
                self.sql(c,f'CREATE TABLE IF NOT EXISTS e_{k} (tenant TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE, rid TEXT NOT NULL, pos INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(tenant,rid))')
                self.sql(c,f'CREATE INDEX IF NOT EXISTS e_{k}_tenant_pos ON e_{k}(tenant,pos)')
            self.sql(c,'CREATE TABLE IF NOT EXISTS auth_sessions_v2 (digest TEXT PRIMARY KEY, tenant TEXT NOT NULL, actor TEXT NOT NULL, expires BIGINT NOT NULL, mode TEXT NOT NULL)')
            self.sql(c,'CREATE INDEX IF NOT EXISTS auth_sessions_v2_actor ON auth_sessions_v2(tenant,actor)')
            self.sql(c,'CREATE TABLE IF NOT EXISTS oidc_flows (state_hash TEXT PRIMARY KEY, browser_hash TEXT NOT NULL, tenant TEXT NOT NULL, nonce TEXT NOT NULL, verifier TEXT NOT NULL, expires BIGINT NOT NULL)')
            self.sql(c,'CREATE TABLE IF NOT EXISTS auth_limits (bucket TEXT PRIMARY KEY, window_start BIGINT NOT NULL, attempts INTEGER NOT NULL)')
            if not self.pg:
                self.sql(c,'CREATE TABLE IF NOT EXISTS demo_workspaces (tenant TEXT PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE, digest TEXT UNIQUE NOT NULL, expires BIGINT NOT NULL)')
                self.sql(c,'CREATE TABLE IF NOT EXISTS demo_drafts (tenant TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE, actor TEXT NOT NULL, draft_key TEXT NOT NULL, body TEXT NOT NULL, updated BIGINT NOT NULL, PRIMARY KEY(tenant,actor,draft_key))')
                if 'version' not in {x[1] for x in c.execute('PRAGMA table_info(demo_drafts)').fetchall()}:
                    c.execute("ALTER TABLE demo_drafts ADD COLUMN version TEXT NOT NULL DEFAULT 'legacy'")
            if self.pg:
                role=self.sql(c,'SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone()
                if any(role):raise RuntimeError('PostgreSQL requires a non-superuser role without BYPASSRLS')
                for table,column in [('tenants','id')]+[(f'e_{k}','tenant') for k in COLLECTIONS]:
                    self.sql(c,f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
                    self.sql(c,f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY')
                    if not self.sql(c,'SELECT 1 FROM pg_policies WHERE schemaname=current_schema() AND tablename=? AND policyname=?',(table,'tenant_scope')).fetchone():
                        self.sql(c,f"CREATE POLICY tenant_scope ON {table} USING ({column}=current_setting('skedio.tenant', true)) WITH CHECK ({column}=current_setting('skedio.tenant', true))")
            self.scope(c,'demo')
            if not self.sql(c,'SELECT id FROM tenants WHERE id=?',('demo',)).fetchone():
                state=None
                if not self.pg and self.sql(c,"SELECT name FROM sqlite_master WHERE type='table' AND name='school_state'").fetchone():
                    row=self.sql(c,'SELECT body FROM school_state WHERE id=1').fetchone();state=json.loads(row[0]) if row else None
                self.insert(c,'demo',upgrade(state or seed()))
    @contextmanager
    def connect(self):
        if self.pg:
            import psycopg
            c=psycopg.connect(self.path)
        else:
            c=sqlite3.connect(self.path,timeout=15);c.execute('PRAGMA foreign_keys=ON')
        try:
            with c:yield c
        finally:c.close()
    def sql(self,c,q,args=()):return c.execute(q.replace('?','%s') if self.pg else q,args)
    def scope(self,c,tenant):
        if self.pg:self.sql(c,"SELECT set_config('skedio.tenant', ?, true)",(tenant,))
    def insert(self,c,tenant,s):
        self.scope(c,tenant)
        self.sql(c,'INSERT INTO tenants VALUES (?,?,?)',(tenant,s['revision'],'{}'));self.write(c,tenant,s)
    def create_tenant(self,tenant,state=None):
        if not tenant or not tenant.isascii() or not tenant.replace('-','').isalnum():raise ValueError('Invalid tenant')
        with self.lock,self.connect() as c:self.insert(c,tenant,upgrade(state or seed()))
    def read(self,c,tenant,lock=False,baseline=None):
        self.scope(c,tenant)
        row=self.sql(c,'SELECT revision, metadata FROM tenants WHERE id=?'+(' FOR UPDATE' if lock and self.pg else ''),(tenant,)).fetchone()
        if not row:raise KeyError('tenant')
        s=json.loads(row[1]);s['revision']=row[0]
        for k in COLLECTIONS:
            rows=self.sql(c,f'SELECT rid,pos,body FROM e_{k} WHERE tenant=? ORDER BY pos',(tenant,)).fetchall()
            s[k]=[json.loads(r[2]) for r in rows]
            if baseline is not None:baseline[k]={r[0]:(r[1],r[2]) for r in rows}
        return upgrade(s)
    def get(self,tenant='demo'):
        with self.connect() as c:
            if self.pg:self.sql(c,'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            else:self.sql(c,'BEGIN')
            return self.read(c,tenant)
    def write(self,c,tenant,s,baseline=None):
        self.scope(c,tenant)
        meta={k:v for k,v in s.items() if k not in COLLECTIONS and k!='revision'}
        self.sql(c,'UPDATE tenants SET revision=?, metadata=? WHERE id=?',(s['revision'],json.dumps(meta,ensure_ascii=False),tenant))
        for k in COLLECTIONS:
            old=baseline[k] if baseline is not None else {r[0]:(r[1],r[2]) for r in self.sql(c,f'SELECT rid,pos,body FROM e_{k} WHERE tenant=?',(tenant,)).fetchall()};new={}
            for i,v in enumerate(s[k]):
                rid=str(v.get('id',i));body=json.dumps(v,ensure_ascii=False);new[rid]=(i,body)
                if rid not in old:self.sql(c,f'INSERT INTO e_{k} VALUES (?,?,?,?)',(tenant,rid,i,body))
                elif old[rid]!=(i,body):self.sql(c,f'UPDATE e_{k} SET pos=?,body=? WHERE tenant=? AND rid=?',(i,body,tenant,rid))
            for rid in old.keys()-new.keys():self.sql(c,f'DELETE FROM e_{k} WHERE tenant=? AND rid=?',(tenant,rid))

    def active_user(self,tenant,actor):
        with self.connect() as c:
            self.scope(c,tenant)
            row=self.sql(c,'SELECT body FROM e_users WHERE tenant=? AND rid=?',(tenant,actor)).fetchone()
            if not row:return None
            user=json.loads(row[0]);return user if user.get('active',True) else None
    def revision(self,tenant):
        with self.connect() as c:
            self.scope(c,tenant)
            row=self.sql(c,'SELECT revision FROM tenants WHERE id=?',(tenant,)).fetchone()
            if not row:raise KeyError('tenant')
            return row[0]

    def session_create(self,digest,tenant,actor,expires,previous=None,mode="demo"):
        with self.lock,self.connect() as c:
            self.sql(c,'DELETE FROM auth_sessions_v2 WHERE expires<=?',(int(time.time()),))
            if previous:self.sql(c,'DELETE FROM auth_sessions_v2 WHERE digest=?',(previous,))
            self.sql(c,'INSERT INTO auth_sessions_v2 VALUES (?,?,?,?,?)',(digest,tenant,actor,expires,mode))
    def session_get(self,digest,mode="demo"):
        if not digest:return None
        with self.connect() as c:
            return self.sql(c,'SELECT tenant,actor FROM auth_sessions_v2 WHERE digest=? AND expires>? AND mode=?',(digest,int(time.time()),mode)).fetchone()
    def session_delete(self,digest):
        with self.connect() as c:self.sql(c,'DELETE FROM auth_sessions_v2 WHERE digest=?',(digest,))
    def login_allowed(self,bucket,limit=10,seconds=60):
        now=int(time.time());window=now//seconds*seconds
        with self.lock,self.connect() as c:
            if not self.pg:self.sql(c,'BEGIN IMMEDIATE')
            self.sql(c,'DELETE FROM auth_limits WHERE window_start<?',(window-3600,))
            row=self.sql(c,'INSERT INTO auth_limits VALUES (?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=CASE WHEN auth_limits.window_start=excluded.window_start THEN auth_limits.attempts+1 ELSE 1 END, window_start=excluded.window_start RETURNING attempts',(bucket,window)).fetchone()
            return row[0]<=limit
