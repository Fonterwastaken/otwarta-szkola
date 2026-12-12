import tempfile,unittest,sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,DomainError,projection,find
from domain import average,monday,day_of
from grading import policy_for
from planning import diagnostics,requirements_for

class V07(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'test.sqlite'))
    def tearDown(self):self.tmp.cleanup()
    def cmd(self,who,a,d):return self.store.change(who,a,d)
    def write(self,s):
        with self.store.connect() as c:self.store.write(c,'demo',s)
    def policy(self,mode='best',convert=True):
        return self.cmd('director','grading_policy',{'subject_id':'math','retake':mode,'thresholds':[0,30,50,70,85,95],'convert_points':convert,'revision':self.store.get()['revision']})
    def grade(self,**kwargs):
        d={'student_id':'s1','group_id':'4B','subject_id':'math','value':3,'weight':2,'title':'Pierwotna','published':True};d.update(kwargs);self.cmd('teacher','save_grade',d);return self.store.get()['grades'][-1]
    def test_retakes_snapshot_and_average(self):
        self.policy();g=self.grade();r=self.grade(retake_of=g['id'],value=5,title='Poprawa');self.assertEqual(r['retake_rule'],'best');self.assertEqual(average([g,r]),5);self.policy('all');self.assertEqual(average([g,r]),5)
        with self.assertRaises(DomainError):self.grade(retake_of=g['id'])
        with self.assertRaises(DomainError):self.grade(id=g['id'],version=g['version'],published=False)
        with self.assertRaises(DomainError):self.grade(id=r['id'],version=r['version'],retake_of='g0-1')
        rr=self.grade(id=r['id'],version=r['version'],value=2,title='Poprawa');self.assertEqual(rr['retake_of'],g['id']);self.assertEqual(average([g,rr]),3)
    def test_draft_retake_not_in_family_average(self):
        self.policy('replace');g=self.grade();r=self.grade(retake_of=g['id'],value=5,published=False);self.assertEqual(average([g,r]),4);s=self.store.get();v=projection(s,find(s['users'],'student'));self.assertNotIn(r['id'],[x['id'] for x in v['grades']]);self.cmd('teacher','publish_grades',{'group_id':'4B','subject_id':'math'});r=find(self.store.get()['grades'],r['id']);self.assertEqual(average([g,r]),5)
    def test_point_thresholds_frozen(self):
        self.policy();g=self.grade(kind='points',value=17,maximum=20);self.assertEqual(g['value'],5);self.assertEqual(g['point_thresholds'],[0,30,50,70,85,95]);self.policy(convert=False);r=self.grade(kind='points',id=g['id'],version=g['version'],value=14,maximum=20);self.assertEqual(r['value'],4);new=self.grade(kind='points',value=14,maximum=20);self.assertIsNone(new['value'])
    def test_invalid_grade_policy_and_access(self):
        rev=self.store.get()['revision'];d={'subject_id':'math','revision':rev,'retake':'best','thresholds':[0,30,50,70,85,85],'convert_points':True}
        with self.assertRaises(DomainError):self.cmd('director','grading_policy',d)
        with self.assertRaises(DomainError):self.cmd('teacher','grading_policy',{**d,'thresholds':[0,30,50,70,85,95]})
        self.assertEqual(self.store.get()['revision'],rev)
    def test_assignment_membership_scope(self):
        s=self.store.get();q=next(q for q in s['requirements'] if q['group_id']=='4B' and q['subject_id']=='math');q['student_ids'].remove('s1');self.write(s)
        with self.assertRaises(DomainError):self.grade()
        self.grade(student_id='s2')
    def test_unequal_ab_and_report(self):
        rev=self.store.get()['revision'];self.cmd('director','requirement_pattern',{'revision':rev,'group_id':'4B','subject_id':'math','hours_A':2,'hours_B':4});r=self.cmd('director','organization_report',{})['result'];self.assertEqual(r['total_B']-r['total_A'],2)
        with self.assertRaises(DomainError):self.cmd('director','generate_schedule',{})
        x=self.cmd('director','generate_schedule',{'cycle':'ab'});self.assertEqual(x['result']['status'],'feasible');rows=x['result']['lessons'];self.assertEqual(sum(p['pattern']=='A' and p['group_id']=='4B' and p['subject_id']=='math' for p in rows),2);self.assertEqual(sum(p['pattern']=='B' and p['group_id']=='4B' and p['subject_id']=='math' for p in rows),4)
        self.cmd('director','publish_schedule',{'revision':x['state']['revision'],'cycle':'ab','lessons':rows});self.assertTrue(any(x.get('pattern')=='B' for x in self.store.get()['schedule']))
    def test_plan_metrics_and_compare(self):
        x=self.cmd('director','generate_schedule',{'priority':'teacher'})['result'];self.assertEqual(x['status'],'feasible');self.assertEqual(x['metrics']['lessons'],len(x['lessons']));self.assertEqual(x['priority'],'teacher')
        from planning import metrics
        p=x['lessons'][0];m=metrics([{**p,'slot':0},{**p,'slot':2}]);self.assertEqual(m['teacher_gaps'],1);self.assertEqual(m['student_gaps'],len(p['student_ids']))
    def test_diagnostics_read_only(self):
        s=self.store.get();q=next(q for q in s['requirements'] if q['teacher_id']=='t1');s['availability']=[['t1',d,h] for d in range(5) for h in range(8)];self.write(s);res=self.cmd('director','schedule_diagnostics',{'pattern':'A'})['result'];self.assertTrue(any(i['code']=='teacher_overload' for i in res['issues']));self.assertEqual(self.store.get()['revision'],s['revision'])
        with self.assertRaises(DomainError):self.cmd('student','organization_report',{})
    def test_alternatives_and_readonly(self):
        s=self.store.get();d=day_of(monday(),7);s['calendar_days'].append({'id':day_of(d,1),'date':day_of(d,1),'label':'Wolne','kind':'no_lessons'});self.write(s);r=self.cmd('teacher','assessment_alternatives',{'group_id':'4B','subject_id':'math','date':d})['result'];self.assertTrue(r);self.assertNotIn(day_of(d,1),[x['date'] for x in r]);self.assertEqual(self.store.get()['revision'],s['revision'])
    def test_batch_justification_atomic(self):
        s=self.store.get();l=next(l for l in s['lessons'] if l['attendance'].get('s1')=='absent');d={'student_id':'s1','lesson_ids':[l['id'],'bad'],'body':'Fikcyjny powód'}
        with self.assertRaises(DomainError):self.cmd('parent','request_batch',d)
        self.assertFalse(self.store.get()['requests']);r=self.cmd('parent','request_batch',{**d,'lesson_ids':[l['id']]});self.assertEqual(r['result']['count'],1)
    def test_leave_school_history_and_reject(self):
        s=self.store.get();d={'student_id':'s1','confirm':find(s['students'],'s1')['name'],'reason':'Zmiana szkoły','revision':s['revision']}
        with self.assertRaises(DomainError):self.cmd('secretary','leave_school',d)
        s['lessons']=[];self.write(s);self.cmd('secretary','leave_school',d);s2=self.store.get();self.assertFalse(find(s2['students'],'s1')['active']);self.assertEqual(s2['grades'],s['grades']);self.assertFalse(any('s1' in x['student_ids'] for x in s2['requirements']+s2['groups']+s2['schedule']))
        with self.assertRaises(DomainError):self.grade()
    def test_batch_lessons_atomic(self):
        s=self.store.get();rows=[]
        from server import today
        for p in s['schedule']:
            day=day_of(s['week'],p['day'])
            if p['teacher_id']=='t1' and day<=today():
                rows.append({'plan_id':p['id'],'date':day,'topic':'Zbiorczy temat','attendance':{x:'present' for x in p['student_ids']}})
        self.assertTrue(rows);s['lessons']=[];self.write(s);bad={**rows[0],'plan_id':'bad'}
        with self.assertRaises(DomainError):self.cmd('teacher','save_lessons_batch',{'rows':[rows[0],bad]})
        self.assertFalse(self.store.get()['lessons']);r=self.cmd('teacher','save_lessons_batch',{'rows':rows[:2]});self.assertEqual(r['result']['count'],min(len(rows),2))
    def test_targeted_user_revision_and_diff(self):
        rev=self.store.revision('demo');self.assertEqual(self.store.active_user('demo','teacher')['id'],'teacher');self.cmd('admin','set_account_active',{'id':'teacher','active':False});self.assertIsNone(self.store.active_user('demo','teacher'));self.assertEqual(self.store.revision('demo'),rev+1)
        # Verify write path reuses its snapshot rather than rescanning all entity tables.
        original=self.store.sql;queries=[]
        def traced(c,q,args=()):queries.append(q);return original(c,q,args)
        self.store.sql=traced;self.cmd('student','task',{'title':'Zadanie','date':day_of(monday(),7)});self.assertFalse(any(q.startswith('SELECT rid,pos,body FROM e_') and 'ORDER BY' not in q for q in queries))
