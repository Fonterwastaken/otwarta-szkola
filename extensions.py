"""School-year workflows, explicit authorization and staged migration.
All exported documents are internal demonstration formats, not MEN documents.
"""
import copy,csv,io,hashlib,json
from collections import Counter
from datetime import date
from xml.etree import ElementTree as ET
from domain import monday,day_of,validate_schedule,average,week_pattern,pattern_rows

def plan_for(s,week):
    versions=[*s['schedule_history'],{'week':s['week'],'schedule':s['schedule']}]
    options=[x for x in versions if x['week']<=week]
    return pattern_rows(max(options,key=lambda x:x['week'])['schedule'],week_pattern(s['school']['year'],week)) if options else []

def grade_value(d):
    from server import require,txt
    kind=d.get('kind','numeric');v=d.get('value');detail={'kind':kind}
    if kind=='numeric':require(type(v) in (int,float) and 1<=v<=6,'Ocena musi być od 1 do 6')
    elif kind=='points':
        maximum=d.get('maximum');require(type(v) in (int,float) and type(maximum) in (int,float) and 0<=v<=maximum<=10000 and maximum>0,'Nieprawidłowe punkty');detail.update(points=v,maximum=maximum);v=None
    elif kind=='descriptive':detail['description']=txt(d.get('description'),2000);v=None
    elif kind=='symbol':detail['symbol']=txt(d.get('symbol'),8);require(detail['symbol'] in ['1+','2+','3+','4+','5+','6-','5-','4-','3-','2-','+','-','np','bz'],'Nieznany symbol');v=None
    else:require(False,'Nieznana skala')
    return v,detail

def extra_projection(s,u,v):
    from server import related_students
    role=u['role'];ids=related_students(s,u);groups={g['id'] for g in v['groups']};teacher=u.get('teacher_id');staff=role in ('director','secretary')
    v['policy']=s['policy'];v['terms']=s['terms'];v['classifications']=[x for x in s['classifications'] if role=='director' or role=='teacher' and x['teacher_id']==teacher or role in ('student','parent') and x['student_id'] in ids and x['published']];v['materials']=[x for x in s['materials'] if x['group_id'] in groups and (x['published'] or x['teacher_id']==teacher)];v['enrollments']=[x for x in s['enrollments'] if x['student_id'] in ids and staff];v['archives']=[{k:y for k,y in x.items() if k!='payload'} for x in s['archives']] if role=='director' else [];v['appointments']=[x for x in s['appointments'] if role=='director' or x['teacher_id']==teacher or x.get('booked_by')==u['id'] or role in ('parent','student') and not x.get('booked_by')];v['import_jobs']=[{k:y for k,y in x.items() if k!='rows'} for x in s['import_jobs'] if x['actor']==u['id']] if role=='secretary' else [];v['availability']=s['availability'] if role=='director' else [];v['locks']=s['locks'] if role=='director' else [];v['plan_versions']=[x['week'] for x in s['schedule_history']]+[s['week']] if role!='admin' else [];v['notifications']=[{**x,'to':[u['id']],'read_by':[u['id']] if u['id'] in x['read_by'] else []} for x in s['outbox'] if u['id'] in x['to']];v['privacy']={'mode':'synthetic','own_fields':list(v['me']),'operator':'Administrator instancji demonstracyjnej','external_integrations':'Niepołączone'};v['users']=[{k:x[k] for k in ('id','name','role') if k in x}|{'active':x.get('active',True)} for x in s['users']] if role=='admin' else []
    # Only current substitutions on the current plan in operational UI; historical records retained.
    # Keep date-scoped changes visible even when the latest plan version differs.
    v['substitutions']=[x for x in v['substitutions'] if monday(x['date'])==s['week']]
    v['week_pattern']=week_pattern(s['school']['year'],s['week'])
    v['alternating_plan']=any(x.get('pattern','all')!='all' for x in s['schedule'])
    from school_year import project
    return project(s,u,v)

def calendar_view(s,u,week):
    from server import projection,valid_date,require
    week=valid_date(week);require(monday(week)==week,'Wybierz poniedziałek');cl=copy.deepcopy(s);cl['schedule']=plan_for(s,week);cl['week']=week
    # Keep historical definitions for substitution references; only projection is returned.
    cl['schedule_history']=[*s['schedule_history'],{'week':s['week'],'schedule':s['schedule']}]
    return projection(cl,u)

def execute(s,u,a,d):
    from server import require,find,txt,uid,today,valid_date,integer,related_students,can_teach,command
    role=u['role'];own=u.get('teacher_id');ids=related_students(s,u)
    from school_year import YEAR_ACTIONS, execute as execute_year
    if a in YEAR_ACTIONS:return execute_year(s,u,a,d)
    if a=='read_notification':
        x=find(s['outbox'],d.get('id'));require(u['id'] in x['to']);
        if u['id'] not in x['read_by']:x['read_by'].append(u['id'])
        return {'ok':True}
    if a=='week_view':return calendar_view(s,u,d.get('week'))
    if a=='set_policy':
        require(role=='director');profile=d.get('profile');require(profile in ('liceum','podstawowa','technikum','branzowa','artystyczna','dorosli','specjalna'),'Nieznany profil');s['policy'].update(profile=profile,max_assessments_per_day=integer(d.get('max_assessments_per_day'),1,10));return {'ok':True}
    if a=='availability':
        require(role=='director');t=find(s['teachers'],d.get('teacher_id'));key=[t['id'],integer(d.get('day'),0,4),integer(d.get('slot'),0,7)];s['availability']=[x for x in s['availability'] if x!=key];
        if d.get('blocked',True):s['availability'].append(key)
    elif a=='lock_lesson':
        require(role=='director');p=find(s['schedule'],d.get('id'));s['locks']=[x for x in s['locks'] if x['id']!=p['id']]
        if d.get('locked',True):s['locks'].append({k:p[k] for k in ('id','group_id','subject_id','teacher_id','day','slot','room_id')}|{'pattern':p.get('pattern','all')})
    elif a=='requirement_hours':
        require(role=='director');q=next((x for x in s['requirements'] if x['group_id']==d.get('group_id') and x['subject_id']==d.get('subject_id')),None);require(q is not None,'Nie znaleziono przydziału');q['hours']=integer(d.get('hours'),1,20);q.pop('hours_A',None);q.pop('hours_B',None)
    elif a=='requirement_pattern':
        require(role=='director');require(d.get('revision')==s['revision'],'Przydziały zmieniły się');q=next((x for x in s['requirements'] if x['group_id']==d.get('group_id') and x['subject_id']==d.get('subject_id')),None);require(q is not None,'Nie znaleziono przydziału');a_hours=integer(d.get('hours_A'),0,20);b_hours=integer(d.get('hours_B'),0,20);require(a_hours+b_hours>0,'Przydział musi mieć godziny');q.update(hours_A=a_hours,hours_B=b_hours)
    elif a=='classification':
        st=find(s['students'],d.get('student_id'));sub=d.get('subject_id');require(role=='teacher' and st.get('active',True) and any(q['teacher_id']==own and q['subject_id']==sub and st['id'] in q['student_ids'] for q in s['requirements']));term=d.get('term');require(term in ('1','2','annual'),'Nieznany okres');value=integer(d.get('value'),1,6);key=f'{st["id"]}:{sub}:{term}';old=next((x for x in s['classifications'] if x['id']==key),None);require(not old or old['teacher_id']==own);require(not old or d.get('version')==old['version'],'Wymagana aktualna wersja');
        if old:s['audit'].append({'id':uid(),'actor':u['id'],'action':'classification_previous','record':copy.deepcopy(old),'at':today()});s['classifications'].remove(old)
        s['classifications'].append({'id':key,'student_id':st['id'],'subject_id':sub,'teacher_id':own,'term':term,'value':value,'published':bool(d.get('published')),'version':old['version']+1 if old else 1})
    elif a=='material':
        require(role=='teacher' and can_teach(s,u,d.get('group_id'),d.get('subject_id')));s['materials'].append({'id':uid(),'group_id':d['group_id'],'subject_id':d['subject_id'],'teacher_id':own,'title':txt(d.get('title')),'body':txt(d.get('body'),5000),'published':bool(d.get('published',True)),'date':today()})
    elif a=='appointment':
        require(role=='teacher');dt=valid_date(d.get('date'));require(dt>=today(),'Termin w przeszłości');time=txt(d.get('time'),5);from datetime import time as clock
        try:clock.fromisoformat(time)
        except ValueError:require(False,'Nieprawidłowa godzina')
        require(not any(x['teacher_id']==own and x['date']==dt and x['time']==time for x in s['appointments']),'Termin już istnieje');s['appointments'].append({'id':uid(),'teacher_id':own,'date':dt,'time':time,'booked_by':None})
    elif a=='book_appointment':
        require(role in ('parent','student'));x=find(s['appointments'],d.get('id'));require(x['date']>=today() and not x.get('booked_by'),'Termin niedostępny');require(d.get('student_id') in ids);x.update(booked_by=u['id'],student_id=d['student_id'])
    elif a=='transfer_student':
        require(role=='secretary');st=find(s['students'],d.get('student_id'));g=find(s['groups'],d.get('group_id'));old=st['class_id'];require(old!=g['id'],'Uczeń już jest w tym oddziale');require(not any(x['student_id']==st['id'] and x.get('status')=='pending' for x in s['enrollments']),'Istnieje oczekujące przeniesienie');start=day_of(monday(today()),7);s['enrollments'].append({'id':uid(),'student_id':st['id'],'from_group':old,'to_group':g['id'],'effective':start,'status':'pending'})
    elif a=='activate_transfer':
        require(role=='secretary');x=find(s['enrollments'],d.get('id'));require(x.get('status')=='pending' and x['effective']<=today(),'Przeniesienie jeszcze nie obowiązuje');st=find(s['students'],x['student_id']);g=find(s['groups'],x['to_group']);require(st['class_id']==x['from_group'],'Oddział ucznia uległ zmianie');require(monday(today())==x['effective'],'Wymagany aktualny termin przeniesienia');require(not any(l['date']>=x['effective'] for l in s['lessons']),'W tym tygodniu istnieje już dokumentacja; wymagana ręczna procedura');require(s['week']<=x['effective'],'Istnieje późniejszy plan');require(not any(q['date']>=x['effective'] for q in s['substitutions']),'Najpierw rozstrzygnij przyszłe zastępstwa');
        if s['week']<x['effective']:
            s['schedule_history'].append({'week':s['week'],'schedule':copy.deepcopy(s['schedule'])});s['week']=x['effective'];mapping={p['id']:uid() for p in s['schedule']};s['schedule']=[{**p,'id':mapping[p['id']]} for p in s['schedule']];s['locks']=[{**p,'id':mapping[p['id']]} for p in s['locks']]
        st['class_id']=g['id'];st['number']=max([z['number'] for z in s['students'] if z['class_id']==g['id'] and z['id']!=st['id']]+[0])+1
        for y in s['groups']+s['requirements']+s['schedule']:
            gid=y.get('group_id',y.get('id'));y['student_ids']=[z for z in y['student_ids'] if z!=st['id']]
            if gid==g['id']:y['student_ids'].append(st['id'])
        require(not validate_schedule(s['schedule'],{z['id']:z for z in s['teachers']},{z['id']:z for z in s['rooms']}),'Transfer powoduje konflikt planu');x['status']='active'
    elif a=='preview_import':
        from server import DomainError
        require(role=='secretary');raw=txt(d.get('csv'),20000).lstrip('\ufeff');trial=copy.deepcopy(s);errors=[];count=0
        try:
            result=command(trial,u,'import_students',{'csv':raw});count=result['imported']
        except DomainError as e:
            errors.append(str(e))
        job={'id':uid(),'actor':u['id'],'rows':raw if not errors else '', 'count':count,'errors':errors,'base_revision':s['revision']+1,'status':'invalid' if errors else 'ready'}
        # A new preview supersedes older uncommitted previews by this actor.
        for old in s['import_jobs']:
            if old['actor']==u['id'] and old['status']=='ready':old.update(status='superseded',rows='')
        s['import_jobs'].append(job);return {k:v for k,v in job.items() if k!='rows'}
    elif a=='commit_import':
        require(role=='secretary');job=find(s['import_jobs'],d.get('id'));require(job['actor']==u['id'] and job['status']=='ready' and job['base_revision']==s['revision'],'Import wymaga ponownego sprawdzenia');result=command(s,u,'import_students',{'csv':job['rows']});job.update(status='committed',rows='');return result
    elif a=='archive_year':
        from school_year import snapshot, is_closed
        require(role=='director');require(not is_closed(s),'Rok już zarchiwizowany');return snapshot(s,u)
    elif a=='download_archive':
        require(role=='director');x=find(s['archives'],d.get('id'));return {'payload':x['payload'],'sha256':x['hash']}
    elif a=='export_xml':
        require(role=='director');root=ET.Element('skedio-demo',{'version':'1','official':'false','year':s['school']['year']});
        for k in ('students','lessons','grades','classifications'):
            section=ET.SubElement(root,k)
            for row in s[k]:ET.SubElement(section,'record',{'id':row['id']}).text=json.dumps(row,ensure_ascii=False,sort_keys=True)
        return {'xml':ET.tostring(root,encoding='unicode'),'official':False}
    elif a=='set_account_active':
        require(role=='admin');x=find(s['users'],d.get('id'));require(x['id']!=u['id'],'Nie można wyłączyć własnego konta');x['active']=bool(d.get('active'))
    else:require(False,'Nieznana operacja')
    return {'ok':True}
