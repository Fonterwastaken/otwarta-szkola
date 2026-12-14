import tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from domain import solve_schedule,validate_schedule,attendance_summary,average,day_of
from seed import seed
from server import Store,DomainError,projection,find,candidates

class Core(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'test.sqlite'))
    def tearDown(self): self.tmp.cleanup()
    def cmd(self,who,action,data): return self.store.change(who,action,data)
    def test_schoolwide_announcement_permissions_and_read_scope(self):
        for actor in ('teacher','student','parent','secretary','admin'):
            self.assertRaises(DomainError,self.cmd,actor,'publish_announcement',{'title':'Komunikat','body':'Treść'})
        self.cmd('director','publish_announcement',{'title':'Ogłoszenie całej szkoły','body':'Fikcyjna treść'})
        s=self.store.get();m=s['messages'][-1]
        self.assertTrue(m['schoolwide'])
        self.assertEqual(set(m['to']),{u['id'] for u in s['users'] if u['role']!='admin' and u['id']!='director' and u.get('active',True)})
        for actor in ('teacher','student','parent','secretary'):
            v=projection(s,find(s['users'],actor));row=next(x for x in v['messages'] if x['id']==m['id'])
            self.assertEqual(row['to'],[actor]);self.assertEqual(row['read_by'],[])
        self.assertRaises(DomainError,self.cmd,'student','send_message',{'to':['director'],'thread_id':m['thread_id'],'body':'Odpowiedź'})
        self.cmd('student','read_message',{'id':m['id']})
        s=self.store.get();self.assertIn('student',s['messages'][-1]['read_by'])
        v=projection(s,find(s['users'],'teacher'));self.assertEqual(next(x for x in v['messages'] if x['id']==m['id'])['read_by'],[])

    def test_seed_and_solver(self):
        s=self.store.get();t={x['id']:x for x in s['teachers']};r={x['id']:x for x in s['rooms']};self.assertEqual(len(s['schedule']),38);self.assertEqual(validate_schedule(s['schedule'],t,r),[])
        solved=solve_schedule(s['requirements'],t,r);self.assertEqual(solved['status'],'feasible');self.assertEqual(len(solved['lessons']),38)
        bad=[s['schedule'][0],s['schedule'][0]];self.assertTrue(validate_schedule(bad,t,r))
    def test_projection(self):
        s=self.store.get();v=projection(s,find(s['users'],'student'));self.assertEqual({x['id'] for x in v['students']},{'s1'});self.assertTrue(all(g['student_id']=='s1' for g in v['grades']));self.assertTrue(all(set(l['attendance'])=={'s1'} for l in v['lessons']));self.assertTrue(all(set(p['student_ids'])=={'s1'} for p in v['schedule']))
        self.assertEqual(projection(s,find(s['users'],'admin'))['grades'],[])
    def test_grade_publish_and_conflict(self):
        data={'student_id':'s1','subject_id':'math','value':6,'weight':3,'title':'Test','published':False};self.cmd('teacher','save_grade',data);s=self.store.get();g=s['grades'][-1];self.assertNotIn(g['id'],[x['id'] for x in projection(s,find(s['users'],'student'))['grades']]);self.cmd('teacher','publish_grades',{'group_id':'4B','subject_id':'math'});s=self.store.get();self.assertIn(g['id'],[x['id'] for x in projection(s,find(s['users'],'student'))['grades']]);self.assertRaises(DomainError,self.cmd,'teacher','save_grade',{**data,'id':g['id'],'version':g['version']});self.assertRaises(DomainError,self.cmd,'student','save_grade',data);self.assertRaises(DomainError,self.cmd,'teacher2','save_grade',data)
    def test_bulk_atomic(self):
        n=len(self.store.get()['grades']);self.assertRaises(DomainError,self.cmd,'teacher','bulk_grades',{'subject_id':'math','title':'Bulk','weight':1,'published':True,'rows':[{'student_id':'s1','value':5},{'student_id':'s2','value':8}]});self.assertEqual(len(self.store.get()['grades']),n)
    def test_justification(self):
        s=self.store.get();l=next(l for l in s['lessons'] if l['attendance'].get('s1')=='absent');self.cmd('parent','request',{'student_id':'s1','type':'Usprawiedliwienie','lesson_id':l['id'],'body':'Sprawa rodzinna'});q=self.store.get()['requests'][-1];self.assertRaises(DomainError,self.cmd,'student','decide_request',{'id':q['id'],'status':'Zaakceptowany'});self.cmd('director','decide_request',{'id':q['id'],'status':'Zaakceptowany'});self.assertEqual(find(self.store.get()['lessons'],l['id'])['attendance']['s1'],'excused');self.assertRaises(DomainError,self.cmd,'director','decide_request',{'id':q['id'],'status':'Zaakceptowany'})
    def test_substitute(self):
        s=self.store.get();p=next(x for x in s['schedule'] if x['day']>=2 and candidates(s,x,day_of(s['week'],x['day'])));d=day_of(s['week'],p['day']);self.cmd('director','absence',{'teacher_id':p['teacher_id'],'date':d});q=next(x for x in self.store.get()['substitutions'] if x['plan_id']==p['id']);self.cmd('director','substitute',{'id':q['id'],'teacher_id':q['teacher_id'],'cancelled':False});s=self.store.get();v=projection(s,find(s['users'],'director'));self.assertTrue(find(v['schedule'],p['id'])['changed']);self.assertEqual(find(v['schedule'],p['id'])['teacher_id'],q['teacher_id']);self.assertTrue(s['messages'][-1]['title']=='Zmiana planu')
    def test_publish_plan_preserves_history(self):
        s=self.store.get();res=self.cmd('director','generate_schedule',{});self.cmd('director','publish_schedule',{'lessons':res['result']['lessons'],'revision':res['state']['revision']});new=self.store.get();self.assertEqual(new['lessons'],s['lessons']);self.assertEqual(new['schedule_history'][0]['schedule'],s['schedule']);self.assertEqual(new['week'],day_of(s['week'],7))
    def test_import_rollback_and_persistence(self):
        s=self.store.get();self.assertRaises(DomainError,self.cmd,'secretary','import_students',{'csv':'name,group_id\nTest,4B\nOther,BAD'});self.assertEqual(self.store.get()['students'],s['students']);self.cmd('secretary','import_students',{'csv':'name,group_id\nTest,4B'});other=Store(self.store.path);self.assertEqual(len(other.get()['students']),len(s['students'])+1)
    def test_message_recipient_boundary(self):
        self.assertRaises(DomainError,self.cmd,'student','send_message',{'to':['parent'],'title':'x','body':'x'});self.cmd('student','send_message',{'to':['teacher'],'title':'Test','body':'Pytanie'});s=self.store.get();m=s['messages'][-1];self.assertIn(m,projection(s,find(s['users'],'teacher'))['messages']);self.assertNotIn(m,projection(s,find(s['users'],'parent'))['messages'])
    def test_metrics(self):
        self.assertEqual(average([{'value':4,'weight':2},{'value':6,'weight':1}]),4.67);self.assertEqual(attendance_summary([{'status':'present'},{'status':'excused'},{'status':'exempt'}])['percent'],50)
if __name__=='__main__':unittest.main()
