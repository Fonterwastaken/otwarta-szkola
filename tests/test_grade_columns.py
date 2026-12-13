import unittest
from server import command
from seed import seed
from storage import upgrade
class GradeColumns(unittest.TestCase):
    def test_column_identity_and_correction(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'] and len(x['student_ids'])>=2)
        d=dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Test',weight=1,published=False,rows=[dict(student_id=x,value=5) for x in q['student_ids'][:2]])
        r=command(s,u,'bulk_grades',d);r2=command(s,u,'bulk_grades',d)
        self.assertNotEqual(r['column_id'],r2['column_id'])
        g=[x for x in s['grades'] if x.get('column_id')==r['column_id']]
        self.assertEqual(len(g),2);self.assertFalse(any(x['published'] for x in g))
        command(s,u,'save_grade',{**g[0],'value':6})
        self.assertEqual(next(x for x in s['grades'] if x['id']==g[0]['id'])['column_id'],r['column_id'])

    def test_empty_column_scoped_results_and_publication(self):
        from server import DomainError
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'] and len(x['student_ids'])>=2)
        d=dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Empty column',weight=2,kind='points',maximum=20)
        col=command(s,u,'create_grade_column',d)['column_id']
        self.assertFalse(any(g.get('column_id')==col for g in s['grades']))
        with self.assertRaises(DomainError):command(s,next(x for x in s['users'] if x['id']=='student'),'column_results',dict(column_id=col,version=1,rows=[dict(student_id=q['student_ids'][0],value=15)]))
        command(s,u,'column_results',dict(column_id=col,version=1,rows=[dict(student_id=q['student_ids'][0],value=15)]))
        g=next(x for x in s['grades'] if x.get('column_id')==col)
        self.assertEqual(g['points'],15);self.assertFalse(g['published'])
        with self.assertRaises(DomainError):command(s,u,'publish_grade_column',dict(column_id=col,version=1))
        command(s,u,'publish_grade_column',dict(column_id=col,version=2))
        self.assertTrue(g['published'])
        with self.assertRaises(DomainError):command(s,u,'column_results',dict(column_id=col,version=3,rows=[dict(student_id=q['student_ids'][0],value=16,version=g['version'])]))

    def test_persistent_empty_column(self):
        import tempfile
        from pathlib import Path
        from server import Store
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'school.db');store=Store(path);s=store.get()
            u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
            col=store.change(u['id'],'create_grade_column',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Persistent',weight=1,kind='numeric'))['result']['column_id']
            fresh=Store(path).get()
            self.assertTrue(any(x['id']==col for x in fresh['grade_columns']))
            self.assertFalse(any(g.get('column_id')==col for g in fresh['grades']))

    def test_homogeneous_bulk_becomes_editable_column(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'] and len(x['student_ids'])>=2)
        r=command(s,u,'bulk_grades',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Series',weight=1,published=False,rows=[dict(student_id=q['student_ids'][0],value=5)]))
        col=next(x for x in s['grade_columns'] if x['id']==r['column_id'])
        command(s,u,'column_results',dict(column_id=col['id'],version=1,rows=[dict(student_id=q['student_ids'][1],value=4)]))
        self.assertEqual(len([g for g in s['grades'] if g.get('column_id')==col['id']]),2)
    def test_favorite_class_keeps_preferences(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id']);pair=q['group_id']+'|'+q['subject_id']
        command(s,u,'favorite_class',dict(pair=pair));command(s,u,'preferences',dict(theme='dark'))
        self.assertEqual(s['preferences'][u['id']]['favorite_classes'],[pair])
        command(s,u,'favorite_class',dict(pair=pair));self.assertEqual(s['preferences'][u['id']]['favorite_classes'],[])

    def test_calendar_workload_is_bounded_and_authorized(self):
        from server import today,DomainError
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
        args=dict(group_id=q['group_id'],subject_id=q['subject_id'],start=today())
        rows=command(s,u,'assessment_calendar',args)
        self.assertEqual(len(rows),42)
        self.assertTrue(all('overlaps' not in row for row in rows))
        with self.assertRaises(DomainError):command(s,next(x for x in s['users'] if x['id']=='student'),'assessment_calendar',args)

    def test_published_column_correction_preserves_metadata_and_history(self):
        from server import DomainError
        from copy import deepcopy
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
        col_id=command(s,u,'create_grade_column',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Punkty',weight=2,kind='points',maximum=20))['column_id']
        command(s,u,'column_results',dict(column_id=col_id,version=1,rows=[dict(student_id=q['student_ids'][0],value=15)]))
        command(s,u,'publish_grade_column',dict(column_id=col_id,version=2))
        g=next(x for x in s['grades'] if x.get('column_id')==col_id);col=next(x for x in s['grade_columns'] if x['id']==col_id)
        payload={**g,'value':16}
        for change in ({'maximum':25},{'weight':3},{'title':'Inna nazwa'},{'published':False},{'kind':'numeric','value':5}):
            before=deepcopy(s)
            with self.assertRaises(DomainError):command(s,u,'save_grade',{**payload,**change})
            self.assertEqual(s,before)
        command(s,u,'save_grade',payload)
        updated=next(x for x in s['grades'] if x['id']==g['id'])
        self.assertEqual(updated['points'],16);self.assertEqual(updated['version'],g['version']+1);self.assertTrue(updated['published'])
        self.assertEqual(col['version'],4)
        self.assertTrue(any(x.get('record',{}).get('id')==g['id'] and x['record'].get('points')==15 for x in s['audit']))
        with self.assertRaises(DomainError):command(s,u,'save_grade',payload)

    def test_bulk_publish_invalidates_column_version(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
        result=command(s,u,'bulk_grades',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Draft',weight=1,published=False,rows=[dict(student_id=q['student_ids'][0],value=5)]))
        col=next(x for x in s['grade_columns'] if x['id']==result['column_id'])
        command(s,u,'publish_grades',dict(group_id=q['group_id'],subject_id=q['subject_id']))
        self.assertEqual(col['version'],2)

    def test_published_column_metadata_correction_is_explicit_atomic_and_audited(self):
        from server import DomainError
        from copy import deepcopy
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
        cid=command(s,u,'create_grade_column',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Test',weight=1,kind='numeric'))['column_id']
        command(s,u,'column_results',dict(column_id=cid,version=1,rows=[dict(student_id=q['student_ids'][0],value=5)]))
        command(s,u,'publish_grade_column',dict(column_id=cid,version=2))
        col=next(x for x in s['grade_columns'] if x['id']==cid)
        payload=dict(column_id=cid,version=3,title='Korekta nazwy',weight=2,confirm_published=True,published_count=1,reason='Błędna waga')
        for change in ({'confirm_published':False},{'reason':''},{'published_count':0},{'version':2}):
            before=deepcopy(s)
            with self.assertRaises(DomainError):command(s,u,'column_metadata',{**payload,**change})
            self.assertEqual(s,before)
        command(s,u,'column_metadata',payload)
        g=next(x for x in s['grades'] if x.get('column_id')==cid)
        self.assertEqual((g['title'],g['weight'],g['value'],g['published']),(payload['title'],2,5,True))
        self.assertEqual(col['version'],4)
        self.assertTrue(any(x.get('action')=='column_metadata_previous' and x.get('reason')==payload['reason'] for x in s['audit']))
        self.assertTrue(any(x.get('action')=='grade_previous' and x.get('reason')==payload['reason'] for x in s['audit']))

    def test_save_and_publish_is_atomic_with_count_and_versions(self):
        import tempfile
        from pathlib import Path
        from server import Store, DomainError
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/'school.db'));s=store.get()
            u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'] and len(x['student_ids'])>=2)
            col=store.change(u['id'],'create_grade_column',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Jedna publikacja',weight=1,kind='numeric'))['result']['column_id']
            a,b=q['student_ids'][:2]
            store.change(u['id'],'column_results',dict(column_id=col,version=1,rows=[dict(student_id=a,value=4)]))
            before=store.get()
            data=dict(column_id=col,version=2,rows=[dict(student_id=b,value=5)],publish=True,publish_count=2)
            with self.assertRaises(DomainError):store.change(u['id'],'column_results',{**data,'publish_count':1})
            self.assertEqual(store.get()['grades'],before['grades'])
            with self.assertRaises(DomainError):store.change(u['id'],'column_results',{**data,'rows':[dict(student_id=b,value=7)]})
            self.assertEqual(store.get()['grades'],before['grades'])
            store.change(u['id'],'column_results',data,request_id='atomic-publish-123')
            store.change(u['id'],'column_results',data,request_id='atomic-publish-123')
            after=store.get();grades=[g for g in after['grades'] if g.get('column_id')==col]
            self.assertEqual(len(grades),2);self.assertTrue(all(g['published'] for g in grades))
            self.assertEqual(next(c for c in after['grade_columns'] if c['id']==col)['version'],3)
            self.assertTrue(any(g['student_id']==a and g['value']==4 for g in grades))
            self.assertTrue(any(g['student_id']==b and g['value']==5 for g in grades))
