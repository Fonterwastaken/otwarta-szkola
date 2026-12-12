import sys,tempfile,unittest,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,DomainError,find,today,projection
from domain import day_of

class V08(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'db.sqlite'))
    def tearDown(self):self.tmp.cleanup()
    def cmd(self,who,a,d):return self.store.change(who,a,d)['result']
    def state(self,who):s=self.store.get();return projection(s,find(s['users'],who))
    def topic(self):return self.cmd('teacher','curriculum_save',{'group_id':'4B','subject_id':'math','title':'Funkcje','order':1,'planned_hours':3})['id']
    def template(self):return self.cmd('director','form_template_save',{'title':'Zgoda na wycieczkę','audience':'parent','route':['secretary','director'],'fields':[{'label':'Zgoda','kind':'yesno','required':True}]})['id']
    def submit(self,t):return self.cmd('parent','form_submit',{'student_id':'s1','template_id':t,'version':1,'answers':{'1':'Tak'}})['id']
    def test_curriculum_and_lesson(self):
        c=self.topic();s=self.store.get();p=next(x for x in s['schedule'] if x['teacher_id']=='t1' and x['group_id']=='4B' and day_of(s['week'],x['day'])<=today());dt=day_of(s['week'],p['day']);old=next((x for x in s['lessons'] if x['plan_id']==p['id'] and x['date']==dt),None);d={'plan_id':p['id'],'date':dt,'topic':'Funkcje','curriculum_id':c,'attendance':old['attendance'] if old else {k:'present' for k in p['student_ids']},'version':old['version'] if old else None};self.cmd('teacher','save_lesson',d);self.assertEqual(self.state('teacher')['curriculum'][0]['completed_hours'],1);self.assertEqual(self.state('student')['curriculum'],[]);self.assertEqual(self.state('teacher2')['curriculum'],[]);self.cmd('teacher','curriculum_archive',{'id':c,'version':1});self.assertTrue(self.state('teacher')['curriculum'][0]['archived']);self.assertEqual(self.state('director')['curriculum'][0]['completed_hours'],1)
    def test_curriculum_version_and_scope(self):
        c=self.topic();d={'id':c,'version':0,'group_id':'4B','subject_id':'math','title':'Nowe','order':1,'planned_hours':3}
        with self.assertRaises(DomainError):self.cmd('teacher','curriculum_save',d)
        with self.assertRaises(DomainError):self.cmd('teacher2','curriculum_save',{**d,'version':1})
        with self.assertRaises(DomainError):self.topic()
    def test_form_route_and_snapshot(self):
        t=self.template();q=self.submit(t);self.assertTrue(any(n['title']=='Nowy wniosek do rozpatrzenia' for n in self.state('secretary')['notifications']));self.assertNotIn(q,[x['id'] for x in self.state('director')['requests']]);self.cmd('director','form_template_disable',{'id':t,'version':1});self.assertEqual(self.state('parent')['form_templates'],[])
        with self.assertRaises(DomainError):self.cmd('director','decide_request',{'id':q,'version':1,'status':'Zaakceptowany'})
        self.cmd('secretary','decide_request',{'id':q,'version':1,'status':'Zaakceptowany'});self.assertTrue(any(n['title']=='Nowy wniosek do rozpatrzenia' for n in self.state('director')['notifications']));self.assertEqual(find(self.state('parent')['requests'],q)['status'],'Oczekuje');self.cmd('director','decide_request',{'id':q,'version':2,'status':'Zaakceptowany'});row=find(self.state('parent')['requests'],q);self.assertEqual(row['status'],'Zaakceptowany');self.assertEqual(len(row['decisions']),2);self.assertEqual(row['form_snapshot']['version'],1)
    def test_form_invalid_and_rejection(self):
        t=self.template();base={'student_id':'s1','template_id':t,'version':1,'answers':{'1':'Maybe'}}
        with self.assertRaises(DomainError):self.cmd('parent','form_submit',base)
        with self.assertRaises(DomainError):self.cmd('student','form_submit',{**base,'answers':{'1':'Tak'}})
        with self.assertRaises(DomainError):self.cmd('parent','form_submit',{**base,'student_id':'s2','answers':{'1':'Tak'}})
        q=self.submit(t)
        with self.assertRaises(DomainError):self.cmd('secretary','decide_request',{'id':q,'version':1,'status':'Odrzucony'})
        self.cmd('secretary','decide_request',{'id':q,'version':1,'status':'Odrzucony','reason':'Brak wymaganej zgody'});self.assertEqual(find(self.state('parent')['requests'],q)['status'],'Odrzucony')
    def test_guardian_revocation(self):
        t=self.template();q=self.submit(t);self.store.session_create('sample','demo','parent',int(time.time())+600);d={'guardian_id':'parent','student_id':'s1','grant':False,'reason':'Zweryfikowana decyzja szkoły','revision':self.store.revision('demo')}
        with self.assertRaises(DomainError):self.cmd('teacher','guardian_access',d)
        self.cmd('secretary','guardian_access',d);self.assertIsNone(self.store.session_get('sample'));v=self.state('parent');self.assertNotIn('s1',[x['id'] for x in v['students']]);self.assertNotIn(q,[x['id'] for x in v['requests']]);self.assertFalse(any(g['student_id']=='s1' for g in v['grades']))
        with self.assertRaises(DomainError):self.submit(t)
    def test_scoped_plan_preserves_other_class(self):
        s=self.store.get();r=self.cmd('director','generate_schedule',{'scope_group':'4B','cycle':'weekly'});self.assertEqual(r['status'],'feasible');keys=('group_id','subject_id','teacher_id','day','slot','room_id');f=lambda rows:{tuple(x[k] for k in keys) for x in rows if x['group_id']=='2A'};self.assertEqual(f(s['schedule']),f(r['lessons']));self.assertEqual(self.store.revision('demo'),s['revision'])
        with self.assertRaises(DomainError):self.cmd('director','generate_schedule',{'scope_group':'4B','cycle':'ab'})
    def test_binary_attachment_fail_closed_and_access(self):
        import base64
        from unittest.mock import patch
        blob=b'%PDF-1.4\n%%EOF';data={'to':['parent'],'title':'PDF test','body':'Fikcyjne','attachments':[{'name':'test.pdf','data':base64.b64encode(blob).decode()}]};rev=self.store.revision('demo')
        with patch('attachments.binary_enabled',return_value=False):
            with self.assertRaises(DomainError):self.cmd('teacher','send_message',data)
        self.assertEqual(self.store.revision('demo'),rev)
        with patch('attachments.scan',return_value=None):self.cmd('teacher','send_message',data)
        a=self.state('parent')['attachments'][-1];self.assertTrue(a['scanned']);self.assertEqual(base64.b64decode(self.cmd('parent','download_attachment',{'id':a['id']})['data']),blob)
        with self.assertRaises(DomainError):self.cmd('student','download_attachment',{'id':a['id']})
    def test_binary_office_validation(self):
        import io,zipfile
        from attachments import validate_binary
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('[Content_Types].xml','test');z.writestr('word/document.xml','test');z.writestr('word/vbaProject.bin','test')
        with self.assertRaises(DomainError):validate_binary('.docx',buf.getvalue())
        with self.assertRaises(DomainError):validate_binary('.pdf',b'Not PDF')
    def test_document_approval_and_withdrawal(self):
        self.cmd('secretary','document',{'student_id':'s1','type':'Zaświadczenie demo'});doc=self.state('secretary')['documents'][-1];d={'id':doc['id'],'version':1};self.assertEqual(self.state('parent')['documents'],[])
        with self.assertRaises(DomainError):self.cmd('secretary','document_publish',d)
        self.cmd('director','document_publish',d);self.assertEqual(self.state('parent')['documents'][0]['status'],'Udostępniony')
        with self.assertRaises(DomainError):self.cmd('director','document_withdraw',d)
        self.cmd('director','document_withdraw',{**d,'version':2,'reason':'Korekta'});self.assertEqual(self.state('parent')['documents'],[])
    def test_teacher_scope_is_actual_roster(self):
        s=self.store.get();q=next(x for x in s['requirements'] if x['teacher_id']=='t1' and x['group_id']=='4B');q['student_ids'].remove('s2')
        with self.store.connect() as c:self.store.write(c,'demo',s)
        self.assertNotIn('s2',[x['id'] for x in self.state('teacher')['students']])
