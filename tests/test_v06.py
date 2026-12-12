import json,tempfile,unittest,sys,threading,http.client,os
from pathlib import Path
from datetime import date,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import App,Store,DomainError,projection,find
from drafts import scope
from domain import day_of,monday

class Client:
    def __init__(self,app):self.app=app;self.cookies={}
    def request(self,path,data=None):
        c=http.client.HTTPConnection('127.0.0.1',self.app.server_port,timeout=10);h={'Cookie':'; '.join(f'{k}={v}' for k,v in self.cookies.items())}
        if data is not None:h['Content-Type']='application/json'
        try:
            c.request('GET' if data is None else 'POST',path,body=json.dumps(data) if data is not None else None,headers=h);r=c.getresponse();raw=r.read()
            for k,v in r.getheaders():
                if k.lower()=='set-cookie':key,value=v.split(';')[0].split('=',1);self.cookies[key]=value
            return r.status,json.loads(raw)
        finally:c.close()
    def login(self,actor):return self.request('/api/demo-login',{'user':actor})

class Drafts(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=App(('127.0.0.1',0),str(Path(self.tmp.name)/'test.sqlite'),public_demo=True);self.t=threading.Thread(target=self.app.serve_forever,daemon=True);self.t.start()
    def tearDown(self):self.app.shutdown();self.app.server_close();self.t.join();self.tmp.cleanup()
    def test_persistence_scope_reset_and_no_revision(self):
        a=Client(self.app);b=Client(self.app);state=a.login('teacher')[1];b.login('teacher');d=a.request('/api/drafts')[1];p={'scope':d['scope'],'key':'form:test','base_version':None,'value':[{'name':'title','value':'Fikcyjny szkic'}]};self.assertEqual(a.request('/api/drafts',p)[0],200);self.assertEqual(a.request('/api/state')[1]['revision'],state['revision']);self.assertEqual(a.request('/api/drafts')[1]['drafts'],[['form:test',p['value']]]);self.assertEqual(b.request('/api/drafts')[1]['drafts'],[]);self.assertEqual(b.request('/api/drafts',p)[0],400);a.login('parent');self.assertEqual(a.request('/api/drafts')[1]['drafts'],[]);self.assertEqual(a.request('/api/drafts',p)[0],400);a.login('teacher');self.assertEqual(a.request('/api/drafts')[1]['drafts'],[['form:test',p['value']]]);self.assertEqual(a.request('/api/drafts',{**p,'base_version':a.request('/api/drafts')[1]['versions']['form:test'],'value':None})[0],200);self.assertEqual(a.request('/api/drafts')[1]['drafts'],[]);a.request('/api/drafts',{**p,'base_version':a.request('/api/drafts')[1]['versions']['form:test']});a.request('/api/demo-reset',{});a.login('teacher');self.assertEqual(a.request('/api/drafts')[1]['drafts'],[])
    def test_oversize_and_wrong_key_rejected(self):
        a=Client(self.app);a.login('teacher');d=a.request('/api/drafts')[1];self.assertEqual(a.request('/api/drafts',{'scope':d['scope'],'key':'form:test','base_version':None,'value':['a'*40000]})[0],400);self.assertEqual(a.request('/api/drafts',{'scope':d['scope'],'key':'bad','base_version':None,'value':[]})[0],400)

class Workload(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'test.sqlite'));self.day=day_of(monday(),7);s=self.store.get();s['assessments']=[];s['groups'].append({'id':'cross','name':'Grupa międzyoddziałowa','student_ids':['s1','s5']});s['requirements'].append({'group_id':'cross','subject_id':'math','teacher_id':'t1','hours':1,'room_type':'general','student_ids':['s1','s5']});s['policy']['max_assessments_per_day']=1
        with self.store.connect() as c:self.store.write(c,'demo',s)
    def tearDown(self):self.tmp.cleanup()
    def data(self,group='4B',**kw):return {'group_id':group,'subject_id':'math','date':self.day,'type':'Sprawdzian','title':'Sprawdzian v06','scope':'Materiał',**kw}
    def test_overlap_override_edit_cancel_notifications(self):
        self.store.change('teacher','assessment',self.data());rev=self.store.get()['revision'];result=self.store.change('teacher','assessment_workload',self.data('cross'))['result'];self.assertEqual(result['affected_count'],1);self.assertEqual(self.store.get()['revision'],rev)
        with self.assertRaises(DomainError):self.store.change('teacher','assessment',self.data('cross'))
        self.assertEqual(self.store.get()['revision'],rev);self.store.change('teacher','assessment',self.data('cross',override_reason='Termin uzgodniony'));s=self.store.get();x=s['assessments'][-1];self.assertEqual(x['override_reason'],'Termin uzgodniony');self.assertTrue(any(n['kind']=='assessments' for n in projection(s,find(s['users'],'student'))['notifications']))
        with self.assertRaises(DomainError):self.store.change('teacher2','assessment_cancel',{'id':x['id'],'version':1})
        self.store.change('teacher','assessment_edit',self.data('cross',id=x['id'],version=1,date=day_of(self.day,1)))
        with self.assertRaises(DomainError):self.store.change('teacher','assessment_cancel',{'id':x['id'],'version':1})
        self.store.change('teacher','assessment_cancel',{'id':x['id'],'version':2});self.assertFalse(any(y['id']==x['id'] for y in self.store.get()['assessments']))
    def test_readonly_and_preferences(self):
        with self.assertRaises(DomainError):self.store.change('student','assessment_workload',self.data())
        self.store.change('student','preferences',{'theme':'dark','notifications':False,'notification_kinds':['plan']});s=self.store.get();self.assertEqual(s['preferences']['student']['notification_kinds'],['plan'])
        with self.assertRaises(DomainError):self.store.change('student','preferences',{'theme':'light','notification_kinds':['fake']})

if __name__=='__main__':unittest.main()
