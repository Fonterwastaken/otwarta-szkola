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
