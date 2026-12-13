"""Release-gate tests: real HTTP synthetic full-year, session race, draft CAS, room assignment."""
import tempfile,threading,unittest,time,json,base64,os,hashlib,copy
from pathlib import Path
from datetime import date
from server import App,Store,SessionExpired,DomainError,projection,find,today
from test_v06 import Client
from domain import day_of,monday,validate_schedule
from preview import allocate,lookup
from scheduler import allocate_rooms
from benchmark import fixture,check

class ReleaseHTTP(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=App(('127.0.0.1',0),str(Path(self.tmp.name)/'db.sqlite'),public_demo=True);self.t=threading.Thread(target=self.app.serve_forever,daemon=True);self.t.start();self.c=Client(self.app)
    def tearDown(self):self.app.shutdown();self.app.server_close();self.t.join();self.tmp.cleanup()
    def login(self,actor):
        status,s=self.c.login(actor);self.assertEqual(status,200,s);return s
    def state(self):
        status,s=self.c.request('/api/state');self.assertEqual(status,200,s);return s
    def cmd(self,action,data=None,expected=200,**kw):
        status,x=self.c.request('/api/command',{'action':action,'data':data or {},**kw});self.assertEqual(status,expected,(action,x));return x
    def test_entire_school_year_via_http(self):
        director=self.login('director');reqs=director['requirements'];teachers={x['teacher_id']:x['id'] for x in self.app.store.get()['users'] if x['role']=='teacher'}
        # Import via actual staged flow, then publish an independently validated plan.
        initial=len(self.login('secretary')['students']);self.assertEqual(initial,24);trial=self.cmd('preview_import',{'csv':'name,group_id\nUczeń testowy,2A'})['result'];self.assertEqual(trial['errors'],[]);self.cmd('commit_import',{'id':trial['id']});self.assertEqual(len(self.state()['students']),initial+1);self.assertEqual(sum(p['name']=='Uczeń testowy' and p['class_id']=='2A' for p in self.state()['students']),1)
        director=self.login('director');newplan=self.cmd('generate_schedule')['result'];self.assertEqual(newplan['status'],'feasible');self.cmd('publish_schedule',{'revision':director['revision'],'lessons':newplan['lessons']})
        # Teacher writes grade; receipt replay does not duplicate it.
        teacher=self.login('teacher');d={'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'E2E ocena','published':True};self.cmd('save_grade',d,request_id='e2e-grade-v09');self.cmd('save_grade',d,request_id='e2e-grade-v09');self.assertEqual(sum(g['title']=='E2E ocena' for g in self.state()['grades']),1)
        parent=self.login('parent');self.assertTrue(any(g['title']=='E2E ocena' for g in parent['grades']));self.assertTrue(all(g['student_id'] in ('s1','s5') for g in parent['grades']))
        student=self.login('student');self.assertTrue(any(g['title']=='E2E ocena' for g in student['grades']));self.cmd('save_grade',d,expected=400)
        # Parent formalities are approved by relevant staff, and change attendance.
        parent=self.login('parent');lesson=next(l for l in parent['lessons'] if l['attendance'].get('s1')=='absent');self.cmd('request',{'student_id':'s1','lesson_id':lesson['id'],'type':'Usprawiedliwienie','body':'Fikcyjna nieobecność'});qid=self.state()['requests'][-1]['id'];self.login(teachers[lesson['teacher_id']]);self.cmd('decide_request',{'id':qid,'status':'Zaakceptowany'});self.assertEqual(find(self.login('parent')['lessons'],lesson['id'])['attendance']['s1'],'excused')
        # Director approves substitutes / cancellations for a future teaching day.
        director=self.login('director');future=day_of(monday(director['week']),7);self.cmd('absence_batch',{'date':future,'teacher_ids':['t1']});cal=self.c.request('/api/calendar?week='+future)[1];drafts=[q for q in cal['substitutions'] if q['status']=='draft'];self.assertTrue(drafts)
        for q in drafts:self.cmd('substitute',{'id':q['id'],'teacher_id':q['teacher_id'],'cancelled':not bool(q['teacher_id'])})
        # Complete classification via real role sessions. All active pupils get an explicit decision.
        director=self.login('director');reqs=director['requirements'];self.assertFalse(director['year_readiness']['ready']);self.cmd('year_close',{'revision':director['revision'],'confirm':director['school']['year'],'decisions':[]},expected=400)
        for q in reqs:
            self.login(teachers[q['teacher_id']]);self.cmd('classification_batch',{'revision':self.state()['revision'],'subject_id':q['subject_id'],'term':'annual','rows':[{'student_id':sid,'value':4,'published':True} for sid in q['student_ids']]})
        director=self.login('director');students=director['students']
        for st in students:self.cmd('conduct_grade',{'student_id':st['id'],'term':'annual','value':'Dobre','published':True})
        director=self.state();pending=[q for q in director['requests'] if q['status']=='Oczekuje'];self.assertGreaterEqual(len(pending),2)
        for q in pending:self.cmd('decide_request',{'id':q['id'],'status':'Zaakceptowany'})
        director=self.state();self.assertTrue(director['year_readiness']['ready'],director['year_readiness']);self.assertFalse(self.cmd('export_xml')['result']['official']);self.cmd('year_close',{'revision':director['revision'],'confirm':director['school']['year'],'decisions':[{'student_id':st['id'],'status':'graduated' if st['class_id']=='4B' else 'promoted','target_group':'3A'} for st in students]});arc=self.state()['archives'][-1];n=self.cmd('next_year_preview')['result'];self.cmd('next_year_start',{'revision':n['revision'],'confirm':n['year']});self.assertEqual(self.state()['school']['year'],n['year']);self.assertEqual(self.state()['grades'],[])
        self.login('student');hist=self.cmd('historical_results',{'id':arc['id'],'student_id':'s1'})['result'];self.assertTrue(any(g['title']=='E2E ocena' for g in hist['grades']));self.cmd('historical_results',{'id':arc['id'],'student_id':'s2'},expected=400)
        admin=self.login('admin');self.assertEqual(admin['grades'],[]);self.assertEqual(admin['lessons'],[]);self.cmd('export_xml',expected=400)
    def test_draft_conflict_idempotent_and_tombstone(self):
        self.login('teacher');d=self.c.request('/api/drafts')[1];p={'scope':d['scope'],'key':'form:conflict','base_version':None,'value':['A']};status,a=self.c.request('/api/drafts',p);self.assertEqual(status,200)
        status,rep=self.c.request('/api/drafts',p);self.assertEqual(status,200);self.assertEqual(rep['version'],a['version'])
        status,b=self.c.request('/api/drafts',{**p,'value':['B']});self.assertEqual(status,409);self.assertEqual(b['value'],['A']);self.assertEqual(b['version'],a['version'])
        status,deleted=self.c.request('/api/drafts',{**p,'base_version':a['version'],'value':None});self.assertEqual(status,200);self.assertEqual(self.c.request('/api/drafts')[1]['drafts'],[]);self.assertNotEqual(deleted['version'],a['version']);self.assertEqual(self.c.request('/api/drafts',p)[0],409)
    def test_role_rotation_revokes_previous_request(self):
        self.login('teacher');old=copy.copy(self.c.cookies);self.login('student');previous=Client(self.app);previous.cookies=old
        self.assertEqual(previous.request('/api/state')[0],401);self.assertEqual(previous.request('/api/command',{'action':'save_grade','data':{}})[0],401)
    def test_session_rechecked_in_storage(self):
        self.login('teacher');tenant=lookup(self.app.store,self.c.cookies['skedio_preview']);digest=hashlib.sha256(self.c.cookies['skedio'].encode()).hexdigest();self.app.store.session_delete(digest);rev=self.app.store.revision(tenant)
        with self.assertRaises(SessionExpired):self.app.store.change('teacher','save_grade',{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'Revoked','published':True},tenant,session_proof=(digest,'public-demo'))
        self.assertEqual(self.app.store.revision(tenant),rev)
    def test_restore_does_not_revive_preview_tokens(self):
        from ops import private_write,encrypt_backup,restore
        self.login('student');token=self.c.cookies['skedio_preview'];key=Path(self.tmp.name)/'key';enc=Path(self.tmp.name)/'backup.enc';restored=Path(self.tmp.name)/'restored.sqlite';private_write(key,os.urandom(32));encrypt_backup(self.app.store.path,enc,key);restore(enc,restored,key);self.assertIsNone(lookup(Store(str(restored)),token))

class RoomAllocation(unittest.TestCase):
    def test_large_witness_room_reassignment(self):
        req,t,r,w=fixture();rows=allocate_rooms([{k:v for k,v in x.items() if k!='room_id'} for x in w],r,[w[0],w[-1]]);self.assertEqual(check(rows,req,t,r),[])
        for lock in (w[0],w[-1]):self.assertTrue(any(all(x[k]==lock[k] for k in ('group_id','subject_id','teacher_id','day','slot','room_id')) for x in rows))
    def test_capacity_and_type_and_fixed_room(self):
        rooms={'small':{'capacity':10,'type':'general'},'large':{'capacity':30,'type':'general'},'lab':{'capacity':40,'type':'lab'}};a={'group_id':'a','subject_id':'a','teacher_id':'a','student_ids':list(range(8)),'day':0,'slot':0,'room_type':'general'};b={**a,'group_id':'b','teacher_id':'b','student_ids':list(range(20))};r=allocate_rooms([a,b],rooms);self.assertEqual({x['group_id']:x['room_id'] for x in r},{'a':'small','b':'large'})
        with self.assertRaises(ValueError):allocate_rooms([a,b],rooms,[{**a,'room_id':'large'}])
        with self.assertRaises(ValueError):allocate_rooms([a,b],rooms,[{**a,'room_id':'lab'}])
    def test_infeasible_room_locks_rejected(self):
        req,t,r,w=fixture()
        with self.assertRaises(ValueError):allocate_rooms(w,r,[w[0],w[0]])

if __name__=='__main__':unittest.main()
