import unittest
from server import command,projection,DomainError,today
from storage import upgrade
from seed import seed
class SchoolTasks(unittest.TestCase):
    def test_assignment_and_personal_progress(self):
        s=upgrade(seed());t=next(x for x in s['users'] if x['id']=='teacher');u=next(x for x in s['users'] if x['id']=='student');q=next(x for x in s['requirements'] if x['teacher_id']==t['teacher_id'] and u['student_id'] in x['student_ids'])
        tid=command(s,t,'school_task_save',dict(group_id=q['group_id'],subject_id=q['subject_id'],title='Ćwiczenia',description='Strona 20',date=today()))['id']
        v=projection(s,u);self.assertEqual(v['school_tasks'][0]['student_ids'],[u['student_id']])
        command(s,u,'learning_progress',dict(kind='task',target_id=tid,done=True))
        self.assertTrue(projection(s,u)['learning_progress'][0]['done'])
        self.assertFalse(s['school_tasks'][0]['cancelled'])
        with self.assertRaises(DomainError):command(s,u,'school_task_cancel',dict(id=tid,version=1))
        command(s,t,'school_task_cancel',dict(id=tid,version=1))
        self.assertEqual(projection(s,u)['school_tasks'],[])
