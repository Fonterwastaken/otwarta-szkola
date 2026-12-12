import os,unittest,importlib.util,sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scheduler import solve
from seed import seed
from domain import validate_schedule
from server import Store

class Optional(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('ortools'),'Optional OR-Tools not installed')
    def test_cp_sat_and_lock(self):
        s=seed();t={x['id']:x for x in s['teachers']};r={x['id']:x for x in s['rooms']};lock=s['schedule'][0];sol=solve(s['requirements'],t,r,locks=[lock]);self.assertEqual(sol['status'],'feasible');self.assertEqual(sol['engine'],'cp-sat');self.assertEqual(len(sol['lessons']),38);self.assertEqual(validate_schedule(sol['lessons'],t,r),[]);self.assertTrue(any(all(x[k]==lock[k] for k in ('group_id','subject_id','teacher_id','day','slot','room_id')) for x in sol['lessons']))
    @unittest.skipUnless(os.environ.get('SKEDIO_TEST_POSTGRES'),'PostgreSQL test DSN not configured')
    def test_postgres_isolation(self):
        store=Store(os.environ['SKEDIO_TEST_POSTGRES']);a='test-'+uuid.uuid4().hex;b='test-'+uuid.uuid4().hex;store.create_tenant(a);store.create_tenant(b)
        try:
            store.change('teacher','save_grade',{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'PostgreSQL test','published':True},a);self.assertTrue(any(g['title']=='PostgreSQL test' for g in store.get(a)['grades']));self.assertFalse(any(g['title']=='PostgreSQL test' for g in store.get(b)['grades']))
            with store.connect() as c:
                store.scope(c,a)
                self.assertEqual(store.sql(c,'SELECT id FROM tenants').fetchall(),[(a,)])
                self.assertEqual(store.sql(c,'SELECT COUNT(*) FROM e_grades WHERE tenant=?',(b,)).fetchone()[0],0)
            with store.connect() as c:
                self.assertEqual(store.sql(c,'SELECT COUNT(*) FROM tenants').fetchone()[0],0)
        finally:
            with store.connect() as c:
                for t in (a,b):
                    store.scope(c,t);store.sql(c,'DELETE FROM tenants WHERE id=?',(t,))
