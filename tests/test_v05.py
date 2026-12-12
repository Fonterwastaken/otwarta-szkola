import base64,http.client,json,tempfile,threading,unittest,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import App,Store,DomainError,projection,today
from domain import validate_schedule,day_of,monday,week_pattern
from extensions import plan_for,calendar_view
from preview import allocate,lookup,reset

class PreviewAndFiles(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=App(('127.0.0.1',0),str(Path(self.tmp.name)/'test.sqlite'),public_demo=True);self.t=threading.Thread(target=self.app.serve_forever,daemon=True);self.t.start()
    def tearDown(self):self.app.shutdown();self.app.server_close();self.t.join();self.tmp.cleanup()
    def req(self,jar,path,data=None):
        c=http.client.HTTPConnection('127.0.0.1',self.app.server_port,timeout=10);h={'Cookie':'; '.join(f'{k}={v}' for k,v in jar.items())}
        if data is not None:h['Content-Type']='application/json'
        c.request('GET' if data is None else 'POST',path,body=json.dumps(data) if data is not None else None,headers=h);r=c.getresponse();body=json.loads(r.read())
        for k,v in r.getheaders():
            if k.lower()=='set-cookie':key,value=v.split(';')[0].split('=',1);jar[key]=value
        c.close();return r.status,body
    def login(self,jar,user):self.assertEqual(self.req(jar,'/api/demo-login',{'user':user})[0],200)
    def cmd(self,jar,action,data):return self.req(jar,'/api/command',{'action':action,'data':data})
    def test_isolation_role_switch_reset(self):
        a={};b={};self.login(a,'teacher');self.login(b,'teacher');self.assertNotEqual(a['skedio_preview'],b['skedio_preview']);self.assertEqual(self.cmd(a,'save_grade',{'student_id':'s1','subject_id':'math','title':'Izolowany test','value':6,'weight':1,'published':True})[0],200)
        self.login(a,'parent');self.login(b,'parent');self.assertTrue(any(g['title']=='Izolowany test' for g in self.req(a,'/api/state')[1]['grades']));self.assertFalse(any(g['title']=='Izolowany test' for g in self.req(b,'/api/state')[1]['grades']))
        stolen={'skedio':a['skedio'],'skedio_preview':b['skedio_preview']};self.assertEqual(self.req(stolen,'/api/state')[0],401)
        old=dict(a);self.assertEqual(self.req(a,'/api/demo-reset',{})[0],200);self.assertEqual(self.req(old,'/api/state')[0],401);self.login(a,'parent');self.assertFalse(any(g['title']=='Izolowany test' for g in self.req(a,'/api/state')[1]['grades']));self.assertEqual(self.req(b,'/api/state')[0],200)
    def test_expired_workspace_denied_and_removed(self):
        a={};self.login(a,'student');tenant=lookup(self.app.store,a['skedio_preview']);self.assertIsNotNone(tenant)
        with self.app.store.connect() as c:self.app.store.sql(c,'UPDATE demo_workspaces SET expires=0 WHERE tenant=?',(tenant,))
        self.assertEqual(self.req(a,'/api/state')[0],401);self.login(a,'student');self.assertNotEqual(lookup(self.app.store,a['skedio_preview']),tenant)
        with self.assertRaises(KeyError):self.app.store.get(tenant)
    def test_attachments_scoped_and_atomic(self):
        a={};b={};self.login(a,'teacher');payload=base64.b64encode('Przykładowy materiał'.encode()).decode();status,result=self.cmd(a,'send_message',{'to':['parent'],'title':'Załącznik testowy','body':'Treść','attachments':[{'name':'plan.txt','data':payload}]});self.assertEqual(status,200);row=result['state']['attachments'][0];self.assertNotIn('data',row);aid=row['id'];self.login(a,'parent');self.assertEqual(self.cmd(a,'download_attachment',{'id':aid})[1]['result']['text'],'Przykładowy materiał');self.login(a,'student');self.assertEqual(self.cmd(a,'download_attachment',{'id':aid})[0],400);self.login(b,'parent');self.assertEqual(self.cmd(b,'download_attachment',{'id':aid})[0],400)
        self.login(a,'teacher');before=self.req(a,'/api/state')[1]['revision'];self.assertEqual(self.cmd(a,'send_message',{'to':['parent'],'title':'Niedozwolony','body':'Treść','attachments':[{'name':'../plan.txt','data':payload}]})[0],400);state=self.req(a,'/api/state')[1];self.assertEqual(state['revision'],before);self.assertFalse(any(m['title']=='Niedozwolony' for m in state['messages']))
    def test_public_preview_password_disabled(self):
        a={};self.assertEqual(self.req(a,'/api/login',{'user':'student','password':'anything'})[0],400)

class Alternating(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'test.sqlite'))
    def tearDown(self):self.tmp.cleanup()
    def test_publish_alternating_and_preserve_history(self):
        old=self.store.get();result=self.store.change('director','generate_schedule',{'cycle':'ab'})['result'];self.assertEqual(result['status'],'feasible');self.assertEqual(len(result['lessons']),76)
        self.store.change('director','publish_schedule',{'cycle':'ab','lessons':result['lessons'],'revision':old['revision']});s=self.store.get();self.assertEqual(len(s['schedule']),76);self.assertEqual(plan_for(s,old['week']),old['schedule']);self.assertEqual(len(s['lessons']),len(old['lessons']));u=next(x for x in s['users'] if x['id']=='director')
        for w in [s['week'],day_of(s['week'],7)]:
            pat=week_pattern(s['school']['year'],w);self.assertEqual({x['pattern'] for x in plan_for(s,w)},{pat});self.assertEqual(len(calendar_view(s,u,w)['schedule']),38)
    def test_invalid_missing_pattern_rolls_back(self):
        s=self.store.get();rows=[{**x,'pattern':'A'} for x in s['schedule']]
        with self.assertRaises(DomainError):self.store.change('director','publish_schedule',{'cycle':'ab','lessons':rows,'revision':s['revision']})
        self.assertEqual(self.store.get()['revision'],s['revision'])
    def test_lock_retains_week_pattern(self):
        old=self.store.get();rows=[{**p,'pattern':pat} for pat in ('A','B') for p in old['schedule']];self.store.change('director','publish_schedule',{'cycle':'ab','lessons':rows,'revision':old['revision']});s=self.store.get();p=next(x for x in s['schedule'] if x['pattern']=='B');self.store.change('director','lock_lesson',{'id':p['id'],'locked':True});self.assertEqual(self.store.get()['locks'][0]['pattern'],'B')
    def test_collision_only_within_same_cycle(self):
        s=self.store.get();p=s['schedule'][0];t={x['id']:x for x in s['teachers']};r={x['id']:x for x in s['rooms']};self.assertEqual(validate_schedule([{**p,'pattern':'A'},{**p,'pattern':'B'}],t,r),[]);self.assertTrue(validate_schedule([{**p,'pattern':'A'},{**p,'pattern':'A'}],t,r))

if __name__=='__main__':unittest.main()
