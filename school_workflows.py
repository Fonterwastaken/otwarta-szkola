"""Versioned curriculum, school-specific forms and guardian access in synthetic staging.
All writes are dispatched inside the existing school transaction. No official records.
"""
from copy import deepcopy
from datetime import datetime, timezone

ACTIONS={'curriculum_save','curriculum_archive','form_template_save','form_template_disable','form_submit','guardian_access','document_publish','document_withdraw'}

def audit(s,u,action,record):
    from server import uid
    s['audit'].append({'id':uid(),'actor':u['id'],'action':action,'at':datetime.now(timezone.utc).isoformat(),'record':deepcopy(record)})

def execute(s,u,a,d):
    from server import require,find,txt,uid,today,related_students,can_teach,integer
    from school_year import is_closed
    r=u['role'];require(not is_closed(s) or a=='guardian_access','Rok zarchiwizowany')
    if a.startswith('curriculum_'):
        require(r=='teacher');old=find(s['curriculum'],d['id']) if d.get('id') else None
        if old:require(old['teacher_id']==u['teacher_id'] and old['version']==d.get('version'),'Konflikt wersji lub brak uprawnień')
        if a=='curriculum_archive':
            require(old is not None and not old.get('archived'),'Nie znaleziono aktywnego tematu');audit(s,u,a,old);old.update(archived=True,version=old['version']+1);return {'ok':True}
        group=d.get('group_id');sub=d.get('subject_id');require(can_teach(s,u,group,sub));require(not old or (not old.get('archived') and (group,sub)==(old['group_id'],old['subject_id'])),'Nie można zmienić przydziału tematu')
        row={'id':old['id'] if old else uid(),'group_id':group,'subject_id':sub,'teacher_id':u['teacher_id'],'title':txt(d.get('title'),300),'order':integer(d.get('order'),1,999),'planned_hours':integer(d.get('planned_hours'),1,40),'version':old['version']+1 if old else 1,'archived':False}
        require(not any(x['id']!=row['id'] and not x.get('archived') and (x['teacher_id'],x['group_id'],x['subject_id'],x['order'])==(row['teacher_id'],group,sub,row['order']) for x in s['curriculum']),'Numer tematu już istnieje')
        if old:audit(s,u,'curriculum_previous',old);s['curriculum'].remove(old)
        s['curriculum'].append(row);return {'id':row['id']}
    if a.startswith('form_template_'):
        require(r=='director');old=find(s['form_templates'],d['id']) if d.get('id') else None
        if old:require(old['version']==d.get('version'),'Konflikt wersji formularza')
        if a=='form_template_disable':
            require(old is not None);audit(s,u,a,old);old.update(active=False,version=old['version']+1);return {'ok':True}
        fields=d.get('fields');require(isinstance(fields,list) and 1<=len(fields)<=6 and all(isinstance(f,dict) for f in fields),'Od 1 do 6 pól');clean=[]
        for i,f in enumerate(fields):
            kind=f.get('kind');require(kind in ('text','yesno'),'Nieznany typ pola');clean.append({'id':str(i+1),'label':txt(f.get('label'),100),'kind':kind,'required':f.get('required') is True})
        route=d.get('route');require(route in (['secretary'],['director'],['secretary','director']),'Nieprawidłowa ścieżka zatwierdzenia');audience=d.get('audience');require(audience in ('parent','student','both'),'Nieznani odbiorcy')
        require(txt(d.get('title'),100) not in ('Usprawiedliwienie','Zaświadczenie','Konsultacja','Zgoda'),'Nazwa zarezerwowana dla standardowej sprawy')
        row={'id':old['id'] if old else uid(),'title':txt(d.get('title'),100),'fields':clean,'route':route,'audience':audience,'active':True,'version':old['version']+1 if old else 1}
        if old:audit(s,u,'form_template_previous',old);s['form_templates'].remove(old)
        s['form_templates'].append(row);return {'id':row['id']}
    if a=='form_submit':
        require(r in ('parent','student'));sid=d.get('student_id');require(sid in related_students(s,u) and find(s['students'],sid).get('active',True));t=find(s['form_templates'],d.get('template_id'));require(t['active'] and t['audience'] in (r,'both') and d.get('version')==t['version'],'Formularz zmienił się lub jest niedostępny');answers=d.get('answers');require(isinstance(answers,dict) and set(answers)<={f['id'] for f in t['fields']},'Nieznane pola');clean={}
        for f in t['fields']:
            v=answers.get(f['id'],'');require(isinstance(v,str),'Nieprawidłowa odpowiedź');v=v.strip();require(not f['required'] or v,'Uzupełnij wymagane pola');require(not v or f['kind']=='text' and len(v)<=500 or f['kind']=='yesno' and v in ('Tak','Nie'),'Nieprawidłowa odpowiedź');clean[f['id']]=v
        q={'id':uid(),'from':u['id'],'student_id':sid,'type':t['title'],'lesson_id':None,'body':'\n'.join(f"{f['label']}: {clean[f['id']]}" for f in t['fields']),'date':today(),'status':'Oczekuje','form_snapshot':deepcopy(t),'answers':clean,'step':0,'decisions':[],'version':1};s['requests'].append(q);return {'id':q['id']}
    if a in ('document_publish','document_withdraw'):
        require(r=='director');doc=find(s['documents'],d.get('id'));require(doc.get('version',1)==d.get('version'),'Dokument zmienił się');publish=a=='document_publish';require(doc['status']==('Szkic' if publish else 'Udostępniony'),'Nieprawidłowy stan dokumentu');reason='' if publish else txt(d.get('reason'),300);audit(s,u,'document_previous',doc);doc.update(status='Udostępniony' if publish else 'Wycofany',version=doc.get('version',1)+1,decision_by=u['id'],decision_date=today(),decision_reason=reason);return {'ok':True}
    if a=='guardian_access':
        require(r=='secretary');require(d.get('revision')==s['revision'],'Dane szkoły zmieniły się');p=find(s['users'],d.get('guardian_id'));require(p['role']=='parent');st=find(s['students'],d.get('student_id'));reason=txt(d.get('reason'),300);grant=d.get('grant');require(type(grant)==bool,'Wybierz rodzaj decyzji');require(not grant or st.get('active',True),'Uczeń nieaktywny');children=set(p.get('children',[]));require((st['id'] in children)!=grant,'Brak zmiany uprawnień');audit(s,u,'guardian_access_previous',{'guardian_id':p['id'],'student_id':st['id'],'granted':not grant,'reason':reason});children.add(st['id']) if grant else children.remove(st['id']);p['children']=sorted(children);return {'ok':True,'revoke_actor':p['id']}
    require(False,'Nieznana operacja')

def decide(s,u,q,d):
    from server import require,today,txt
    require(q['status']=='Oczekuje' and q['version']==d.get('version'),'Wniosek zmieniony');require(q['form_snapshot']['route'][q['step']]==u['role'],'Sprawa oczekuje na inną rolę');status=d.get('status');require(status in ('Zaakceptowany','Odrzucony'),'Nieprawidłowa decyzja');reason=txt(d.get('reason'),500) if status=='Odrzucony' else '';audit(s,u,'form_decision_previous',q);q['decisions'].append({'actor':u['id'],'role':u['role'],'date':today(),'status':status,'reason':reason});q['version']+=1
    if status=='Zaakceptowany' and q['step']+1<len(q['form_snapshot']['route']):q['step']+=1
    else:q.update(status=status,decided_by=u['id'],decided_at=today())
    return {'ok':True}

def project(s,u,v):
    from server import related_students
    role=u['role'];ids=related_students(s,u);v['curriculum']=[]
    if role in ('teacher','director'):
        for x in s['curriculum']:
            if role=='director' or x['teacher_id']==u.get('teacher_id'):
                v['curriculum'].append({**x,'completed_hours':sum(l.get('curriculum_id')==x['id'] for l in s['lessons'])})
    v['form_templates']=[x for x in s['form_templates'] if role=='director' or role in ('parent','student') and x['active'] and x['audience'] in (role,'both')]
    v['guardians']=[{'id':x['id'],'name':x['name'],'children':x.get('children',[])} for x in s['users'] if x['role']=='parent'] if role=='secretary' else []
    # A previous applicant no longer has current access to that pupil's formalities.
    if role in ('parent','student'):
        v['requests']=[q for q in v['requests'] if q['student_id'] in ids]
        v['documents']=[x for x in v['documents'] if x['status']=='Udostępniony']
        v['appointments']=[x for x in v['appointments'] if not x.get('booked_by') or x.get('student_id') in ids]
    if role in ('director','secretary'):
        v['requests']=[q for q in v['requests'] if not q.get('form_snapshot') or role in q['form_snapshot']['route'][:q['step']+1]]
    return v
