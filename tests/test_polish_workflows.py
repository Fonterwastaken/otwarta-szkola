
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
        self.assertTrue(all(set(g['ids'])<=allowed and g['count']==len(g['ids']) for g in groups))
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

    def test_move_preview_read_only_and_validates_actual_plan(self):
        from server import Store
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/'school.db'));s=store.get()
            p=s['schedule'][0]
            args=dict(id=p['id'],day=p['day'],slot=p['slot'],room_id=p['room_id'],revision=s['revision'])
            res=store.change('director','preview_move_lesson',args)['result']
            self.assertTrue(res['valid'])
            self.assertEqual(store.get(),s)
            other=next(x for x in s['schedule'] if x['id']!=p['id'] and x['teacher_id']==p['teacher_id'])
            conflict={**args,'day':other['day'],'slot':other['slot'],'room_id':other['room_id']}
            res=store.change('director','preview_move_lesson',conflict)['result']
            self.assertFalse(res['valid']);self.assertTrue(res['errors'])
            with self.assertRaises(DomainError):store.change('director','move_lesson',conflict)
            with self.assertRaises(DomainError):store.change('teacher','preview_move_lesson',args)
            self.assertEqual(store.get(),s)

    def test_class_context_is_private_and_persistent(self):
        from server import Store
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'school.db');store=Store(path);s=store.get()
            u=next(x for x in s['users'] if x['id']=='teacher');q=next(x for x in s['requirements'] if x['teacher_id']==u['teacher_id'])
            pair=q['group_id']+'|'+q['subject_id']
            args=dict(pair=pair,view='grades',sort='name',term='all')
            store.change('teacher','class_context',args)
            updated=store.get()
            self.assertEqual(updated['revision'],s['revision'])
            self.assertEqual(updated['audit'],s['audit'])
            store.change('teacher','preferences',dict(theme='dark'))
            fresh=Store(path).get()
            self.assertEqual(projection(fresh,u)['preferences']['last_class'],pair)
            self.assertEqual(projection(fresh,u)['preferences']['class_contexts'][pair]['view'],'grades')
            student=next(x for x in fresh['users'] if x['id']=='student')
            self.assertNotIn('class_contexts',projection(fresh,student)['preferences'])
            for actor,data in [('student',args),('teacher',{**args,'pair':'bad|bad'}),('teacher',{**args,'view':'bad'})]:
                with self.assertRaises(DomainError):store.change(actor,'class_context',data)

    def test_large_recipient_group_does_not_expand_send_authority(self):
        s=upgrade(seed());t=next(x for x in s['users'] if x['id']=='teacher')
        q=next(x for x in s['requirements'] if x['teacher_id']==t['teacher_id'])
        g=next(x for x in s['groups'] if x['id']==q['group_id'])
        for i in range(25):
            sid='synthetic-'+str(i);actor='parent-'+sid
            s['students'].append(dict(id=sid,name='Synthetic',class_id=g['id'],number=100+i,active=True))
            if sid not in q['student_ids']:q['student_ids'].append(sid)
            if sid not in g['student_ids']:g['student_ids'].append(sid)
            s['users'].append(dict(id=actor,name='Synthetic guardian',role='parent',children=[sid],active=True))
        result=projection(s,t)
        group=next(x for x in result['contact_groups'] if x['name']==g['name']+' · Opiekunowie')
        self.assertGreater(group['count'],20)
        self.assertTrue(set(group['ids'])<={x['id'] for x in result['contacts']})
        with self.assertRaises(DomainError):command(s,t,'send_message',dict(to=group['ids'],title='Test',body='Treść'))
        batch=group['ids'][:20]
        command(s,t,'send_message',dict(to=batch,title='Test',body='Treść'))
        self.assertEqual(s['messages'][-1]['to'],batch)
        receiver=next(x for x in s['users'] if x['id']==batch[0])
        self.assertEqual(next(x for x in projection(s,receiver)['messages'] if x['id']==s['messages'][-1]['id'])['to'],[receiver['id']])

    def test_overview_marker_is_child_scoped_and_not_a_register_change(self):
        from datetime import datetime, timezone, timedelta
        from server import Store
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/'school.db'));s=store.get()
            parent=next(x for x in s['users'] if x['id']=='parent')
            sid=parent['children'][0];other=parent['children'][1]
            now=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
            store.change('parent','overview_seen',dict(student_id=sid,at=now))
            fresh=store.get()
            self.assertEqual(fresh['revision'],s['revision'])
            self.assertEqual(fresh['audit'],s['audit'])
            self.assertEqual(fresh['outbox'],s['outbox'])
            self.assertEqual(projection(fresh,parent)['preferences']['overview_seen'],{sid:now})
            self.assertNotIn(other,projection(fresh,parent)['preferences']['overview_seen'])
            with self.assertRaises(DomainError):store.change('student','overview_seen',dict(student_id=other,at=now))
            with self.assertRaises(DomainError):store.change('parent','overview_seen',dict(student_id=sid,at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()))

    def test_schedule_notification_has_exact_published_week(self):
        from notifications import emit_events
        s=upgrade(seed())
        before={k:copy.deepcopy(s[k]) for k in ('grades','messages','requests','assessments','documents')}
        emit_events(before,s,'director','publish_schedule')
        event=next(x for x in s['outbox'] if x['kind']=='plan')
        self.assertEqual(event['target_week'],s['week'])

    def test_school_clock_uses_warsaw_midnight_and_dst(self):
        from datetime import datetime, timezone
        from domain import school_today
        self.assertEqual(school_today(datetime(2026,12,12,23,30,tzinfo=timezone.utc)).isoformat(),'2026-12-13')
        self.assertEqual(school_today(datetime(2026,7,10,22,30,tzinfo=timezone.utc)).isoformat(),'2026-07-11')
        self.assertEqual(school_today(datetime(2026,12,12,22,30,tzinfo=timezone.utc)).isoformat(),'2026-12-12')

    def test_next_school_day_is_complete_child_scoped_and_skips_holidays(self):
        from datetime import date,timedelta
        from unittest.mock import patch
        from extensions import calendar_view
        s=upgrade(seed());monday=date.fromisoformat(s['week']);start=monday-timedelta(days=1)
        holiday=monday.isoformat();s['calendar_days']=[{'id':holiday,'date':holiday,'label':'Dzień wolny','kind':'no_lessons'}]
        with patch('server.school_today',return_value=start):
            for actor in ('student','parent','teacher'):
                u=next(x for x in s['users'] if x['id']==actor);v=projection(s,u)
                rows=v['next_school_day_lessons']
                self.assertTrue(rows)
                self.assertTrue(all(x['date']>holiday for x in rows))
                if actor=='teacher':
                    self.assertTrue(all(x['teacher_id']==u['teacher_id'] for x in rows))
                    self.assertEqual(len({x['date'] for x in rows}),1)
                else:
                    allowed={x['id'] for x in v['students']}
                    self.assertTrue(all(set(x['student_ids'])<=allowed for x in rows))
                    for sid in allowed:
                        actual=[x for x in rows if sid in x['student_ids']]
                        self.assertTrue(actual)
                        self.assertEqual(len({x['date'] for x in actual}),1)
                        self.assertTrue(any(not x['cancelled'] for x in actual))
                        dt=date.fromisoformat(actual[0]['date']);week=(dt-timedelta(days=dt.weekday())).isoformat()
                        expected=[x for x in calendar_view(s,u,week)['schedule'] if x['date']==actual[0]['date'] and sid in x['student_ids']]
                        self.assertEqual({x['id'] for x in actual},{x['id'] for x in expected})
