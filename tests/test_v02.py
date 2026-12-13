import json,tempfile,unittest,sqlite3,sys,threading,http.client,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,App,DomainError,projection,find
from seed import seed
from domain import day_of,monday
from extensions import calendar_view
from identity import password_record
from backup import backup
from datetime import date

class V02(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/'db.sqlite');self.store=Store(self.path)
    def tearDown(self):self.tmp.cleanup()
    def cmd(self,who,a,d=None,tenant='demo'):return self.store.change(who,a,d or {},tenant)
    def test_isolation(self):
        self.store.create_tenant('second');self.cmd('teacher','save_grade',{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'tenant private','published':True},'second');self.assertFalse(any(g['title']=='tenant private' for g in self.store.get()['grades']));self.assertTrue(any(g['title']=='tenant private' for g in self.store.get('second')['grades']))
    def test_legacy_migration(self):
        p=str(Path(self.tmp.name)/'old.db');s=seed();s['school']['name']='Old demo';c=sqlite3.connect(p);c.execute('CREATE TABLE school_state(id INTEGER PRIMARY KEY,body TEXT)');c.execute('INSERT INTO school_state VALUES(1,?)',(json.dumps(s),));c.commit();c.close();self.assertEqual(Store(p).get()['school']['name'],'Old demo');self.assertEqual(Store(p).get()['grades'],s['grades'])
    def test_scales(self):
        for kind,extra in [('points',{'value':12,'maximum':15}),('descriptive',{'description':'Dobrze rozumie funkcje'}),('symbol',{'symbol':'5+'})]:self.cmd('teacher','save_grade',{'student_id':'s1','subject_id':'math','weight':1,'title':kind,'kind':kind,'published':True,**extra})
        s=self.store.get();v=projection(s,find(s['users'],'student'));self.assertEqual({x['kind'] for x in v['grades'] if x.get('kind')},{'points','descriptive','symbol'});self.assertEqual(next(x for x in v['grades'] if x.get('kind')=='points')['points'],12)
    def test_classification_and_materials(self):
        self.cmd('teacher','classification',{'student_id':'s1','subject_id':'math','term':'annual','value':5,'published':False});s=self.store.get();self.assertEqual(projection(s,find(s['users'],'parent'))['classifications'],[]);self.cmd('teacher','classification',{'student_id':'s1','subject_id':'math','term':'annual','value':5,'published':True,'version':s['classifications'][0]['version']});self.cmd('teacher','material',{'group_id':'4B','subject_id':'math','title':'Algebra','body':'Zadania 1–3'});s=self.store.get();v=projection(s,find(s['users'],'student'));self.assertEqual(v['classifications'][0]['value'],5);self.assertEqual(v['materials'][0]['title'],'Algebra');self.assertRaises(DomainError,self.cmd,'student','material',{})
    def test_appointment_exclusive(self):
        self.cmd('teacher','appointment',{'date':__import__('server').today(),'time':'15:00'});x=self.store.get()['appointments'][0];self.cmd('parent','book_appointment',{'id':x['id'],'student_id':'s1'});self.assertRaises(DomainError,self.cmd,'student','book_appointment',{'id':x['id'],'student_id':'s1'});s=self.store.get();self.assertEqual(projection(s,find(s['users'],'student'))['appointments'],[])
    def test_staged_import(self):
        bad=self.cmd('secretary','preview_import',{'csv':'name,group_id\nA,BAD'})['result'];self.assertEqual(bad['status'],'invalid');self.assertRaises(DomainError,self.cmd,'secretary','commit_import',{'id':bad['id']});ok=self.cmd('secretary','preview_import',{'csv':'name,group_id\nA,4B'})['result'];self.assertEqual(ok['status'],'ready');self.assertEqual(len(self.store.get()['students']),8);self.cmd('secretary','commit_import',{'id':ok['id']});self.assertEqual(len(self.store.get()['students']),9)
    def test_import_bom_row_validation_and_supersession(self):
        before=len(self.store.get()['students'])
        for raw in ('name,group_id\nA,4B,extra','name,group_id\nA','name,group_id\nA,4B\n a ,4B','name,group_id\nA,BAD'):
            job=self.cmd('secretary','preview_import',{'csv':raw})['result']
            self.assertEqual(job['status'],'invalid');self.assertIn('Wiersz',job['errors'][0])
            self.assertEqual(len(self.store.get()['students']),before)
        first=self.cmd('secretary','preview_import',{'csv':'\ufeffname,group_id\n  Nowy Uczeń , 4B '})['result']
        self.assertEqual(first['status'],'ready')
        second=self.cmd('secretary','preview_import',{'csv':'name,group_id\nInny Uczeń,4B'})['result']
        old=find(self.store.get()['import_jobs'],first['id']);self.assertEqual(old['status'],'superseded');self.assertEqual(old['rows'],'')
        self.assertRaises(DomainError,self.cmd,'secretary','commit_import',{'id':first['id']})
        self.assertEqual(self.cmd('secretary','commit_import',{'id':second['id']})['result']['imported'],1)
        self.assertEqual(len(self.store.get()['students']),before+1)
        self.assertRaises(DomainError,self.cmd,'secretary','import_students',{'csv':'name,group_id\n inny uczeń ,4B'})
    def test_stale_import(self):
        x=self.cmd('secretary','preview_import',{'csv':'name,group_id\nA,4B'})['result'];self.cmd('student','preferences',{'theme':'dark'});self.assertRaises(DomainError,self.cmd,'secretary','commit_import',{'id':x['id']})
    def test_versions(self):
        s=self.store.get();w=s['week'];orig={x['id'] for x in s['schedule']};res=self.cmd('director','generate_schedule');self.cmd('director','publish_schedule',{'lessons':res['result']['lessons'],'revision':res['state']['revision']});n=self.store.get();v=calendar_view(n,find(n['users'],'director'),w);self.assertEqual({x['id'] for x in v['schedule']},orig);v=calendar_view(n,find(n['users'],'director'),day_of(w,14));self.assertEqual(len(v['schedule']),38);self.assertTrue(all(x['date']>=day_of(w,14) for x in v['schedule']))
    def test_archive_backup(self):
        self.cmd('director','archive_year');s=self.store.get();a=s['archives'][0];res=self.cmd('director','download_archive',{'id':a['id']})['result'];import hashlib;self.assertEqual(hashlib.sha256(res['payload'].encode()).hexdigest(),res['sha256']);self.assertRaises(DomainError,self.cmd,'teacher','save_grade',{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'x'});p=str(Path(self.tmp.name)/'backup.db');backup(self.path,p);self.assertEqual(Store(p).get()['archives'],s['archives']);self.assertRaises(DomainError,self.cmd,'student','export_xml')
    def test_archive_xml_not_official(self):
        x=self.cmd('director','export_xml')['result'];self.assertFalse(x['official']);self.assertIn('official="false"',x['xml'])
    def test_account_disabled(self):
        self.cmd('admin','set_account_active',{'id':'teacher','active':False});self.assertRaises(DomainError,self.cmd,'teacher','preferences',{'theme':'dark'})
    def test_idempotent_grade_and_notifications(self):
        data={'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'Retry','published':True}
        self.store.change('teacher','save_grade',data,request_id='same-key-123');self.store.change('teacher','save_grade',data,request_id='same-key-123');s=self.store.get();self.assertEqual(sum(g['title']=='Retry' for g in s['grades']),1);v=projection(s,find(s['users'],'student'));self.assertEqual(len(v['notifications']),1);self.assertEqual(projection(s,find(s['users'],'teacher2'))['notifications'],[]);self.assertRaises(DomainError,self.store.change,'teacher','save_grade',{**data,'value':5},request_id='same-key-123');self.assertRaises(DomainError,self.cmd,'teacher2','read_notification',{'id':v['notifications'][0]['id']})
    def test_pending_transfer(self):
        self.cmd('secretary','transfer_student',{'student_id':'s1','group_id':'2A'});s=self.store.get();self.assertEqual(find(s['students'],'s1')['class_id'],'4B');x=s['enrollments'][0];self.assertEqual(x['status'],'pending');self.assertRaises(DomainError,self.cmd,'secretary','activate_transfer',{'id':x['id']})
    def test_thread_boundary(self):
        self.cmd('teacher','send_message',{'to':['student'],'title':'Pytanie','body':'Treść'});s=self.store.get();m=s['messages'][-1];self.cmd('student','send_message',{'to':['teacher'],'title':'Re','body':'Tak','thread_id':m['thread_id']});self.assertRaises(DomainError,self.cmd,'teacher2','send_message',{'to':['director'],'title':'X','body':'X','thread_id':m['thread_id']})
    def test_password_not_projected(self):
        s=self.store.get();u=find(s['users'],'teacher');u.update(password_record('test-only-12345'));self.assertNotIn('password_hash',projection(s,u)['me']);self.assertNotIn('password_salt',projection(s,u)['me'])

class AuthHTTP(unittest.TestCase):
    def test_auth_tenants_and_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=App(('127.0.0.1',0),str(Path(tmp)/'db'),demo=False);app.store.create_tenant('second');
            with app.store.connect() as c:
                for tenant in ('demo','second'):
                    s=app.store.read(c,tenant);s['school']['name']=tenant;find(s['users'],'student').update(password_record('test-only-'+tenant));find(s['users'],'admin').update(password_record('admin-only-'+tenant));app.store.write(c,tenant,s)
            th=threading.Thread(target=app.serve_forever,daemon=True);th.start()
            def req(path,data=None,cookie=''):
                c=http.client.HTTPConnection('127.0.0.1',app.server_port);c.request('GET' if data is None else 'POST',path,json.dumps(data) if data is not None else None,{'Content-Type':'application/json','Cookie':cookie});r=c.getresponse();out=(r.status,json.loads(r.read()),(r.getheader('Set-Cookie') or '').split(';')[0]);c.close();return out
            try:
                self.assertEqual(req('/api/demo-login',{'user':'student'})[0],400);self.assertEqual(req('/api/login',{'tenant':'second','user':'student','password':'test-only-demo'})[0],400);code,v,cookie=req('/api/login',{'tenant':'second','user':'student','password':'test-only-second'});self.assertEqual(code,200);self.assertEqual(v['school']['name'],'second');self.assertNotIn('password_hash',v['me']);self.assertEqual(req('/api/state',cookie=cookie)[1]['school']['name'],'second');self.assertEqual(req('/api/calendar?week='+monday(),cookie=cookie)[0],200);_,_,admin=req('/api/login',{'tenant':'second','user':'admin','password':'admin-only-second'});self.assertEqual(req('/api/command',{'action':'set_account_active','data':{'id':'student','active':False}},admin)[0],200);self.assertEqual(req('/api/state',cookie=cookie)[0],401);self.assertEqual(req('/api/logout',{},admin)[0],200);self.assertEqual(req('/api/state',cookie=admin)[0],401)
            finally:app.shutdown();app.server_close();th.join()
if __name__=='__main__':unittest.main()
