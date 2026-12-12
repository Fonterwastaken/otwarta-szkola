"""Synthetic school-year lifecycle. No official report card or legal signature.
All mutating calls run inside Store.change's transaction.
"""
import copy, hashlib, json
from datetime import date, timedelta
from domain import monday, day_of

CONDUCT = ('Wzorowe','Bardzo dobre','Dobre','Poprawne','Nieodpowiednie','Naganne')
YEAR_ACTIONS = {'conduct_grade','year_preview','year_close','next_year_preview','next_year_start','historical_results','report_preview','calendar_day','calendar_remove','absence_batch','substitution_batch','hours_report','classification_batch','create_class','set_terms','calendar_range'}
READ_ACTIONS = {'year_preview','next_year_preview','historical_results','report_preview','hours_report'}
FROZEN_ACTIONS = {'conduct_grade','calendar_day','calendar_remove','absence_batch','substitution_batch'}
YEAR_DATA = ('school','students','groups','subjects','teachers','rooms','requirements','schedule','schedule_history','lessons','grades','grade_columns','school_tasks','learning_progress','classifications','conduct','calendar_days','enrollments','assessments','materials','substitutions','absences','documents','requests','terms','availability','locks','promotion_decisions','appointments','import_jobs','curriculum')
RESET = ('lessons','grades','grade_columns','school_tasks','learning_progress','classifications','conduct','calendar_days','enrollments','assessments','materials','substitutions','absences','documents','requests','terms','availability','locks','promotion_decisions','schedule','schedule_history','appointments','import_jobs','curriculum')

def year_bounds(s):
    start=int(s['school']['year'].split('/')[0]);return f'{start}-09-01',f'{start+1}-08-31'

def within_year(s,d):
    a,b=year_bounds(s);return a<=d<=b

def day_exception(s,d):
    return next((x for x in s['calendar_days'] if x['date']==d),None)

def is_closed(s):
    return any(x['year']==s['school']['year'] for x in s['archives'])

def expected(s):
    active={x['id'] for x in s['students'] if x.get('active',True)}
    return {(sid,q['subject_id']) for q in s['requirements'] for sid in q['student_ids'] if sid in active}

def readiness(s):
    active={x['id'] for x in s['students'] if x.get('active',True)}
    missing=expected(s)-{(x['student_id'],x['subject_id']) for x in s['classifications'] if x['term']=='annual' and x['published']}
    conduct=active-{x['student_id'] for x in s['conduct'] if x['term']=='annual' and x['published']}
    counts={'unassigned_students':len(active-{sid for sid,_ in expected(s)}),'missing_annual':len(missing),'missing_conduct':len(conduct),'draft_grades':sum(not x['published'] for x in s['grades']),'pending_requests':sum(x['status']=='Oczekuje' for x in s['requests']),'pending_transfers':sum(x.get('status')=='pending' for x in s['enrollments']),'pending_substitutions':sum(x['status']=='draft' for x in s['substitutions'])}
    return {'ready':not any(counts.values()),'counts':counts,'missing_annual':[{'student_id':a,'subject_id':b} for a,b in sorted(missing)],'missing_conduct':sorted(conduct),'revision':s['revision'],'year':s['school']['year'],'closed':is_closed(s),'official':False}

def snapshot(s,u,decisions=None):
    from server import uid,today
    payload={k:copy.deepcopy(s[k]) for k in YEAR_DATA};raw=json.dumps(payload,ensure_ascii=False,sort_keys=True)
    row={'id':uid(),'year':s['school']['year'],'date':today(),'hash':hashlib.sha256(raw.encode()).hexdigest(),'payload':raw,'status':'closed-demo' if decisions is not None else 'snapshot-demo'}
    s['archives'].append(row);return {k:v for k,v in row.items() if k!='payload'}

def decisions_for(s,rows):
    from server import require,txt
    require(isinstance(rows,list),'Wymagane decyzje dla uczniów');active={x['id']:x for x in s['students'] if x.get('active',True)}
    require(len(rows)==len(active) and {x.get('student_id') for x in rows}==set(active),'Decyzja wymagana dokładnie raz dla każdego aktywnego ucznia')
    result=[]
    for x in rows:
        sid=x['student_id'];status=x.get('status');require(status in ('promoted','repeat','graduated','departed'),'Nieznana decyzja');target=txt(x.get('target_group'),32) if status in ('promoted','repeat') else None
        result.append({'id':sid,'student_id':sid,'status':status,'target_group':target,'from_group':active[sid]['class_id']})
    return result

def next_preview(s):
    from server import require
    a=next((x for x in s['archives'] if x['year']==s['school']['year'] and x['status']=='closed-demo'),None);require(a is not None,'Najpierw zakończ rok pełnym procesem klasyfikacji')
    require(hashlib.sha256(a['payload'].encode()).hexdigest()==a['hash'],'Niezgodna integralność archiwum');p=json.loads(a['payload']);dec=p['promotion_decisions'];start=int(s['school']['year'].split('/')[0])+1
    require(dec==s['promotion_decisions'],'Decyzje zmienione po archiwizacji');groups={}
    for x in dec:
        if x['target_group']:groups.setdefault(x['target_group'],[]).append(x['student_id'])
    return {'year':f'{start}/{start+1}','week':monday(f'{start}-09-01'),'groups':[{'id':g,'name':g,'student_ids':ids} for g,ids in sorted(groups.items())],'continuing':sum(len(v) for v in groups.values()),'leaving':sum(not x['target_group'] for x in dec),'revision':s['revision'],'official':False}

def report(s,sid):
    from server import find
    st=find(s['students'],sid);names={x['id']:x['name'] for x in s['subjects']}
    grades=[{'subject':names.get(x['subject_id'],x['subject_id']),'value':x['value']} for x in s['classifications'] if x['student_id']==sid and x['term']=='annual' and x['published']]
    conduct=next((x['value'] for x in s['conduct'] if x['student_id']==sid and x['term']=='annual' and x['published']),None)
    return {'year':s['school']['year'],'student':st['name'],'group':st['class_id'],'grades':grades,'conduct':conduct,'official':False,'label':'Zestawienie klasyfikacji — NIE jest świadectwem'}

def project(s,u,v):
    from server import related_students
    role=u['role'];ids=related_students(s,u)
    v['calendar_days']=s['calendar_days'] if role!='admin' else []
    v['conduct']=[x for x in s['conduct'] if role=='director' or role in ('parent','student') and x['student_id'] in ids and x['published']]
    v['year_readiness']=readiness(s) if role=='director' else None
    v['year_closed']=is_closed(s);v['year_bounds']=year_bounds(s)
    v['historical_years']=[]
    if role in ('parent','student'):
        for a in s['archives']:
            if a['year']==s['school']['year']:continue
            p=json.loads(a['payload']);eligible=ids&{x['id'] for x in p['students']}
            if eligible:v['historical_years'].append({'id':a['id'],'year':a['year']})
    return v

def execute(s,u,a,d):
    from server import require,find,txt,uid,valid_date,related_students,command,today,integer
    role=u['role'];ids=related_students(s,u)
    if a=='historical_results':
        require(role in ('parent','student'));sid=d.get('student_id');require(sid in ids);arc=find(s['archives'],d.get('id'));require(hashlib.sha256(arc['payload'].encode()).hexdigest()==arc['hash'],'Błąd integralności');p=json.loads(arc['payload']);find(p['students'],sid)
        return {'year':arc['year'],'grades':[g for g in p['grades'] if g['student_id']==sid and g['published']],'classifications':[g for g in p['classifications'] if g['student_id']==sid and g['published']],'conduct':[g for g in p.get('conduct',[]) if g['student_id']==sid and g['published']],'lessons':[{'date':l['date'],'subject_id':l['subject_id'],'topic':l['topic'],'status':l['attendance'][sid]} for l in p['lessons'] if sid in l['attendance']]}
    if a=='report_preview':
        sid=d.get('student_id');require(role in ('director','secretary') or role in ('parent','student') and sid in ids);return report(s,sid)
    if a=='classification_batch':
        require(role=='teacher' and not is_closed(s));rows=d.get('rows');require(isinstance(rows,list) and 1<=len(rows)<=100 and len({x.get('student_id') for x in rows})==len(rows),'Nieprawidłowa lista');require(d.get('revision')==s['revision'],'Dane klasyfikacji zmieniły się');
        for row in rows:command(s,u,'classification',{**row,'subject_id':d.get('subject_id'),'term':d.get('term')})
        return {'count':len(rows)}
    require(role=='director')
    if a=='year_preview':return readiness(s)
    if a=='next_year_preview':return next_preview(s)
    if a=='hours_report':
        start=valid_date(d.get('start'));end=valid_date(d.get('end'));require(start<=end and within_year(s,start) and within_year(s,end),'Zakres poza rokiem');rows=[]
        for t in s['teachers']:
            ls=[l for l in s['lessons'] if l['teacher_id']==t['id'] and start<=l['date']<=end];subs={(x['plan_id'],x['date']) for x in s['substitutions'] if x['status']=='published' and not x['cancelled'] and x['teacher_id']==t['id']};rows.append({'teacher':t['name'],'lessons':len(ls),'substitutions':sum((l['plan_id'],l['date']) in subs for l in ls)})
        return {'start':start,'end':end,'rows':rows,'official':False}
    if a=='next_year_start':
        p=next_preview(s);require(d.get('revision')==s['revision'] and d.get('confirm')==p['year'],'Wymagane aktualne potwierdzenie');dec={x['student_id']:x for x in s['promotion_decisions']};
        for st in s['students']:
            if st['id'] in dec:
                x=dec[st['id']];st.update(active=bool(x['target_group']),class_id=x['target_group'],status=x['status'])
        for g in p['groups']:
            for i,sid in enumerate(g['student_ids'],1):find(s['students'],sid)['number']=i
        # A new year needs new teaching assignments; copying old ones silently is unsafe.
        for key in RESET:s[key]=[]
        s['groups']=p['groups'];s['requirements']=[];s['school']['year']=p['year'];s['week']=p['week'];s['policy']['term']='1'
        return {'year':p['year'],'groups':len(p['groups']),'requires_assignments':True}
    require(not is_closed(s),'Rok zarchiwizowany')
    if a=='year_close':
        p=readiness(s);require(p['ready'],'Niekompletna klasyfikacja lub nierozstrzygnięte sprawy');require(d.get('revision')==s['revision'] and d.get('confirm')==p['year'],'Wymagane aktualne potwierdzenie');s['promotion_decisions']=decisions_for(s,d.get('decisions'));return snapshot(s,u,s['promotion_decisions'])
    if a=='create_class':
        name=txt(d.get('name'),32);require(not any(g['id']==name for g in s['groups']),'Oddział już istnieje');require(all(c.isalnum() or c in ' -_' for c in name),'Nieprawidłowa nazwa oddziału');s['groups'].append({'id':name,'name':name,'student_ids':[]});return {'ok':True}
    if a=='set_terms':
        a0,b0=year_bounds(s);split=valid_date(d.get('split'));require(a0<split<b0,'Granica poza rokiem');require(d.get('revision')==s['revision'],'Dane zmieniły się');s['terms']=[{'id':'1','start':a0,'end':day_of(split,-1)},{'id':'2','start':split,'end':b0}];return {'ok':True}
    if a=='calendar_range':
        first=valid_date(d.get('start'));last=valid_date(d.get('end'));require(first<=last and within_year(s,first) and within_year(s,last),'Zakres poza rokiem');require(d.get('revision')==s['revision'],'Dane zmieniły się');n=(date.fromisoformat(last)-date.fromisoformat(first)).days;require(n<=90,'Maksymalnie 91 dni');label=txt(d.get('label'),120);days=[day_of(first,i) for i in range(n+1) if date.fromisoformat(day_of(first,i)).weekday()<5];require(days,'Brak dni roboczych');require(not any(l['date'] in days for l in s['lessons']) and not any(q['date'] in days for q in s['substitutions']),'Zakres obejmuje dokumentację lub zastępstwa');s['calendar_days']=[x for x in s['calendar_days'] if x['date'] not in days]+[{'id':dt,'date':dt,'label':label,'kind':'no_lessons'} for dt in days];return {'count':len(days)}
    if a=='conduct_grade':
        st=find(s['students'],d.get('student_id'));require(st.get('active',True));term=d.get('term');value=d.get('value');require(term in ('1','annual') and value in CONDUCT,'Nieprawidłowa ocena zachowania');key=f'{st["id"]}:{term}';old=next((x for x in s['conduct'] if x['id']==key),None);require(not old or old['version']==d.get('version'),'Konflikt wersji');
        if old:s['audit'].append({'id':uid(),'actor':u['id'],'action':'conduct_previous','record':copy.deepcopy(old),'at':today()});s['conduct'].remove(old)
        s['conduct'].append({'id':key,'student_id':st['id'],'term':term,'value':value,'published':d.get('published') is True,'version':old['version']+1 if old else 1});return {'ok':True}
    if a in ('calendar_day','calendar_remove'):
        dt=valid_date(d.get('date'));require(within_year(s,dt) and date.fromisoformat(dt).weekday()<5,'Wybierz dzień roboczy roku szkolnego');require(not any(l['date']==dt for l in s['lessons']) and not any(q['date']==dt for q in s['substitutions']),'Dzień ma dokumentację lub zastępstwa');require(d.get('revision')==s['revision'],'Kalendarz zmienił się');s['calendar_days']=[x for x in s['calendar_days'] if x['date']!=dt]
        if a=='calendar_day':s['calendar_days'].append({'id':dt,'date':dt,'label':txt(d.get('label'),120),'kind':'no_lessons'})
        return {'ok':True}
    if a=='absence_batch':
        dt=valid_date(d.get('date'));require(within_year(s,dt));teachers=d.get('teacher_ids');require(isinstance(teachers,list) and 1<=len(teachers)<=100 and len(teachers)==len(set(teachers)),'Wybierz nauczycieli');
        for t in teachers:command(s,u,'absence',{'teacher_id':t,'date':dt})
        return {'count':len(teachers)}
    if a=='substitution_batch':
        rows=d.get('rows');require(isinstance(rows,list) and 1<=len(rows)<=100 and len({x.get('id') for x in rows})==len(rows),'Nieprawidłowa lista');require(d.get('revision')==s['revision'],'Zastępstwa zmieniły się');
        for row in rows:command(s,u,'substitute',row)
        return {'count':len(rows)}
    require(False,'Nieznana operacja')
