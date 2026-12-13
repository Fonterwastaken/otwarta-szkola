"""Skedio local demonstration server. Synthetic data only. Python 3.11+."""
import argparse, copy, csv, io, json, os, secrets, sqlite3, threading, uuid, hashlib, time, ipaddress
import preview as public_preview
from contextlib import contextmanager, nullcontext
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from domain import DAYS,TIMES,STATUSES,monday,day_of,average,attendance_summary,solve_schedule,validate_schedule,week_pattern,pattern_rows,school_today,SCHOOL_TIMEZONE
from seed import seed,ROLES
from storage import Storage
from scheduler import solve as advanced_solve
from school_year import READ_ACTIONS, within_year, day_exception, year_bounds

ROOT=Path(__file__).parent
WEB=ROOT/'web'
class DomainError(Exception): pass
class SessionExpired(DomainError): pass
class DraftConflict(DomainError):
    def __init__(self,current_version,current_value):
        super().__init__('Szkic zmienił się w innym oknie. Wybierz wersję.');self.version=current_version;self.value=current_value

def reject_json_constant(value):
    raise ValueError('Non-finite JSON number')

def require(ok,msg='Brak uprawnień'):
    if not ok: raise DomainError(msg)

def find(rows,id):
    row=next((x for x in rows if x['id']==id),None)
    require(row is not None,'Nie znaleziono rekordu'); return row

def uid(): return uuid.uuid4().hex[:16]
def today(): return school_today().isoformat()
def txt(v,n=200):
    require(isinstance(v,str) and 0<len(v.strip())<=n,'Nieprawidłowa długość tekstu'); return v.strip()
def valid_date(v):
    try: return date.fromisoformat(v).isoformat()
    except (ValueError,TypeError): raise DomainError('Nieprawidłowa data')
def integer(v,lo,hi):
    require(type(v)==int and lo<=v<=hi,'Nieprawidłowa liczba');return v

def related_students(s,u):
    r=u['role']
    if r=='student': return {u['student_id']}
    if r=='parent': return set(u['children'])
    if r in ('director','secretary'): return {x['id'] for x in s['students']}
    if r=='teacher':
        own=u['teacher_id'];ids={v for x in s['requirements'] if x['teacher_id']==own for v in x['student_ids']}
        ids|={v for x in s['substitutions'] if x['status']=='published' and not x.get('cancelled') and x.get('teacher_id')==own and x['date']==today() for v in plan_record(s,x['plan_id'])['student_ids']}
        return ids
    return set()

def can_teach(s,u,group,subject):
    return u['role']=='teacher' and any(x['group_id']==group and x['subject_id']==subject and x['teacher_id']==u['teacher_id'] for x in s['requirements'])

def plan_record(s,id):
    return find(s['schedule']+[p for h in s['schedule_history'] for p in h['schedule']],id)

def effective(s,p,d):
    q=next((x for x in s['substitutions'] if x['plan_id']==p['id'] and x['date']==d and x['status']=='published'),None)
    exception=day_exception(s,d)
    return {**p,'date':d,'cancelled':bool(exception or q and q.get('cancelled')),'changed':bool(exception or q),'exception':exception['label'] if exception else None,'teacher_id':q.get('teacher_id',p['teacher_id']) if q else p['teacher_id'],'room_id':q.get('room_id',p['room_id']) if q else p['room_id']}

def base_projection(s,u):
    r=u['role']; ids=related_students(s,u); own= u.get('teacher_id')
    groups=[g for g in s['groups'] if r in ('director','secretary') or set(g['student_ids'])&ids]
    if r=='teacher':
        own_groups={x['group_id'] for x in s['requirements'] if x['teacher_id']==own}
        own_groups|={plan_record(s,x['plan_id'])['group_id'] for x in s['substitutions'] if x['status']=='published' and x.get('teacher_id')==own and x['date']==today()}
        groups=[g for g in groups if g['id'] in own_groups]
    group_ids={g['id'] for g in groups}
    # Scope education records, not just sidebar links.
    if r=='teacher':
        grades=[g for g in s['grades'] if g['teacher_id']==own]
        lessons=[l for l in s['lessons'] if l['teacher_id']==own]
    elif r in ('student','parent'):
        grades=[g for g in s['grades'] if g['student_id'] in ids and g['published']]
        lessons=[{**l,'attendance':{k:v for k,v in l['attendance'].items() if k in ids}} for l in s['lessons'] if ids.intersection(l['attendance'])]
    elif r=='director': grades=s['grades']; lessons=s['lessons']
    else: grades=[]; lessons=[]
    plan=[]
    for p in pattern_rows(s['schedule'],week_pattern(s['school']['year'],s['week'])):
        e=effective(s,p,day_of(s['week'],p['day']))
        if not within_year(s,e['date']):continue
        if r=='teacher' and e['teacher_id']!=own and p['teacher_id']!=own: continue
        if r in ('student','parent') and not ids.intersection(p['student_ids']): continue
        if r=='admin': continue
        if r in ('student','parent'): e={**e,'student_ids':[x for x in p['student_ids'] if x in ids]}
        plan.append(e)
    visible_requests=[q for q in s['requests'] if q['from']==u['id'] or r in ('director','secretary') or (r=='teacher' and q.get('student_id') in ids and q['type']=='Usprawiedliwienie' and not q.get('form_snapshot') and find(s['lessons'],q['lesson_id'])['teacher_id']==own)]
    # Teachers only receive their own attendance-relevant messages from family, not restricted admin docs.
    return {'me':{**u,'label':ROLES[r]},'school':s['school'],'week':s['week'],'days':DAYS,'times':TIMES,'revision':s['revision'], 'subjects':s['subjects'],'teachers':s['teachers'],'rooms':s['rooms'],'students':[x for x in s['students'] if x['id'] in ids], 'groups':[{**g,'student_ids':[x for x in g['student_ids'] if x in ids]} for g in groups], 'schedule':plan,'lessons':lessons,'grades':grades,'assessments':[a for a in s['assessments'] if a['group_id'] in group_ids and (r!='teacher' or a['teacher_id']==own or a['group_id'] in group_ids)], 'messages':[m for m in s['messages'] if m['from']==u['id'] or u['id'] in m['to']], 'contacts':[{'id':x['id'],'name':x['name'],'role':x['role']} for x in s['users'] if x['id']!=u['id'] and x.get('active',True) and (r in ('director','secretary','teacher') or x['role'] in ('teacher','director','secretary')) and x['role']!='admin' and (r!='teacher' or x['role'] not in ('student','parent') or x.get('student_id') in ids or set(x.get('children',[]))&ids)], 'requests':visible_requests,'substitutions':[x for x in s['substitutions'] if r=='director' or r=='teacher' and (x.get('teacher_id')==own or plan_record(s,x['plan_id'])['teacher_id']==own) or r in ('student','parent') and x['status']=='published' and ids.intersection(plan_record(s,x['plan_id'])['student_ids'])], 'absences':s['absences'] if r=='director' else [],'documents':[d for d in s['documents'] if r in ('director','secretary') or d['student_id'] in ids and r in ('student','parent')], 'requirements':s['requirements'] if r=='director' else [], 'audit':[{k:v for k,v in a.items() if k!='record'} for a in s['audit'][-100:]] if r in ('director','admin') else [],'personal_tasks':[t for t in s['personal_tasks'] if t['owner']==u['id']], 'preferences':s['preferences'].get(u['id'],{})}

def projection(s,u):
    from extensions import extra_projection
    v=base_projection(s,u)
    v['school_timezone']=SCHOOL_TIMEZONE
    v['school_date']=today()
    v['me']={k:x for k,x in v['me'].items() if k not in ('password_hash','password_salt','oidc_issuer','oidc_sub')}
    if u['role'] in ('student','parent'):
        v['messages']=[{**m,'to':[u['id']] if m['from']!=u['id'] else m['to'],'read_by':[u['id']] if u['id'] in m['read_by'] else []} for m in v['messages']]
    # A school-wide notice must not disclose the audience or read receipts to other recipients.
    v['messages']=[{**m,'to':[u['id']],'read_by':[u['id']] if u['id'] in m['read_by'] else []} if m.get('schoolwide') and m['from']!=u['id'] else m for m in v['messages']]
    if u['role'] in ('teacher','student','parent'):
        from extensions import plan_for
        start=school_today()
        ids=related_students(s,u);teacher=u['role']=='teacher';remaining=set(ids) if not teacher else {'teacher'}
        future=[];next_day=[];plans={}
        for offset in range(1,29):
            dt=start+timedelta(days=offset);day=dt.isoformat()
            if dt.weekday()>4 or not within_year(s,day) or day_exception(s,day):continue
            week=monday(day)
            if week not in plans:plans[week]=sorted(plan_for(s,week),key=lambda x:x['slot'])
            found=set()
            for p in plans[week]:
                if p['day']!=dt.weekday():continue
                e=effective(s,p,day)
                visible=remaining.intersection(p['student_ids']) if not teacher else remaining if e['teacher_id']==u.get('teacher_id') else set()
                if not visible:continue
                item={k:e[k] for k in ('id','date','slot','subject_id','room_id','group_id','teacher_id','changed','cancelled') if k in e}|{'student_ids':sorted(visible) if not teacher else []}
                next_day.append(item)
                if not e['cancelled']:
                    new=visible-found
                    if new:
                        future.append({**item,'student_ids':sorted(new) if not teacher else []})
                        found.update(new)
            # Each child (or teacher) gets the whole first day with active lessons.
            if found:
                if not teacher:
                    for item in next_day:
                        if item['date']==day:item['student_ids']=[sid for sid in item['student_ids'] if sid in found]
                remaining-=found
            else:
                next_day=[item for item in next_day if item['date']!=day]
            if not remaining:break
        v['next_school_day_lessons']=[x for x in next_day if teacher or x['student_ids']]
        v['next_school_lessons']=future
    task_ids=related_students(s,u)
    v['school_tasks']=[x for x in s.get('school_tasks',[]) if (u['role']=='teacher' and x['teacher_id']==u.get('teacher_id') and can_teach(s,u,x['group_id'],x['subject_id'])) or u['role']=='director' or (u['role'] in ('student','parent') and not x.get('cancelled') and task_ids.intersection(x['student_ids']))]
    if u['role'] in ('student','parent'):
        v['school_tasks']=[{**x,'student_ids':[sid for sid in x['student_ids'] if sid in task_ids]} for x in v['school_tasks']]
    v['learning_progress']=[x for x in s.get('learning_progress',[]) if u['role']=='student' and x['student_id']==u.get('student_id')]
    allowed={x['id'] for x in v['contacts']};v['contact_groups']=[]
    if u['role'] in ('teacher','director','secretary'):
        for g in v['groups']:
            members=set(g['student_ids'])
            for role,label in [('student','Uczniowie'),('parent','Opiekunowie')]:
                recipients=[x['id'] for x in s['users'] if x['id'] in allowed and x['role']==role and (x.get('student_id') in members or members.intersection(x.get('children',[])))]
                if recipients:v['contact_groups'].append({'name':g['name']+' · '+label,'ids':recipients,'count':len(recipients)})
    v['grade_columns']=[x for x in s.get('grade_columns',[]) if u['role']=='teacher' and x['teacher_id']==u.get('teacher_id') and can_teach(s,u,x['group_id'],x['subject_id'])]
    v['teaching_assignments']=[{k:x[k] for k in ('group_id','subject_id','student_ids')} for x in s['requirements'] if u['role']=='teacher' and x['teacher_id']==u.get('teacher_id')]
    from attachments import project_attachments,binary_enabled
    v['attachments']=project_attachments(s,v['messages']);v['binary_attachments']=binary_enabled()
    from school_workflows import project
    return project(s,u,extra_projection(s,u,v))

class Store(Storage):
    def verify_session(self,c,tenant,actor,proof):
        if proof is None:return
        digest,mode=proof
        row=self.sql(c,'SELECT 1 FROM auth_sessions_v2 WHERE digest=? AND tenant=? AND actor=? AND mode=? AND expires>?',(digest,tenant,actor,mode,int(time.time()))).fetchone()
        if not row:raise SessionExpired('Sesja wygasła')
    def authenticated_state(self,tenant,actor,proof):
        with self.connect() as c:
            if self.pg:self.sql(c,'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            else:self.sql(c,'BEGIN')
            self.verify_session(c,tenant,actor,proof)
            try:s=self.read(c,tenant)
            except KeyError:raise SessionExpired('Sesja wygasła') from None
            u=next((x for x in s['users'] if x['id']==actor and x.get('active',True)),None)
            if not u:raise SessionExpired('Sesja wygasła')
            return s,u
    def change(self,user_id,action,data,tenant='demo',request_id=None,session_proof=None):
        readonly=action in ('week_view','download_archive','export_xml','generate_schedule','download_attachment','assessment_workload','assessment_calendar','assessment_alternatives','organization_report','schedule_diagnostics','previous_attendance','substitution_candidates','preview_move_lesson') or action in READ_ACTIONS
        with (self.lock if not readonly and not self.pg else nullcontext()),self.connect() as c:
            if not self.pg:self.sql(c,'BEGIN' if readonly else 'BEGIN IMMEDIATE')
            elif readonly:self.sql(c,'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            baseline={}
            try:s=self.read(c,tenant,lock=not readonly,baseline=baseline if not readonly else None)
            except KeyError:
                if session_proof is not None:raise SessionExpired('Sesja wygasła') from None
                raise
            self.verify_session(c,tenant,user_id,session_proof);u=find(s['users'],user_id);require(u.get('active',True))
            require(isinstance(data,dict),'Nieprawidłowe dane operacji')
            fingerprint=hashlib.sha256(json.dumps([action,data],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            if request_id is not None:
                require(isinstance(request_id,str) and 8<=len(request_id)<=100,'Nieprawidłowy identyfikator żądania');receipt=next((x for x in s['command_receipts'] if x['actor']==user_id and x['key']==request_id),None)
                if receipt:
                    require(receipt['fingerprint']==fingerprint,'Identyfikator użyty dla innej operacji');return {'state':projection(s,u),'result':receipt['result']}
            before={k:copy.deepcopy(s[k]) for k in ('grades','messages','requests','assessments','documents')} if not readonly else {}
            result=command(s,u,action,data)
            if readonly:
                return {'state':projection(s,u),'result':result}
            if action in ('class_context','overview_seen'):
                # Personal navigation is not a change to the school register.
                if tenant.startswith('preview-'):require(len(json.dumps(s,ensure_ascii=False).encode())<=3*1024*1024,'Limit danych demonstracji. Zresetuj demo.')
                self.write(c,tenant,s,baseline=baseline)
                return {'state':projection(s,u),'result':result}
            s['revision']+=1
            from notifications import emit_events
            emit_events(before,s,user_id,action)
            if request_id is not None and action!='generate_schedule':
                s['command_receipts'].append({'id':uid(),'key':request_id,'actor':user_id,'fingerprint':fingerprint,'result':result});s['command_receipts']=s['command_receipts'][-300:]
            s['audit'].append({'id':uid(),'actor':u['id'],'action':action,'at':datetime.now(timezone.utc).isoformat(),'revision':s['revision']})
            if tenant.startswith('preview-'):require(len(json.dumps(s,ensure_ascii=False).encode())<=3*1024*1024,'Limit danych demonstracji. Zresetuj demo.')
            self.write(c,tenant,s,baseline=baseline)
            if action=='guardian_access':
                self.sql(c,'DELETE FROM auth_sessions_v2 WHERE tenant=? AND actor=?',(tenant,result['revoke_actor']))
                if not self.pg:self.sql(c,'DELETE FROM demo_drafts WHERE tenant=? AND actor=?',(tenant,result['revoke_actor']))
            if action=='set_account_active' and not data.get('active'):
                self.sql(c,'DELETE FROM auth_sessions_v2 WHERE tenant=? AND actor=?',(tenant,data['id']))
            return {'state':projection(s,u),'result':result}

def candidates(s,p,d):
    day=date.fromisoformat(d).weekday();require(day==p['day'],'Data nie odpowiada lekcji w planie')
    unavailable={a['teacher_id'] for a in s['absences'] if a['date']==d}
    busy={effective(s,x,d)['teacher_id'] for x in __import__('extensions').plan_for(s,monday(d)) if x['day']==day and x['slot']==p['slot'] and x['id']!=p['id'] and not effective(s,x,d)['cancelled']}
    unavailable|={x[0] for x in s['availability'] if x[1]==day and x[2]==p['slot']}
    return [t for t in s['teachers'] if t['id']!=p['teacher_id'] and t['id'] not in unavailable|busy and p['subject_id'] in t['subjects']]

def command(s,u,a,d,*,grade_column=None):
    r=u['role']; ids=related_students(s,u); own=u.get('teacher_id')
    if a in {'save_lesson','save_grade','bulk_grades','publish_grades','classification','decide_request','transfer_student','activate_transfer','add_student','import_students','commit_import','move_lesson','publish_schedule','substitute','absence','assessment','material','set_policy','availability','lock_lesson','requirement_hours','assessment_edit','assessment_cancel','document','request','appointment','book_appointment','grading_policy','request_batch','leave_school','create_assignment','requirement_pattern','save_lessons_batch','set_lesson_minutes','create_grade_column','column_results','publish_grade_column','column_metadata','school_task_save','school_task_cancel','learning_progress'}:
        require(not any(x['year']==s['school']['year'] for x in s['archives']),'Rok zarchiwizowany')
    from school_workflows import ACTIONS, execute as workflow_execute
    if a in ACTIONS:return workflow_execute(s,u,a,d)
    if a=='set_lesson_minutes':
        require(r=='director' and d.get('revision')==s['revision'],'Brak uprawnień lub zmiana danych')
        s['school']['lesson_minutes']=integer(d.get('minutes'),5,55)
        return {'ok':True}
    if a=='recalculate_substitutions':
        require(r=='director' and d.get('revision')==s['revision'],'Brak uprawnień lub zmiana danych')
        require(not any(x['year']==s['school']['year'] for x in s['archives']),'Rok zarchiwizowany')
        week=valid_date(d.get('week'));require(monday(week)==week,'Wybierz poniedziałek')
        from substitution_engine import propose
        dates=sorted({q['date'] for q in s['substitutions'] if q['status']=='draft' and monday(q['date'])==week})
        require(dates,'Brak zastępstw do przeliczenia')
        for dt in dates:propose(s,dt)
        rows=[q for q in s['substitutions'] if q['status']=='draft' and monday(q['date'])==week]
        return {'ready':sum(bool(q['teacher_id']) for q in rows),'missing':sum(not q['teacher_id'] for q in rows)}
    if a=='substitution_candidates':
        require(r=='director');q=find(s['substitutions'],d.get('id'));p=plan_record(s,q['plan_id'])
        return {'group_id':p['group_id'],'subject_id':p['subject_id'],'slot':p['slot'],'original_teacher':p['teacher_id'],'candidates':[{'id':x['id'],'name':x['name']} for x in candidates(s,p,q['date'])]}
    if a=='previous_attendance':
        # Only the effective teacher of this lesson may see a minimal attendance suggestion.
        require(r=='teacher')
        from extensions import plan_for
        day=valid_date(d.get('date'));p=plan_record(s,d.get('plan_id'))
        plan=pattern_rows(plan_for(s,monday(day)),week_pattern(s['school']['year'],monday(day)))
        require(within_year(s,day) and day<=today() and date.fromisoformat(day).weekday()==p['day'] and any(x['id']==p['id'] for x in plan),'Nieprawidłowa lekcja')
        target=effective(s,p,day)
        require(target['teacher_id']==own and not target['cancelled'])
        roster=set(p['student_ids'])
        if any(x['plan_id']==p['id'] and x['date']==day for x in s['lessons']):return {'source':None,'attendance':{}}
        earlier_periods=[x for x in plan if x['day']==p['day'] and x['slot']<p['slot'] and x['group_id']==p['group_id'] and roster.intersection(x['student_ids']) and not effective(s,x,day)['cancelled']]
        if not earlier_periods:return {'source':None,'attendance':{}}
        prev=max(earlier_periods,key=lambda x:x['slot'])
        record=next((x for x in s['lessons'] if x['plan_id']==prev['id'] and x['date']==day),None)
        if not record:return {'source':None,'attendance':{}}
        # Late, excused and exempt are lesson-specific, never inferred.
        att={k:v for k,v in record['attendance'].items() if k in roster and v in ('present','absent')}
        return {'source':{'date':day,'slot':prev['slot'],'subject_id':prev['subject_id']},'attendance':att}
    if a=='save_lesson':
        require(r=='teacher');p=plan_record(s,d.get('plan_id'));day=valid_date(d.get('date'));from extensions import plan_for
        require(within_year(s,day),'Data poza rokiem szkolnym');require(date.fromisoformat(day).weekday()==p['day'] and any(x['id']==p['id'] for x in plan_for(s,monday(day))),'Data poza wersją planu');e=effective(s,p,day);require(e['teacher_id']==own and not e['cancelled'] and not any(x['teacher_id']==own and x['date']==day for x in s['absences']));require(day<=today(),'Nie można potwierdzać przyszłych lekcji');require(not any(x['year']==s['school']['year'] for x in s['archives']),'Rok zarchiwizowany')
        key=f'{day}:{p["id"]}';old=next((l for l in s['lessons'] if l['id']==key),None);att=d.get('attendance');require(isinstance(att,dict) and set(att)==set(old['attendance'] if old else p['student_ids']) and all(v in STATUSES for v in att.values()),'Uzupełnij wszystkie obecności');topic=txt(d.get('topic'),300)
        require(not old or old['version']==d.get('version'),'Konflikt wersji: odśwież lekcję');require(not old or old['teacher_id']==own,'Lekcję zapisał inny nauczyciel')
        row={'id':key,'date':day,'plan_id':p['id'],'teacher_id':own,'group_id':p['group_id'],'subject_id':p['subject_id'],'topic':topic,'attendance':att,'version':(old['version']+1 if old else 1)}
        curriculum_id=d.get('curriculum_id',old.get('curriculum_id') if old else None)
        if curriculum_id:
            item=find(s['curriculum'],curriculum_id);require(item['teacher_id']==own and item['group_id']==p['group_id'] and item['subject_id']==p['subject_id'] and (not item.get('archived') or old and old.get('curriculum_id')==curriculum_id),'Nieprawidłowy temat rozkładu');row['curriculum_id']=curriculum_id
        if old: s['audit'].append({'id':uid(),'actor':u['id'],'action':'lesson_previous','record':copy.deepcopy(old),'at':datetime.now(timezone.utc).isoformat()});s['lessons'].remove(old)
        s['lessons'].append(row)
    elif a=='save_lessons_batch':
        require(r=='teacher');rows=d.get('rows');require(isinstance(rows,list) and 1<=len(rows)<=20 and all(isinstance(x,dict) for x in rows),'Wybierz od 1 do 20 lekcji');require(len({(x.get('plan_id'),x.get('date')) for x in rows})==len(rows),'Powtórzona lekcja');
        for row in rows:command(s,u,'save_lesson',row)
        return {'count':len(rows)}
    elif a=='save_grade':
        require(r=='teacher');require(not any(x['year']==s['school']['year'] for x in s['archives']),'Rok zarchiwizowany');st=find(s['students'],d.get('student_id'));group=d.get('group_id',st['class_id']);sub=d.get('subject_id');require(st.get('active',True) and can_teach(s,u,group,sub) and st['id'] in next(q['student_ids'] for q in s['requirements'] if q['group_id']==group and q['subject_id']==sub and q['teacher_id']==own));from extensions import grade_value
        value,detail=grade_value(d); old=next((g for g in s['grades'] if g['id']==d.get('id')),None)
        require(not d.get('id') or old is not None,'Nie znaleziono oceny');require(not old or old['teacher_id']==own and old['student_id']==st['id'] and old['subject_id']==sub and old.get('group_id',group)==group and old['version']==d.get('version'),'Konflikt wersji lub brak uprawnień')
        row={'id':old['id'] if old else uid(),'student_id':st['id'],'subject_id':sub,'group_id':group,'teacher_id':own,'value':value,**detail,'weight':integer(d.get('weight'),1,10),'title':txt(d.get('title'),120),'comment':str(d.get('comment',''))[:1000],'date':old['date'] if old else today(),'published':bool(d.get('published')),'version':old['version']+1 if old else 1}
        if old and old.get('column_id'):
            col=next((x for x in s.get('grade_columns',[]) if x['id']==old['column_id']),None)
            if col:
                require(row['kind']==col['kind'] and row['title']==col['title'] and row['weight']==col['weight'] and (col['kind']!='points' or row['maximum']==col['maximum']),'Skala i metadane muszą odpowiadać kolumnie')
                require(not old['published'] or row['published'],'Opublikowany wynik kolumny musi pozostać opublikowany')
            row['column_id']=old['column_id'];row['column_title']=old.get('column_title',old['title']);row['column_weight']=old.get('column_weight',old['weight'])
        elif grade_column:
            row['column_id']=grade_column;row['column_title']=row['title'];row['column_weight']=row['weight']
        from grading import enrich
        enrich(s,d,row,old)
        if old and old.get('column_id') and not grade_column:
            col=next((x for x in s.get('grade_columns',[]) if x['id']==old['column_id']),None)
            if col:col['version']+=1
        if old: s['audit'].append({'id':uid(),'actor':u['id'],'action':'grade_previous','record':copy.deepcopy(old),'at':datetime.now(timezone.utc).isoformat()});s['grades'].remove(old)
        s['grades'].append(row)
    elif a=='grading_policy':
        from grading import set_policy
        return set_policy(s,u,d)
    elif a=='create_grade_column':
        require(r=='teacher' and can_teach(s,u,d.get('group_id'),d.get('subject_id')))
        kind=d.get('kind','numeric');require(kind in ('numeric','points','symbol','descriptive'),'Nieznana skala')
        maximum=d.get('maximum') if kind=='points' else None
        if kind=='points':require(type(maximum) in (float,int) and 0<maximum<=10000,'Nieprawidłowe maksimum')
        assessment=d.get('assessment_id') or None
        if assessment:
            q=find(s['assessments'],assessment);require(q['teacher_id']==own and q['group_id']==d['group_id'] and q['subject_id']==d['subject_id'])
        col={'id':uid(),'teacher_id':own,'group_id':d['group_id'],'subject_id':d['subject_id'],'title':txt(d.get('title'),120),'weight':integer(d.get('weight'),1,10),'kind':kind,'maximum':maximum,'assessment_id':assessment,'date':today(),'version':1}
        s.setdefault('grade_columns',[]).append(col)
        return {'column_id':col['id']}
    elif a in ('column_results','publish_grade_column','column_metadata'):
        require(r=='teacher')
        col=next((x for x in s.get('grade_columns',[]) if x['id']==d.get('column_id')),None)
        require(col is not None and col['teacher_id']==own and can_teach(s,u,col['group_id'],col['subject_id']),'Brak uprawnień lub kolumny')
        require(d.get('version')==col['version'],'Kolumna została zmieniona. Odśwież dane.')
        grades=[g for g in s['grades'] if g.get('column_id')==col['id']]
        if a=='column_metadata':
            title=txt(d.get('title'),120);weight=integer(d.get('weight'),1,10)
            published=[g for g in grades if g['published']]
            reason=''
            if published:
                require(d.get('confirm_published') is True,'Potwierdź korektę opublikowanych ocen')
                reason=txt(d.get('reason'),300).strip();require(bool(reason),'Podaj powód korekty')
                require(d.get('published_count')==len(published),'Liczba opublikowanych ocen zmieniła się')
                # Published classifications are official decisions, not automatically recalculated.
                require(weight==col['weight'] or not any(g.get('published') and g.get('subject_id')==col['subject_id'] and g.get('student_id') in {x['student_id'] for x in published} for g in s.get('classifications',[])),'Opublikowano klasyfikację. Zmiana wagi wymaga osobnego rozstrzygnięcia.')
            if title==col['title'] and weight==col['weight']:return {'column_id':col['id']}
            s['audit'].append({'id':uid(),'actor':u['id'],'action':'column_metadata_previous','record':copy.deepcopy(col),'reason':reason,'at':datetime.now(timezone.utc).isoformat()})
            col['title']=title;col['weight']=weight
            for g in grades:
                s['audit'].append({'id':uid(),'actor':u['id'],'action':'grade_previous','record':copy.deepcopy(g),'reason':reason,'at':datetime.now(timezone.utc).isoformat()});g['title']=title;g['weight']=weight;g['column_title']=title;g['column_weight']=weight;g['version']+=1
        elif a=='publish_grade_column':
            require(any(not g['published'] for g in grades),'Brak szkiców w kolumnie')
            for g in grades:
                if not g['published']:
                    s['audit'].append({'id':uid(),'actor':u['id'],'action':'grade_previous','record':copy.deepcopy(g),'at':datetime.now(timezone.utc).isoformat()});g['published']=True;g['version']+=1
        else:
            rows=d.get('rows');require(isinstance(rows,list) and 1<=len(rows)<=100 and all(isinstance(x,dict) for x in rows),'Nieprawidłowa lista')
            require(len({x.get('student_id') for x in rows})==len(rows),'Powtórzony uczeń')
            publish=d.get('publish',False);require(type(publish) is bool,'Nieprawidłowa decyzja o publikacji')
            if publish:
                pending_ids={g['student_id'] for g in grades if not g['published']}|{row.get('student_id') for row in rows}
                require(type(d.get('publish_count')) is int and d['publish_count']==len(pending_ids),'Liczba ocen do publikacji zmieniła się. Sprawdź kolumnę.')
            for row in rows:
                old=next((x for x in grades if x['student_id']==row.get('student_id')),None)
                require(not old or not old['published'],'Opublikowaną ocenę koryguj osobno')
                require(not old or old['version']==row.get('version'),'Konflikt wersji oceny')
                payload={k:row[k] for k in ('student_id','value','symbol','description') if k in row}
                command(s,u,'save_grade',{**payload,'group_id':col['group_id'],'subject_id':col['subject_id'],'kind':col['kind'],'maximum':col['maximum'],'title':col['title'],'weight':col['weight'],'id':old['id'] if old else None,'version':old['version'] if old else None,'published':False,'comment':old.get('comment','') if old else ''},grade_column=col['id'])
            if publish:
                for g in s['grades']:
                    if g.get('column_id')==col['id'] and not g['published']:
                        s['audit'].append({'id':uid(),'actor':u['id'],'action':'grade_previous','record':copy.deepcopy(g),'at':datetime.now(timezone.utc).isoformat()});g['published']=True;g['version']+=1
        col['version']+=1
        return {'column_id':col['id']}
    elif a=='bulk_grades':
        require(r=='teacher');rows=d.get('rows');require(isinstance(rows,list) and 1<=len(rows)<=100 and all(isinstance(x,dict) for x in rows),'Nieprawidłowa lista');require(len({x.get('student_id') for x in rows})==len(rows),'Powtórzony uczeń')
        column=uid()
        for row in rows:
            require(isinstance(row,dict),'Nieprawidłowy wynik')
            fields={k:v for k,v in row.items() if k in ('student_id','value','kind','maximum','symbol','description','comment')}
            command(s,u,'save_grade',{**d,**fields,'id':None,'retake_of':None},grade_column=column)
        from storage import migrate_grade_columns
        migrate_grade_columns(s)
        return {'column_id':column,'count':len(rows)}
    elif a=='publish_grades':
        require(r=='teacher');group=d.get('group_id');sub=d.get('subject_id');require(can_teach(s,u,group,sub));
        changed_columns=set()
        for g in s['grades']:
            if g['teacher_id']==own and g['group_id']==group and g['subject_id']==sub and not g['published']:
                s['audit'].append({'id':uid(),'actor':u['id'],'action':'grade_previous','record':copy.deepcopy(g),'at':datetime.now(timezone.utc).isoformat()});g['published']=True;g['version']+=1;changed_columns.add(g.get('column_id'))
        for col in s.get('grade_columns',[]):
            if col['id'] in changed_columns:col['version']+=1
    elif a=='assessment_alternatives':
        from workload import alternatives
        require(can_teach(s,u,d.get('group_id'),d.get('subject_id')))
        exclude=d.get('id')
        if exclude:require(find(s['assessments'],exclude)['teacher_id']==own)
        return alternatives(s,d['group_id'],valid_date(d.get('date')),exclude)
    elif a=='assessment_calendar':
        from workload import calendar_workload
        require(can_teach(s,u,d.get('group_id'),d.get('subject_id')))
        exclude=d.get('id')
        if exclude:require(find(s['assessments'],exclude)['teacher_id']==own)
        return calendar_workload(s,d['group_id'],valid_date(d.get('start')),exclude)
    elif a=='assessment_workload':
        from workload import assessment_workload
        require(can_teach(s,u,d.get('group_id'),d.get('subject_id')))
        exclude=d.get('id')
        if exclude:require(find(s['assessments'],exclude)['teacher_id']==own)
        return assessment_workload(s,d['group_id'],valid_date(d.get('date')),exclude)
    elif a in ('assessment','assessment_edit','assessment_cancel'):
        from workload import check
        old=find(s['assessments'],d.get('id')) if a!='assessment' else None
        if old:
            require(r=='teacher' and old['teacher_id']==own and can_teach(s,u,old['group_id'],old['subject_id']),'Brak uprawnień')
            require(d.get('version')==old.get('version',1),'Termin został zmieniony. Odśwież dane.')
            require(old['date']>=today(),'Nie można zmieniać zakończonych terminów')
        if a=='assessment_cancel':
            s['audit'].append({'id':uid(),'actor':u['id'],'action':'assessment_previous','record':copy.deepcopy(old),'at':today()});s['assessments'].remove(old)
        else:
            if old:require(d.get('group_id')==old['group_id'] and d.get('subject_id')==old['subject_id'],'Nie zmieniaj przydziału istniejącego sprawdzianu')
            dt,reason=check(s,u,d,old)
            row={'id':old['id'] if old else uid(),'teacher_id':own,'group_id':d['group_id'],'subject_id':d['subject_id'],'date':dt,'type':d['type'],'title':txt(d.get('title')),'scope':str(d.get('scope',''))[:2000],'version':old.get('version',1)+1 if old else 1,'override_reason':reason}
            if old:s['audit'].append({'id':uid(),'actor':u['id'],'action':'assessment_previous','record':copy.deepcopy(old),'at':today()});s['assessments'].remove(old)
            s['assessments'].append(row)
    elif a=='publish_announcement':
        require(r=='director','Ogłoszenia szkolne publikuje dyrekcja')
        recipients=[x['id'] for x in s['users'] if x['id']!=u['id'] and x.get('active',True) and x['role'] in ('student','parent','teacher','director','secretary')]
        row={'id':uid(),'from':u['id'],'to':recipients,'title':txt(d.get('title'),120),'body':txt(d.get('body'),5000),'date':today(),'read_by':[],'kind':'announcement','schoolwide':True,'thread_id':uid()}
        s['messages'].append(row)
        return {'id':row['id']}
    elif a=='send_message':
        allowed={x['id'] for x in projection(s,u)['contacts']};to=d.get('to');
        title=d.get('title');
        if d.get('thread_id'):
            thread=[m for m in s['messages'] if m.get('thread_id',m['id'])==d['thread_id'] and (m['from']==u['id'] or u['id'] in m['to'])];require(thread,'Nie znaleziono wątku');require(all(m.get('kind')!='announcement' for m in thread),'Ogłoszenia nie są rozmowami');participants={v for m in thread for v in [m['from'],*m['to']]};allowed&=participants
            if not title:title='Re: '+thread[0]['title'].removeprefix('Re: ')[:110]
        require(isinstance(to,list) and 1<=len(to)<=20 and all(isinstance(x,str) for x in to) and set(to)<=allowed,'Niedozwolony odbiorca');s['messages'].append({'id':uid(),'from':u['id'],'to':list(dict.fromkeys(to)),'title':txt(title),'body':txt(d.get('body'),5000),'date':today(),'read_by':[],'kind':'announcement' if r=='director' and d.get('kind')=='announcement' else 'message','thread_id':d.get('thread_id') or uid()})
        from attachments import add_attachments
        add_attachments(s,s['messages'][-1],d.get('attachments',[]))
    elif a=='download_attachment':
        from attachments import download_attachment
        return download_attachment(s,u,d.get('id'))
    elif a=='read_thread':
        rows=[m for m in s['messages'] if m.get('thread_id',m['id'])==d.get('id') and (m['from']==u['id'] or u['id'] in m['to'])]
        require(rows,'Nie znaleziono wątku')
        for m in rows:
            if u['id'] in m['to'] and u['id'] not in m['read_by']:m['read_by'].append(u['id'])
    elif a=='read_message':
        m=find(s['messages'],d.get('id'));require(u['id'] in m['to']);
        if u['id'] not in m['read_by']: m['read_by'].append(u['id'])
    elif a=='request':
        require(r in ('parent','student'));st=d.get('student_id');require(st in ids and find(s['students'],st).get('active',True));kind=d.get('type');require(kind in ['Usprawiedliwienie','Zaświadczenie','Konsultacja','Zgoda'],'Nieznany typ');lesson_id=d.get('lesson_id');
        if kind=='Usprawiedliwienie':
            require(r=='parent','W demo usprawiedliwienia składa opiekun');l=find(s['lessons'],lesson_id);require(l['attendance'].get(st)=='absent','Wybierz nieusprawiedliwioną nieobecność');require(not any(q.get('lesson_id')==lesson_id and q['student_id']==st and q['status']!='Odrzucony' for q in s['requests']),'Wniosek już istnieje')
        s['requests'].append({'id':uid(),'from':u['id'],'student_id':st,'type':kind,'lesson_id':lesson_id if kind=='Usprawiedliwienie' else None,'body':txt(d.get('body'),1000),'date':today(),'status':'Oczekuje'})
    elif a=='request_batch':
        require(r=='parent');rows=d.get('lesson_ids');require(isinstance(rows,list) and 1<=len(rows)<=40 and len(set(rows))==len(rows),'Wybierz od 1 do 40 różnych lekcji')
        for lid in rows:command(s,u,'request',{**d,'type':'Usprawiedliwienie','lesson_id':lid})
        return {'count':len(rows)}
    elif a=='decide_request':
        q=find(s['requests'],d.get('id'))
        if q.get('form_snapshot'):
            from school_workflows import decide
            return decide(s,u,q,d)
        require(r in ('director','secretary') or r=='teacher' and q['type']=='Usprawiedliwienie' and q['student_id'] in ids and find(s['lessons'],q['lesson_id'])['teacher_id']==own);require(q['status']=='Oczekuje','Wniosek już rozstrzygnięty');require(d.get('status') in ('Zaakceptowany','Odrzucony'),'Nieprawidłowy status');q['status']=d['status'];q['decided_by']=u['id'];q['decided_at']=today()
        if q['type']=='Usprawiedliwienie' and q['status']=='Zaakceptowany':
            l=find(s['lessons'],q['lesson_id']);require(l['attendance'].get(q['student_id'])=='absent','Frekwencja została już zmieniona');s['audit'].append({'id':uid(),'actor':u['id'],'action':'lesson_previous','record':copy.deepcopy(l),'at':datetime.now(timezone.utc).isoformat()});l['attendance'][q['student_id']]='excused';l['version']+=1
    elif a=='absence':
        require(r=='director');t=find(s['teachers'],d.get('teacher_id'));dt=valid_date(d.get('date'));require(within_year(s,dt) and date.fromisoformat(dt).weekday()<5 and not day_exception(s,dt),'Wybierz dzień zajęć w roku szkolnym');require(not any(x['teacher_id']==t['id'] and x['date']==dt for x in s['absences']),'Nieobecność już istnieje');require(not any(q['date']==dt and q['status']=='published' and q.get('teacher_id')==t['id'] and not q.get('cancelled') for q in s['substitutions']),'Nauczyciel ma opublikowane zastępstwo — najpierw skoryguj tę zmianę');s['absences'].append({'id':uid(),'teacher_id':t['id'],'date':dt})
        from extensions import plan_for
        for p in plan_for(s,monday(dt)):
            if effective(s,p,dt)['teacher_id']==t['id'] and p['day']==date.fromisoformat(dt).weekday() and not any(l['plan_id']==p['id'] and l['date']==dt for l in s['lessons']) and not any(q['plan_id']==p['id'] and q['date']==dt for q in s['substitutions']):
                opts=candidates(s,p,dt);s['substitutions'].append({'id':uid(),'plan_id':p['id'],'date':dt,'teacher_id':opts[0]['id'] if opts else None,'room_id':p['room_id'],'status':'draft','cancelled':False})
        from substitution_engine import propose
        propose(s,dt)
    elif a=='substitute':
        require(r=='director');q=find(s['substitutions'],d.get('id'));require(q['status']=='draft' or d.get('correct') is True and d.get('revision')==s['revision'],'Zmiana już opublikowana — wymagana aktualna korekta');p=plan_record(s,q['plan_id']);require(within_year(s,q['date']) and not day_exception(s,q['date']),'Dzień bez zajęć');cancelled=d.get('cancelled') is True;t=d.get('teacher_id');require(cancelled or t in {x['id'] for x in candidates(s,p,q['date'])},'Nauczyciel niedostępny lub bez kwalifikacji');require(not any(l['plan_id']==p['id'] and l['date']==q['date'] for l in s['lessons']),'Lekcja ma już dokumentację');previous=q.get('teacher_id');
        if q['status']=='published':s['audit'].append({'id':uid(),'actor':u['id'],'action':'substitution_previous','record':copy.deepcopy(q),'at':today()})
        q.update(teacher_id=p['teacher_id'] if cancelled else t,cancelled=cancelled,status='published');receivers=[x['id'] for x in s['users'] if x.get('teacher_id') in {v for v in (t,p['teacher_id'],previous) if v is not None} or x.get('student_id') in p['student_ids'] or set(x.get('children',[]))&set(p['student_ids'])];s['messages'].append({'id':uid(),'from':u['id'],'to':receivers,'title':'Zmiana planu','body':f"{q['date']} · {p['group_id']} · {'Odwołanie' if cancelled else 'Zastępstwo'}",'date':today(),'read_by':[],'kind':'announcement','plan_target':{'id':p['id'],'date':q['date']}})
    elif a in ('organization_report','schedule_diagnostics'):
        require(r=='director');from planning import organization,diagnostics
        return organization(s) if a=='organization_report' else diagnostics(s,d.get('pattern','all'))
    elif a=='generate_schedule':
        from planning import requirements_for,diagnostics,metrics,scoped_locks
        require(r=='director');require(s['requirements'],'Najpierw skonfiguruj przydziały');cycle=d.get('cycle','weekly');require(cycle in ('weekly','ab'),'Nieznany cykl');priority=d.get('priority','balanced');require(priority in ('balanced','teacher','student'),'Nieznany priorytet');locks=scoped_locks(s,cycle,d.get('scope_group'))
        if cycle=='weekly':
            require(not any(q.get('hours_A',q['hours'])!=q['hours'] or q.get('hours_B',q['hours'])!=q['hours'] for q in s['requirements']),'Przydziały mają nierówny cykl A/B. Zmień je przed planem tygodniowym.')
            require(not any(x.get('pattern','all')!='all' for x in s['locks']),'Odblokuj lekcje A/B przed powrotem do planu tygodniowego');sol=advanced_solve(s['requirements'],{t['id']:t for t in s['teachers']},{v['id']:v for v in s['rooms']},s['availability'],locks,priority);return {**sol,'cycle':'weekly','priority':priority,'metrics':metrics(sol.get('lessons',[])),'diagnostics':diagnostics(s)}
        require(d.get('priority_b',priority) in ('balanced','teacher','student'),'Nieznany priorytet tygodnia B');variants=[]
        for pattern in ('A','B'):
            sol=advanced_solve(requirements_for(s['requirements'],pattern),{t['id']:t for t in s['teachers']},{v['id']:v for v in s['rooms']},s['availability'],pattern_rows(locks,pattern),priority if pattern=='A' else d.get('priority_b',priority))
            if sol['status']!='feasible':return {**sol,'cycle':'ab','diagnostics':diagnostics(s,pattern),'reason':f'Tydzień {pattern}: '+sol.get('reason','Brak poprawnego planu')}
            variants.append(sol)
        rows=[{**x,'pattern':p} for p,v in zip(('A','B'),variants) for x in v['lessons']];return {'status':'feasible','cycle':'ab','priority':priority,'lessons':rows,'engine':variants[0].get('engine'),'optimal':all(v.get('optimal',False) for v in variants),'score':sum(v.get('score',0) for v in variants),'metrics':metrics(rows,'ab')}
    elif a=='publish_schedule':
        require(r=='director');require(d.get('revision')==s['revision'],'Plan zmienił się: wygeneruj ponownie');rows=d.get('lessons');require(isinstance(rows,list) and rows,'Niekompletny plan');from collections import Counter
        cycle=d.get('cycle','weekly');require(cycle in ('weekly','ab'),'Nieznany cykl');require(all(x.get('pattern','all') in (('A','B') if cycle=='ab' else ('all',)) for x in rows),'Nieprawidłowy cykl lekcji')
        from planning import requirements_for
        key=lambda x:(x['group_id'],x['subject_id'],x['teacher_id'],tuple(x['student_ids']),x['room_type'])
        patterns=('A','B') if cycle=='ab' else ('all',)
        if cycle=='weekly':require(not any(q.get('hours_A',q['hours'])!=q['hours'] or q.get('hours_B',q['hours'])!=q['hours'] for q in s['requirements']),'Przydziały mają nierówny cykl A/B')
        for pattern in patterns:
            expected=Counter()
            for req in requirements_for(s['requirements'],pattern):expected[key(req)]+=req['hours']
            require(Counter(key(x) for x in pattern_rows(rows,pattern))==expected,'Niekompletny plan lub zmodyfikowane wymagania')
        errs=validate_schedule(rows,{t['id']:t for t in s['teachers']},{v['id']:v for v in s['rooms']},s['availability']);require(not errs,'; '.join(errs))
        lock_keys=('group_id','subject_id','teacher_id','day','slot','room_id')
        for lock in s['locks']:
            require(cycle=='ab' or lock.get('pattern','all')=='all','Odblokuj lekcje A/B przed zmianą cyklu')
            for pattern in patterns:
                if lock.get('pattern','all') in ('all',pattern):require(any(all(x.get(k)==lock.get(k) for k in lock_keys) for x in pattern_rows(rows,pattern)),'Brak przypiętej lekcji')
        # Preserve already documented lessons: old plan stays archived; a new version starts next week.
        start_week=max(day_of(s['week'],7),day_of(monday(today()),7)) if s['schedule'] else s['week'];require(not any(l['date']>=start_week for l in s['lessons']),'Istnieje przyszła dokumentacja');require(not any(q['date']>=start_week for q in s['substitutions']),'Przyszłe zastępstwa wymagają rozstrzygnięcia przed zmianą planu')
        if s['schedule']:
            s['schedule_history'].append({'week':s['week'],'schedule':s['schedule']});s['week']=max(day_of(s['week'],7),day_of(monday(today()),7))
        s['week']=max(s['week'],monday(year_bounds(s)[0]));require(within_year(s,day_of(s['week'],4)),'Plan poza rokiem szkolnym');s['schedule']=[{**x,'id':uid()} for x in rows]
        new_locks=[]
        for lock in s['locks']:
            for pattern in patterns:
                if lock.get('pattern','all') not in ('all',pattern):continue
                row=next(x for x in pattern_rows(s['schedule'],pattern) if all(x.get(k)==lock.get(k) for k in lock_keys));new_locks.append(copy.deepcopy(row))
        s['locks']=new_locks
    elif a in ('move_lesson','preview_move_lesson'):
        require(r=='director');require(not any(x['year']==s['school']['year'] for x in s['archives']),'Rok zarchiwizowany');p=find(s['schedule'],d.get('id'));require(d.get('revision')==s['revision'],'Plan zmienił się');require(not any(x['id']==p['id'] for x in s['locks']),'Najpierw odblokuj lekcję')
        start=max(s['week'],day_of(monday(today()),7));require(within_year(s,day_of(start,4)),'Zmiana poza rokiem szkolnym');require(not any(l['date']>=start for l in s['lessons']) and not any(q['date']>=start for q in s['substitutions']),'Przyszła dokumentacja lub zastępstwa wymagają rozstrzygnięcia')
        rows=copy.deepcopy(s['schedule']);candidate=find(rows,p['id']);candidate.update(day=integer(d.get('day'),0,4),slot=integer(d.get('slot'),0,7),room_id=d.get('room_id'));errors=validate_schedule(rows,{t['id']:t for t in s['teachers']},{v['id']:v for v in s['rooms']},s['availability'])
        if a=='preview_move_lesson':return {'valid':not errors,'errors':errors,'start_week':start,'revision':s['revision']}
        require(not errors,'; '.join(errors))
        if start>s['week']:
            s['schedule_history'].append({'week':s['week'],'schedule':copy.deepcopy(s['schedule'])});s['week']=start;mapping={x['id']:uid() for x in rows}
            for x in rows:x['id']=mapping[x['id']]
            for x in s['locks']:x['id']=mapping[x['id']]
        s['schedule']=rows

    elif a=='create_assignment':
        require(r=='director' and not any(x['year']==s['school']['year'] for x in s['archives']));g=find(s['groups'],d.get('group_id'));t=find(s['teachers'],d.get('teacher_id'));sub=find(s['subjects'],d.get('subject_id'));require(sub['id'] in t['subjects'],'Brak kwalifikacji');require(not any(x['group_id']==g['id'] and x['subject_id']==sub['id'] for x in s['requirements']),'Przydział już istnieje');room_type=d.get('room_type');require(room_type in {x['type'] for x in s['rooms']},'Nieznany typ sali');s['requirements'].append({'group_id':g['id'],'student_ids':list(g['student_ids']),'subject_id':sub['id'],'teacher_id':t['id'],'hours':integer(d.get('hours'),1,20),'room_type':room_type})
    elif a=='leave_school':
        from school_admin import leave_school
        return leave_school(s,u,d)
    elif a=='add_student':
        require(r=='secretary');name=txt(d.get('name'),100);group=find(s['groups'],d.get('group_id'));number=max([x['number'] for x in s['students'] if x['class_id']==group['id']]+[0])+1;st={'id':uid(),'name':name,'class_id':group['id'],'number':number,'active':True}
        # Stage independent rosters: seed/solver rows may share the same list.
        # Validate before mutating any school records.
        def with_student(row):
            return {**row,'student_ids':[*row['student_ids'],st['id']]} if row['group_id']==group['id'] else row
        schedule=[with_student(x) for x in s['schedule']]
        require(not validate_schedule(schedule,{t['id']:t for t in s['teachers']},{v['id']:v for v in s['rooms']}),'Przekroczona pojemność sal')
        s['students'].append(st);group['student_ids']=[*group['student_ids'],st['id']]
        s['requirements']=[with_student(x) for x in s['requirements']]
        s['schedule']=schedule
        return {'student_id':st['id']}
    elif a=='document':
        require(r=='secretary');st=find(s['students'],d.get('student_id'));kind=txt(d.get('type'),100);s['documents'].append({'id':uid(),'student_id':st['id'],'type':kind,'date':today(),'body':f"DEMONSTRACJA – DOKUMENT NIEOFICJALNY\n{kind}\nUczeń: {st['name']}\nOddział: {st['class_id']}\n{s['school']['name']}",'status':'Szkic','version':1,'created_by':u['id']})
    elif a in ('school_task_save','school_task_cancel'):
        require(r=='teacher')
        old=next((x for x in s.get('school_tasks',[]) if x['id']==d.get('id')),None)
        require(not d.get('id') or old is not None,'Nie znaleziono zadania')
        if old:require(old['teacher_id']==own and can_teach(s,u,old['group_id'],old['subject_id']) and old['version']==d.get('version') and not old.get('cancelled'),'Konflikt wersji lub brak uprawnień')
        if a=='school_task_cancel':
            require(old is not None);old['cancelled']=True;old['version']+=1
        else:
            group=d.get('group_id');sub=d.get('subject_id')
            require(can_teach(s,u,group,sub) and (not old or (group,sub)==(old['group_id'],old['subject_id'])))
            dt=valid_date(d.get('date'));require(within_year(s,dt) and dt>=today(),'Termin musi przypadać w aktualnym roku szkolnym')
            roster=old['student_ids'] if old else next(x['student_ids'] for x in s['requirements'] if x['teacher_id']==own and x['group_id']==group and x['subject_id']==sub)
            row={'id':old['id'] if old else uid(),'teacher_id':own,'group_id':group,'subject_id':sub,'student_ids':list(roster),'title':txt(d.get('title'),120),'description':txt(d.get('description'),2000),'date':dt,'cancelled':False,'version':old['version']+1 if old else 1}
            if old:s['school_tasks'].remove(old)
            s.setdefault('school_tasks',[]).append(row)
            return {'id':row['id']}
    elif a=='learning_progress':
        require(r=='student');sid=u['student_id'];kind=d.get('kind');target=d.get('target_id');done=d.get('done');require(type(done) is bool)
        if kind=='task':
            row=find(s.get('school_tasks',[]),target);require(sid in row['student_ids'] and not row.get('cancelled'))
        elif kind=='assessment':
            row=find(s['assessments'],target);require(sid in find(s['groups'],row['group_id'])['student_ids'])
        elif kind=='lesson':
            row=find(s['lessons'],target);require(row['attendance'].get(sid) in ('absent','excused'))
        else:require(False,'Nieznany typ')
        rows=s.setdefault('learning_progress',[]);old=next((x for x in rows if x['student_id']==sid and x['kind']==kind and x['target_id']==target),None)
        if old:old['done']=done
        else:rows.append({'id':uid(),'student_id':sid,'kind':kind,'target_id':target,'done':done})
    elif a=='task':
        require(r=='student');s['personal_tasks'].append({'id':uid(),'owner':u['id'],'title':txt(d.get('title')),'date':valid_date(d.get('date')),'done':False})
    elif a=='toggle_task':
        t=find(s['personal_tasks'],d.get('id'));require(t['owner']==u['id']);t['done']=not t['done']
    elif a=='overview_seen':
        require(r in ('student','parent','teacher'));at=d.get('at');require(isinstance(at,str) and len(at)<=40,'Nieprawidłowy czas')
        try:seen=datetime.fromisoformat(at.replace('Z','+00:00'))
        except ValueError:raise DomainError('Nieprawidłowy czas') from None
        require(seen.tzinfo is not None and seen<=datetime.now(timezone.utc),'Nieprawidłowy czas')
        sid=d.get('student_id');require(r=='teacher' and sid is None or r in ('parent','student') and sid in ids,'Brak dostępu do ucznia')
        pref=s['preferences'].setdefault(u['id'],{});markers=pref.setdefault('overview_seen',{});key=sid or 'self';prior=markers.get(key,'');stamp=seen.astimezone(timezone.utc).isoformat();markers[key]=max(prior,stamp)
        return {'ok':True}
    elif a=='class_context':
        require(r=='teacher');pair=d.get('pair');require(isinstance(pair,str) and pair.count('|')==1,'Nieprawidłowy przydział');group,subject=pair.split('|');require(can_teach(s,u,group,subject),'Brak przydziału')
        view=d.get('view');sort=d.get('sort','roster');term=d.get('term','all');require(view in ('journal','grades','assessments','class-attendance','class-roster','class-materials') and sort in ('roster','name','number'),'Nieprawidłowy widok');require(isinstance(term,str) and len(term)<=24,'Nieprawidłowy okres')
        pref=s['preferences'].setdefault(u['id'],{});contexts=pref.setdefault('class_contexts',{});contexts.pop(pair,None);contexts[pair]={'view':view,'sort':sort,'term':term};pref['class_contexts']=dict(list(contexts.items())[-40:]);pref['last_class']=pair
        return {'ok':True}
    elif a=='favorite_class':
        require(r=='teacher');pair=d.get('pair');require(isinstance(pair,str) and pair.count('|')==1,'Nieprawidłowy przydział')
        group,subject=pair.split('|');require(can_teach(s,u,group,subject),'Brak przydziału')
        pref=s['preferences'].setdefault(u['id'],{});old=pref.get('favorite_classes',[])
        pref['favorite_classes']=[x for x in old if x!=pair] if pair in old else [pair,*old][:12]
    elif a=='preferences':
        theme=d.get('theme','light');require(theme in ('light','dark'));previous=s['preferences'].get(u['id'],{});kinds=d.get('notification_kinds',previous.get('notification_kinds',['grades','messages','requests','plan','assessments']));require(isinstance(kinds,list) and all(isinstance(k,str) and k in ('grades','messages','requests','plan','assessments') for k in kinds),'Nieprawidłowe preferencje')
        import re
        start=d.get('quiet_start',previous.get('quiet_start',''));end=d.get('quiet_end',previous.get('quiet_end',''));require(isinstance(start,str) and isinstance(end,str) and ((start==end=='') or (bool(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',start)) and bool(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',end)) and start!=end)),'Ustaw obie różne godziny ciszy lub pozostaw puste')
        s['preferences'][u['id']]={**previous,'theme':theme,'large':bool(d.get('large')),'notifications':bool(d.get('notifications',True)),'notification_kinds':list(dict.fromkeys(kinds)),'quiet_start':start,'quiet_end':end}
    elif a=='import_students':
        require(r=='secretary');raw=txt(d.get('csv'),20000).lstrip('\ufeff')
        try:
            reader=csv.DictReader(io.StringIO(raw),strict=True)
            require(reader.fieldnames==['name','group_id'],'Nagłówki CSV: name,group_id')
            rows=[]
            for row in reader:
                line=reader.line_num
                require(set(row)=={'name','group_id'} and all(isinstance(v,str) for v in row.values()),f'Wiersz {line}: oczekiwano dwóch pól')
                require(0<len(row['name'].strip())<=100 and row['group_id'].strip(),f'Wiersz {line}: podaj imię i nazwisko oraz klasę')
                rows.append((line,{'name':row['name'].strip(),'group_id':row['group_id'].strip()}))
                require(len(rows)<=100,'Maksymalnie 100 wierszy')
        except csv.Error as e:
            raise DomainError(f'Niepoprawny CSV, wiersz {reader.line_num}: {e}') from None
        require(rows,'Brak uczniów w pliku')
        known_groups={x['id'] for x in s['groups']}
        existing={(x['name'].strip().casefold(),x['class_id']) for x in s['students']}
        seen=set()
        for line,row in rows:
            key=(row['name'].casefold(),row['group_id'])
            require(row['group_id'] in known_groups,f'Wiersz {line}: nieznany oddział')
            require(key not in seen,f'Wiersz {line}: duplikat w pliku')
            require(key not in existing,f'Wiersz {line}: uczeń o tym imieniu i nazwisku już istnieje w oddziale')
            seen.add(key)
        for line,row in rows:
            try:command(s,u,'add_student',row)
            except DomainError as e:raise DomainError(f'Wiersz {line}: {e}') from None
        return {'imported':len(rows)}
    else:
        from extensions import execute
        return execute(s,u,a,d)
    return {'ok':True}

class App(ThreadingHTTPServer):
    # Bound active workers and idle sockets in restricted staging. The proxy is still mandatory.
    request_queue_size=64
    daemon_threads=True
    def get_request(self):
        sock,addr=super().get_request();sock.settimeout(15);return sock,addr
    def process_request(self,request,client_address):
        if not self.worker_slots.acquire(blocking=False):
            try:request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 2\r\nContent-Length: 0\r\n\r\n')
            except OSError:pass
            self.shutdown_request(request);return
        try:super().process_request(request,client_address)
        except BaseException:self.worker_slots.release();raise
    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self.worker_slots.release()
    def __init__(self,addr,db,demo=True,secure_cookie=False,oidc=None,public_demo=False,trusted_proxy=None,managed_origin=None):
        if managed_origin and (not public_demo or not secure_cookie or trusted_proxy):raise ValueError("Managed hosting requires isolated HTTPS demo without forwarded-IP trust")
        self.worker_slots=threading.BoundedSemaphore(8 if managed_origin else 32);super().__init__(addr,Handler);self.store=Store(db);self.demo=demo;self.secure_cookie=secure_cookie;self.oidc=oidc;self.auth_mode="oidc" if oidc else "demo" if demo else "password"
        self.public_demo=public_demo
        self.managed_origin=managed_origin
        self.max_workspaces=16 if managed_origin else public_preview.MAX_WORKSPACES
        self.solver_slot=threading.BoundedSemaphore(1) if managed_origin else None
        self.trusted_proxy=str(ipaddress.ip_address(trusted_proxy)) if trusted_proxy else None
        if self.trusted_proxy and not public_demo:raise ValueError("Trusted proxy is configured only for preview")
        if public_demo:
            if not demo or self.store.pg or oidc:raise ValueError("Public preview requires synthetic SQLite demo mode")
            self.auth_mode="public-demo"
        if oidc and (demo or not secure_cookie):raise ValueError("OIDC requires non-demo login and Secure cookies")
        self.last_preview_cleanup=0
        self.preview_accounts=[{'id':u['id'],'name':u['name'],'role':u['role']} for u in seed()['users']] if public_demo else []
    def service_actions(self):
        if self.public_demo and time.monotonic()-self.last_preview_cleanup>=60:
            self.last_preview_cleanup=time.monotonic()
            try:
                with self.store.lock,self.store.connect() as c:
                    self.store.sql(c,'BEGIN IMMEDIATE');public_preview.cleanup(self.store,c,int(time.time()))
            except Exception as e:print('Preview cleanup failed:',type(e).__name__)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def client_ip(self):
        # Never trust a browser-supplied forwarding header. The private reverse
        # proxy overwrites this header and is explicitly pinned by its peer IP.
        peer=str(ipaddress.ip_address(self.client_address[0]))
        if peer==self.server.trusted_proxy:
            try:return str(ipaddress.ip_address(self.headers.get('X-Skedio-Client-IP','')))
            except ValueError:pass
        return peer
    def reply(self,status,data,mime='application/json; charset=utf-8',cookie=None):
        body=json.dumps(data,ensure_ascii=False).encode() if mime.startswith('application/json') else data
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if self.server.managed_origin:self.send_header("Strict-Transport-Security","max-age=86400")
        for item in ([cookie] if isinstance(cookie,str) else cookie or []):self.send_header('Set-Cookie',item)
        self.end_headers();self.wfile.write(body)
    def token(self):
        token=next((x.strip().split('=',1)[1] for x in self.headers.get('Cookie','').split(';') if x.strip().startswith('skedio=')),None)
        return hashlib.sha256(token.encode()).hexdigest() if token else None
    def preview_cookie(self):
        return next((x.strip().split('=',1)[1] for x in self.headers.get('Cookie','').split(';') if x.strip().startswith('skedio_preview=')),None)
    def user(self):
        pair=self.server.store.session_get(self.token(),self.server.auth_mode)
        if not pair:return None
        tenant,who=pair
        if self.server.public_demo and public_preview.lookup(self.server.store,self.preview_cookie())!=tenant:return None
        u=self.server.store.active_user(tenant,who)
        return (tenant,who) if u else None
    def login(self,tenant,u,redirect=False,preview_token=None):
        token=secrets.token_urlsafe(32);digest=hashlib.sha256(token.encode()).hexdigest()
        self.server.store.session_create(digest,tenant,u['id'],int(time.time())+28800,self.token(),self.server.auth_mode)
        cookie=f'skedio={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'+('; Secure' if self.server.secure_cookie else '')
        if redirect:return self.redirect('/',[cookie,'skedio_oidc=; HttpOnly; Secure; SameSite=Lax; Path=/auth/; Max-Age=0'])
        state=projection(self.server.store.get(tenant),u);state['demo_login']=self.server.demo;state['public_demo']=self.server.public_demo
        cookies=[cookie]
        if preview_token:cookies.append(f'skedio_preview={preview_token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={public_preview.TTL}'+('; Secure' if self.server.secure_cookie else ''))
        return self.reply(200,state,cookie=cookies)
    def redirect(self,location,cookies=()):
        self.send_response(303);self.send_header('Location',location);self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Length','0')
        for cookie in cookies:self.send_header('Set-Cookie',cookie)
        self.end_headers()
    def oidc_cookie(self):
        return next((x.strip().split('=',1)[1] for x in self.headers.get('Cookie','').split(';') if x.strip().startswith('skedio_oidc=')),None)
    def do_GET(self):
        p=urlparse(self.path).path
        if p=='/api/health':return self.reply(200,{'status':'ok','mode':'demo' if self.server.demo else 'authenticated-test'})
        if p=='/api/version':
            value=os.environ.get('SKEDIO_RELEASE_SHA') or os.environ.get('RENDER_GIT_COMMIT','')
            sha=value.lower() if len(value)==40 and all(c in '0123456789abcdefABCDEF' for c in value) else None
            return self.reply(200,{'sha':sha,'synthetic_preview':self.server.public_demo})
        if p=='/api/ready':
            try:
                with self.server.store.connect() as c:self.server.store.sql(c,'SELECT 1').fetchone()
                return self.reply(200,{'status':'ready'})
            except Exception:return self.reply(503,{'status':'unavailable'})
        if p=='/api/config':
            accounts=[{'id':u['id'],'name':u['name'],'role':u['role']} for u in (self.server.preview_accounts if self.server.public_demo else self.server.store.get()['users']) if u.get('active',True)] if self.server.demo else []
            return self.reply(200,{'demo_login':self.server.demo,'oidc_login':bool(self.server.oidc),'demo_accounts':accounts,'public_demo':self.server.public_demo})
        if p in ('/auth/start','/auth/callback'):
            adapter=self.server.oidc
            if not adapter:return self.reply(404,{'error':'Logowanie OIDC niedostępne'})
            try:
                params=parse_qs(urlparse(self.path).query)
                if p=='/auth/start':
                    tenant=params.get('tenant',['demo'])[0];self.server.store.get(tenant)
                    location,browser=adapter.start(self.server.store,tenant)
                    return self.redirect(location,[f'skedio_oidc={browser}; HttpOnly; Secure; SameSite=Lax; Path=/auth/; Max-Age=300'])
                tenant,nonce,verifier=adapter.consume(self.server.store,params.get('state',[None])[0],self.oidc_cookie())
                claims=adapter.validate_token(adapter.exchange(params.get('code',[None])[0],verifier),nonce)
                return self.login(tenant,adapter.resolve(self.server.store,tenant,claims),redirect=True)
            except Exception:return self.reply(403,{'error':'Logowanie OIDC nie powiodło się. Skontaktuj się z administratorem.'})
        if p=='/api/drafts':
            who=self.user()
            if not who:return self.reply(401,{'error':'Sesja wygasła'})
            if not self.server.demo or self.server.store.pg:return self.reply(403,{'error':'Trwałe szkice dostępne tylko w demo SQLite'})
            from drafts import list_drafts
            try:return self.reply(200,list_drafts(self.server.store,*who,session_proof=(self.token(),self.server.auth_mode)))
            except SessionExpired:return self.reply(401,{'error':'Sesja wygasła'})
        if p=='/api/command-status':
            who=self.user()
            if not who:return self.reply(401,{'error':'Sesja wygasła'})
            key=parse_qs(urlparse(self.path).query).get('request_id',[''])[0]
            if not 8<=len(key)<=100:return self.reply(400,{'error':'Nieprawidłowy identyfikator'})
            try:s,u=self.server.store.authenticated_state(*who,(self.token(),self.server.auth_mode))
            except SessionExpired:return self.reply(401,{'error':'Sesja wygasła'})
            # Never disclose a receipt belonging to another workspace or actor.
            confirmed=any(x['actor']==u['id'] and x['key']==key for x in s['command_receipts'])
            return self.reply(200,{'confirmed':confirmed})
        if p=='/api/revision':
            who=self.user()
            if not who:return self.reply(401,{'error':'Sesja wygasła'})
            try:return self.reply(200,{'revision':self.server.store.revision(who[0])})
            except KeyError:return self.reply(401,{'error':'Sesja wygasła'})
        if p in ('/api/state','/api/calendar'):
            who=self.user()
            if not who:return self.reply(401,{'error':'Zaloguj się do demo'})
            tenant,user=who
            try:s,u=self.server.store.authenticated_state(tenant,user,(self.token(),self.server.auth_mode))
            except SessionExpired:return self.reply(401,{'error':'Sesja wygasła'})
            if p=='/api/calendar':
                from extensions import calendar_view
                try:state=calendar_view(s,u,parse_qs(urlparse(self.path).query).get('week',[''])[0])
                except (DomainError,ValueError,TypeError) as e:return self.reply(400,{'error':str(e)})
            else:state=projection(s,u)
            state['demo_login']=self.server.demo;state['public_demo']=self.server.public_demo;return self.reply(200,state)
        files={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8'),'/boardui.css':('boardui.css','text/css; charset=utf-8'),'/boardui-runtime.css':('boardui-runtime.css','text/css; charset=utf-8'),'/boardui-react.js':('boardui-react.js','text/javascript; charset=utf-8'),'/boardui-recipes.js':('boardui-recipes.js','text/javascript; charset=utf-8'),'/design.css':('design.css','text/css; charset=utf-8'),'/manifest.webmanifest':('manifest.webmanifest','application/manifest+json'),'/icon.svg':('icon.svg','image/svg+xml'),'/sw.js':('sw.js','text/javascript; charset=utf-8'),'/features.js':('features.js','text/javascript; charset=utf-8'),'/vault.js':('vault.js','text/javascript; charset=utf-8')}
        if p in files:
            f,m=files[p];return self.reply(200,(WEB/f).read_bytes(),m)
        return self.reply(404,{'error':'Nie znaleziono'})
    def do_POST(self):
        try:
            origin=self.headers.get('Origin');host=self.headers.get('Host');require(origin==self.server.managed_origin if self.server.managed_origin else (not origin or origin in (f'http://{host}',f'https://{host}')),'Niedozwolone źródło żądania');require(self.headers.get('Content-Type','').split(';')[0]=='application/json','Wymagany JSON');n=int(self.headers.get('Content-Length','0'));require(0<n<=1000000,'Nieprawidłowa długość');require(not self.headers.get('Transfer-Encoding'),'Niedozwolony sposób przesyłania');raw=self.rfile.read(n);require(len(raw)==n,'Niekompletne żądanie');d=json.loads(raw,parse_constant=reject_json_constant);require(isinstance(d,dict),'Nieprawidłowe dane')
            if self.path=='/api/demo-login':
                require(self.server.demo,'Tryb demo jest wyłączony');tenant='demo';token=None
                if self.server.public_demo:
                    require(d.get('user') in {u['id'] for u in self.server.preview_accounts},'Nieznana rola demonstracyjna')
                    tenant=public_preview.lookup(self.server.store,self.preview_cookie())
                    if tenant is None:
                        bucket='preview:'+hashlib.sha256(self.client_ip().encode()).hexdigest()
                        require(self.server.store.login_allowed(bucket,limit=8,seconds=60),'Za dużo nowych demonstracji. Spróbuj później.')
                        tenant,token=public_preview.allocate(self.server.store,self.server.max_workspaces)
                    require(self.server.store.login_allowed('preview-login:'+tenant,limit=120,seconds=60),'Za dużo zmian roli. Spróbuj później.')
                s=self.server.store.get(tenant);u=find(s['users'],d.get('user'));require(u.get('active',True));return self.login(tenant,u,preview_token=token)
            if self.path=='/api/demo-reset':
                require(self.server.public_demo,'Reset dostępny tylko w izolowanym demo');public_preview.reset(self.server.store,self.preview_cookie())
                suffix='; Secure' if self.server.secure_cookie else ''
                return self.reply(200,{'ok':True},cookie=[f'{key}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'+suffix for key in ('skedio','skedio_preview')])
            if self.path=='/api/login':
                require(not self.server.public_demo,'Użyj trybu demonstracyjnego');require(not self.server.oidc,'Użyj logowania szkolnego');from identity import check_password
                tenant=d.get('tenant','demo');user=d.get('user');require(isinstance(tenant,str) and isinstance(user,str),'Nieprawidłowe dane');key=self.client_address[0];now=time.monotonic()
                bucket=hashlib.sha256(str(key).encode()).hexdigest()
                require(self.server.store.login_allowed(bucket),'Zbyt wiele prób, spróbuj później')
                try:s=self.server.store.get(tenant);u=next((x for x in s['users'] if x['id']==user),{})
                except KeyError:u={}
                require(check_password(u,d.get('password')) and u.get('active',True),'Nieprawidłowy login lub hasło');return self.login(tenant,u)
            if self.path=='/api/logout':
                self.server.store.session_delete(self.token())
                return self.reply(200,{'ok':True},cookie='skedio=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'+('; Secure' if self.server.secure_cookie else ''))
            who=self.user()
            if not who:return self.reply(401,{'error':'Sesja wygasła'})
            if self.path=='/api/drafts':
                require(self.server.demo and not self.server.store.pg,'Trwałe szkice dostępne tylko w demo SQLite')
                require(self.server.store.login_allowed('draft:'+who[0]+':'+who[1],limit=180,seconds=60),'Za dużo zapisów szkiców')
                from drafts import update
                return self.reply(200,update(self.server.store,*who,d,session_proof=(self.token(),self.server.auth_mode)))
            if self.path=='/api/command':
                tenant,user=who
                if self.server.public_demo:require(self.server.store.login_allowed('preview-command:'+tenant,limit=120,seconds=60),'Za dużo operacji. Spróbuj za chwilę.')
                slot=self.server.solver_slot if d.get('action')=='generate_schedule' else None
                if slot and not slot.acquire(blocking=False):return self.reply(503,{'error':'Generator jest zajęty. Spróbuj za chwilę.'})
                try:
                    if slot:
                        # Keep the publicly accessible free instance within its resource budget.
                        state,_=self.server.store.authenticated_state(tenant,user,(self.token(),self.server.auth_mode))
                        require(len(state['requirements'])<=80 and sum(max(q['hours'],q.get('hours_A',0),q.get('hours_B',0)) for q in state['requirements'])<=240,'Limit generatora demonstracyjnego. Większą szkołę uruchom lokalnie.')
                        require(self.server.store.login_allowed('preview-solve:'+tenant,limit=4,seconds=60),'Za dużo prób generowania. Spróbuj za chwilę.')
                    result=self.server.store.change(user,d.get('action'),d.get('data',{}),tenant,d.get('request_id'),session_proof=(self.token(),self.server.auth_mode))
                finally:
                    if slot:slot.release()
                result['state']['demo_login']=self.server.demo;result['state']['public_demo']=self.server.public_demo
                return self.reply(200,result)
            return self.reply(404,{'error':'Nie znaleziono'})
        except DraftConflict as e:self.reply(409,{'error':str(e),'version':e.version,'value':e.value})
        except SessionExpired as e:self.reply(401,{'error':str(e)})
        except DomainError as e:self.reply(400,{'error':str(e)})
        except (ValueError,TypeError,KeyError,AttributeError) as e:self.reply(400,{'error':'Nieprawidłowe dane operacji'})
        except Exception as e:
            print('Server error:',type(e).__name__);self.reply(500,{'error':'Nie udało się zapisać. Spróbuj ponownie.'})

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8000);ap.add_argument('--host',default='127.0.0.1');ap.add_argument('--db',default=os.environ.get('SKEDIO_DATABASE_URL',str(ROOT/'skedio-demo.sqlite3')));ap.add_argument('--authenticated-test',action='store_true');ap.add_argument('--secure-cookie',action='store_true');ap.add_argument('--create-tenant');ap.add_argument('--set-password');ap.add_argument('--tenant',default='demo');ap.add_argument('--oidc',action='store_true');ap.add_argument('--public-demo',action='store_true');ap.add_argument('--trusted-proxy',help='Pinned private preview reverse-proxy peer IP');ap.add_argument('--bind-oidc',nargs=3,metavar=('USER','ISSUER','SUB'));args=ap.parse_args()
    if args.create_tenant:Store(args.db).create_tenant(args.create_tenant);return
    if args.bind_oidc:
        from oidc import https
        who,issuer,sub=args.bind_oidc;https(issuer);require(bool(sub),'Brak sub');st=Store(args.db)
        with st.connect() as c:
            if not st.pg:st.sql(c,'BEGIN IMMEDIATE')
            s=st.read(c,args.tenant,lock=True);require(not any(x['id']!=who and x.get('oidc_issuer')==issuer and x.get('oidc_sub')==sub for x in s['users']),'Tożsamość już przypisana');find(s['users'],who).update(oidc_issuer=issuer,oidc_sub=sub);s['revision']+=1;st.write(c,args.tenant,s);st.sql(c,'DELETE FROM auth_sessions_v2 WHERE tenant=? AND actor=?',(args.tenant,who))
        return
    if args.set_password:
        import getpass
        from identity import password_record
        st=Store(args.db);pw=password_record(getpass.getpass('Hasło testowe: '))
        with st.connect() as c:
            if not st.pg:st.sql(c,'BEGIN IMMEDIATE')
            s=st.read(c,args.tenant,lock=True);find(s['users'],args.set_password).update(pw);s['revision']+=1;st.write(c,args.tenant,s);st.sql(c,'DELETE FROM auth_sessions_v2 WHERE tenant=? AND actor=?',(args.tenant,args.set_password))
        return
    adapter=None
    if args.oidc:
        from oidc import OIDC
        adapter=OIDC.from_env()
    if args.trusted_proxy and not (args.public_demo and args.secure_cookie):ap.error('--trusted-proxy requires --public-demo and --secure-cookie')
    print(f'Skedio SYNTHETIC — http://{args.host}:{args.port}',flush=True);App((args.host,args.port),args.db,not (args.authenticated_test or args.oidc),args.secure_cookie,adapter,args.public_demo,args.trusted_proxy).serve_forever()
if __name__=='__main__':main()
