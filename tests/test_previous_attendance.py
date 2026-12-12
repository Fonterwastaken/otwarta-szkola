import unittest
from unittest.mock import patch
from server import command, DomainError
from seed import seed
from storage import upgrade
from domain import day_of

class PreviousAttendance(unittest.TestCase):
    def test_scoped_previous_attendance(self):
        s=upgrade(seed());day=day_of(s['week'],0)
        # Explicit fixture with two consecutive periods and different teachers.
        p,q=s['schedule'][0:2]
        p.update(day=0,slot=0,group_id='4B',student_ids=['s1','s2','s3'],teacher_id='t2',pattern='all')
        q.update(day=0,slot=1,group_id='4B',student_ids=['s1','s2'],teacher_id='t1',pattern='all')
        s['schedule']=[p,q];s['schedule_history']=[];s['lessons']=[dict(id='previous',plan_id=p['id'],date=day,teacher_id='t2',attendance={'s1':'absent','s2':'late','s3':'present'})]
        s['substitutions']=[];u=next(x for x in s['users'] if x['id']=='teacher')
        with patch('server.today',return_value=day),patch('server.day_exception',return_value=None):
            r=command(s,u,'previous_attendance',{'plan_id':q['id'],'date':day})
            self.assertEqual(r['attendance'],{'s1':'absent'})
            self.assertEqual(r['source']['slot'],0)
            self.assertNotIn('teacher_id',r['source'])
            with self.assertRaises(DomainError):command(s,u,'previous_attendance',{'plan_id':p['id'],'date':day})
            with self.assertRaises(DomainError):command(s,next(x for x in s['users'] if x['id']=='student'),'previous_attendance',{'plan_id':q['id'],'date':day})
            s['lessons'].append(dict(plan_id=q['id'],date=day))
            self.assertEqual(command(s,u,'previous_attendance',{'plan_id':q['id'],'date':day})['attendance'],{})
