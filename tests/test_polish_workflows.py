
import unittest
import copy
from seed import seed
from storage import upgrade
from server import command,projection,DomainError,today
class PolishWorkflows(unittest.TestCase):
    def test_group_recipients_and_thread_privacy(self):
        s=upgrade(seed());t=next(x for x in s['users'] if x['id']=='teacher');u=next(x for x in s['users'] if x['id']=='student')
        groups=projection(s,t)['contact_groups'];self.assertTrue(groups)
        allowed={x['id'] for x in projection(s,t)['contacts']}
        self.assertTrue(all(set(g['ids'])<=allowed and len(g['ids'])<=20 for g in groups))
        command(s,t,'send_message',dict(to=[u['id']],title='Test',body='Treść'))
        m=s['messages'][-1];command(s,u,'send_message',dict(to=[t['id']],thread_id=m['thread_id'],body='Odpowiedź'))
        self.assertTrue(s['messages'][-1]['title'].startswith('Re:'))
        command(s,u,'read_thread',dict(id=m['thread_id']))
        self.assertIn(u['id'],m['read_by'])
        other=next(x for x in s['users'] if x['id']=='admin')
        with self.assertRaises(DomainError):command(s,other,'read_thread',dict(id=m['thread_id']))
    def test_new_student_returns_id(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='secretary')
        sid=command(s,u,'add_student',dict(name='Test Nowy',group_id=s['groups'][0]['id']))['student_id']
        self.assertTrue(any(x['id']==sid for x in s['students']))
        gid=s['groups'][0]['id']
        for row in s['groups']+s['requirements']+s['schedule']:
            if row.get('group_id',row.get('id'))==gid:
                self.assertEqual(row['student_ids'].count(sid),1)
            else:
                self.assertNotIn(sid,row['student_ids'])
    def test_admission_capacity_rejection_does_not_mutate(self):
        s=upgrade(seed());u=next(x for x in s['users'] if x['id']=='secretary')
        gid=s['groups'][0]['id'];lesson=next(x for x in s['schedule'] if x['group_id']==gid)
        room=next(x for x in s['rooms'] if x['id']==lesson['room_id']);room['capacity']=len(lesson['student_ids'])
        before=copy.deepcopy(s)
        with self.assertRaises(DomainError):
            command(s,u,'add_student',dict(name='Test Nowy',group_id=gid))
        self.assertEqual(s,before)

