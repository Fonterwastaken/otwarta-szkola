import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, DomainError, find, projection, candidates
from domain import day_of
from extensions import calendar_view
from school_year import readiness, expected

class YearLifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(str(Path(self.tmp.name)/'test.sqlite'))
    def tearDown(self): self.tmp.cleanup()
    def cmd(self,u,a,d=None): return self.store.change(u,a,d or {})['result']
    def complete(self):
        s=self.store.get();actors={u.get('teacher_id'):u['id'] for u in s['users'] if u['role']=='teacher'}
        for q in s['requirements']:
            self.cmd(actors[q['teacher_id']],'classification_batch',{'revision':self.store.get()['revision'],'subject_id':q['subject_id'],'term':'annual','rows':[{'student_id':sid,'value':4,'published':True} for sid in q['student_ids']]})
        for st in s['students']:self.cmd('director','conduct_grade',{'student_id':st['id'],'term':'annual','value':'Dobre','published':True})
    def test_ready_readonly_and_close_blocked(self):
        s=self.store.get();p=self.cmd('director','year_preview');self.assertEqual(p['counts']['missing_annual'],len(expected(s)));self.assertFalse(p['ready']);self.assertEqual(self.store.get()['revision'],s['revision']);self.assertRaises(DomainError,self.cmd,'director','year_close',{'revision':s['revision'],'confirm':s['school']['year'],'decisions':[]});self.assertRaises(DomainError,self.cmd,'student','year_preview')
    def test_full_rollover_and_historical_privacy(self):
        self.complete();s=self.store.get();self.assertTrue(readiness(s)['ready']);dec=[{'student_id':x['id'],'status':'graduated' if x['class_id']=='4B' else 'promoted','target_group':'3A'} for x in s['students']]
        self.assertRaises(DomainError,self.cmd,'director','year_close',{'revision':s['revision'],'confirm':s['school']['year'],'decisions':dec[:-1]})
        self.assertEqual(self.store.get()['archives'],[])
        arc=self.cmd('director','year_close',{'revision':s['revision'],'confirm':s['school']['year'],'decisions':dec});self.assertEqual(arc['status'],'closed-demo');self.assertRaises(DomainError,self.cmd,'teacher','classification',{'student_id':'s1','subject_id':'math','term':'annual','value':6,'published':True,'version':1})
        next=self.cmd('director','next_year_preview');self.assertEqual(next['continuing'],4);self.assertEqual(next['leaving'],4);self.assertRaises(DomainError,self.cmd,'director','next_year_start',{'revision':next['revision']-1,'confirm':next['year']})
        self.cmd('director','next_year_start',{'revision':next['revision'],'confirm':next['year']});new=self.store.get();self.assertEqual(new['school']['year'],next['year']);self.assertEqual(new['grades'],[]);self.assertEqual(new['schedule'],[]);self.assertEqual(new['groups'][0]['id'],'3A');self.assertFalse(find(new['students'],'s1')['active']);self.assertEqual(find(new['students'],'s5')['class_id'],'3A');self.assertEqual(len(json.loads(new['archives'][0]['payload'])['grades']),len(s['grades']));
        hist=self.cmd('student','historical_results',{'id':arc['id'],'student_id':'s1'});self.assertTrue(hist['grades']);self.assertTrue(all(g['student_id']=='s1' for g in hist['grades']));self.assertRaises(DomainError,self.cmd,'student','historical_results',{'id':arc['id'],'student_id':'s2'});self.assertRaises(DomainError,self.cmd,'teacher','historical_results',{'id':arc['id'],'student_id':'s1'});
        self.cmd('director','create_assignment',{'group_id':'3A','subject_id':'math','teacher_id':'t1','hours':5,'room_type':'general'});plan=self.cmd('director','generate_schedule');self.assertEqual(len(plan['lessons']),5);self.cmd('director','publish_schedule',{'lessons':plan['lessons'],'revision':self.store.get()['revision']});self.assertEqual(self.store.get()['week'],next['week'])
    def test_classification_batch_atomic_and_scope(self):
        s=self.store.get();d={'revision':s['revision'],'subject_id':'math','term':'annual','rows':[{'student_id':'s1','value':4,'published':True},{'student_id':'s2','value':9,'published':True}]};self.assertRaises(DomainError,self.cmd,'teacher','classification_batch',d);self.assertEqual(self.store.get()['classifications'],[]);self.assertRaises(DomainError,self.cmd,'student','classification_batch',d);self.assertRaises(DomainError,self.cmd,'teacher2','classification_batch',{**d,'rows':[d['rows'][0]]})
    def test_conduct_version_and_report_scope(self):
        d={'student_id':'s1','term':'annual','value':'Dobre','published':False};self.cmd('director','conduct_grade',d);self.assertEqual(projection(self.store.get(),find(self.store.get()['users'],'student'))['conduct'],[]);self.assertRaises(DomainError,self.cmd,'director','conduct_grade',{**d,'published':True,'version':0});self.cmd('director','conduct_grade',{**d,'published':True,'version':1});r=self.cmd('student','report_preview',{'student_id':'s1'});self.assertFalse(r['official']);self.assertEqual(r['conduct'],'Dobre');self.assertRaises(DomainError,self.cmd,'student','report_preview',{'student_id':'s2'});self.assertRaises(DomainError,self.cmd,'teacher','conduct_grade',d)
    def test_calendar_exception_preserves_history(self):
        s=self.store.get();dt=day_of(s['week'],7);self.cmd('director','calendar_day',{'date':dt,'label':'Dzień wolny','revision':s['revision']});n=self.store.get();v=calendar_view(n,find(n['users'],'student'),dt);self.assertTrue(all(l['cancelled'] and l['exception']=='Dzień wolny' for l in v['schedule'] if l['date']==dt));self.assertTrue(any(l['date']!=dt and not l['cancelled'] for l in v['schedule']));self.assertEqual(n['lessons'],s['lessons']);self.assertRaises(DomainError,self.cmd,'director','absence',{'teacher_id':'t1','date':dt});self.assertRaises(DomainError,self.cmd,'director','calendar_day',{'date':s['lessons'][0]['date'],'label':'X','revision':n['revision']});self.cmd('director','calendar_remove',{'date':dt,'revision':n['revision']});self.assertEqual(self.store.get()['calendar_days'],[])
    def test_future_batch_substitution_and_publish(self):
        s=self.store.get();dt=day_of(s['week'],7);self.cmd('director','absence_batch',{'date':dt,'teacher_ids':['t1','t3']});n=self.store.get();drafts=n['substitutions'];self.assertTrue(drafts);self.assertTrue(all(x['date']==dt for x in drafts));chosen=[q for q in drafts if q['teacher_id']];self.assertTrue(chosen);keys=[(find(n['schedule'],q['plan_id'])['slot'],q['teacher_id']) for q in chosen];self.assertEqual(len(keys),len(set(keys)));self.assertTrue(all(t not in ('t1','t3') for _,t in keys));v=calendar_view(n,find(n['users'],'director'),dt);self.assertEqual(len(v['substitutions']),len(drafts));rows=[{'id':q['id'],'teacher_id':q['teacher_id'],'cancelled':False} for q in chosen];bad=rows+[{'id':'bad','cancelled':True}];self.assertRaises(DomainError,self.cmd,'director','substitution_batch',{'revision':n['revision'],'rows':bad});self.assertEqual(self.store.get()['substitutions'],drafts);self.cmd('director','substitution_batch',{'revision':n['revision'],'rows':rows});n=self.store.get();self.assertTrue(all(find(n['substitutions'],q['id'])['status']=='published' for q in chosen));self.assertRaises(DomainError,self.cmd,'director','absence',{'teacher_id':chosen[0]['teacher_id'],'date':dt});self.cmd('director','substitute',{'id':chosen[0]['id'],'cancelled':True,'correct':True,'revision':n['revision']});self.assertTrue(find(self.store.get()['substitutions'],chosen[0]['id'])['cancelled'])
    def test_recalculate_substitutions_preserves_published_and_scope(self):
        s=self.store.get();dt=day_of(s['week'],7)
        self.cmd('director','absence_batch',{'date':dt,'teacher_ids':['t1','t3']})
        n=self.store.get();ready=[q for q in n['substitutions'] if q['teacher_id']]
        self.assertTrue(ready)
        first=ready[0];self.cmd('director','substitute',{'id':first['id'],'teacher_id':first['teacher_id'],'cancelled':False})
        n=self.store.get();published=find(n['substitutions'],first['id']).copy()
        self.assertTrue(any(q['status']=='draft' for q in n['substitutions']))
        args={'week':dt,'revision':n['revision']}
        self.assertRaises(DomainError,self.cmd,'teacher','recalculate_substitutions',args)
        self.assertRaises(DomainError,self.cmd,'director','recalculate_substitutions',{**args,'revision':-1})
        r=self.cmd('director','recalculate_substitutions',args);n=self.store.get()
        self.assertEqual(find(n['substitutions'],first['id']),published)
        drafts=[q for q in n['substitutions'] if q['status']=='draft'];self.assertEqual(r['ready']+r['missing'],len(drafts))
        keys=[(find(n['schedule'],q['plan_id'])['slot'],q['teacher_id']) for q in n['substitutions'] if q['teacher_id']]
        self.assertEqual(len(keys),len(set(keys)))
    def test_hours_count_only_recorded_lessons(self):
        s=self.store.get();r=self.cmd('director','hours_report',{'start':s['week'],'end':day_of(s['week'],4)});self.assertEqual(sum(x['lessons'] for x in r['rows']),len(s['lessons']));self.assertFalse(r['official']);self.assertRaises(DomainError,self.cmd,'student','hours_report',{'start':s['week'],'end':day_of(s['week'],4)})
    def test_cross_year_archive_old_format_cannot_roll(self):
        self.cmd('director','archive_year');self.assertRaises(DomainError,self.cmd,'director','next_year_preview')

    def test_calendar_range_terms_and_empty_class(self):
        s=self.store.get();start,end=s['school']['year'].split('/');self.cmd('director','set_terms',{'split':end+'-02-01','revision':s['revision']});self.assertEqual(len(self.store.get()['terms']),2)
        self.cmd('director','create_class',{'name':'1C'});n=self.store.get();self.assertIn('1C',[g['id'] for g in projection(n,find(n['users'],'secretary'))['groups']]);self.cmd('secretary','add_student',{'name':'Nowy uczeń demo','group_id':'1C'});self.assertEqual(len(find(self.store.get()['groups'],'1C')['student_ids']),1)
        n=self.store.get();dt=day_of(n['week'],7);self.cmd('director','calendar_range',{'start':dt,'end':day_of(dt,6),'label':'Dni wolne','revision':n['revision']});self.assertEqual(len(self.store.get()['calendar_days']),5)
    def test_move_recurring_lesson_preserves_past_version(self):
        s=self.store.get();p=next(x for x in s['schedule'] if any(l['plan_id']==x['id'] for l in s['lessons']));self.cmd('director','move_lesson',{'id':p['id'],'revision':s['revision'],'day':p['day'],'slot':p['slot'],'room_id':p['room_id']});n=self.store.get();self.assertEqual(n['lessons'],s['lessons']);self.assertEqual(n['schedule_history'][-1]['schedule'],s['schedule']);self.assertNotIn(p['id'],[x['id'] for x in n['schedule']])
