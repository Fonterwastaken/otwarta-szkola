"""Transactional in-app notifications. External push is deliberately disconnected."""
from datetime import datetime,timezone

def emit_events(before,s,actor,action):
    from server import uid
    from hashlib import sha256
    def emit(key,users,title,kind,target=None,week=None):
        event_id=sha256(key.encode()).hexdigest()[:32]
        if any(x['id']==event_id for x in s['outbox']):return
        active={u['id'] for u in s['users'] if u.get('active',True)};users=sorted(set(users)&active-{actor})
        if users:s['outbox'].append({'id':event_id,'to':users,'title':title,'kind':kind,'at':datetime.now(timezone.utc).isoformat(),'read_by':[],'delivery':'in-app',**({'target_id':target} if target else {}),**({'target_week':week} if week else {})})
    old={x['id']:x for x in before['grades']}
    for g in s['grades']:
        if g['published'] and (g['id'] not in old or not old[g['id']]['published'] or g['version']!=old[g['id']]['version']):
            users=[u['id'] for u in s['users'] if u.get('student_id')==g['student_id'] or g['student_id'] in u.get('children',[])]
            emit(f"grade:{g['id']}:{g['version']}",users,'Nowa lub zaktualizowana ocena','grades',g['id'])
    mids={x['id'] for x in before['messages']}
    for m in s['messages']:
        if m['id'] not in mids:emit('message:'+m['id'],m['to'],'Zmiana planu' if m['title']=='Zmiana planu' else 'Nowa wiadomość','messages',m['id'])
    old={x['id']:x for x in before['requests']}
    for q in s['requests']:
        if q['id'] in old and q['status']!=old[q['id']]['status']:emit('request:'+q['id']+q['status'],[q['from']],'Wniosek został rozpatrzony','requests',q['id'])
    if action in ('form_submit','decide_request'):
        for q in s['requests']:
            if not q.get('form_snapshot') or q['status']!='Oczekuje':continue
            prior=old.get(q['id'])
            if prior and prior.get('step')==q['step']:continue
            role=q['form_snapshot']['route'][q['step']]
            emit(f"form:{q['id']}:{q['step']}",[u['id'] for u in s['users'] if u['role']==role],'Nowy wniosek do rozpatrzenia','requests',q['id'])
    if action in ('document_publish','document_withdraw'):
        from server import related_students
        old_docs={x['id']:x for x in before['documents']}
        for x in s['documents']:
            if old_docs.get(x['id'])==x:continue
            users=[u['id'] for u in s['users'] if u['role'] in ('student','parent') and x['student_id'] in related_students(s,u)]
            emit(f"document:{x['id']}:{x['version']}",users,'Zaktualizowano dokument szkolny','requests',x['id'])
    if action in ('publish_schedule','move_lesson','calendar_day','calendar_range','calendar_remove'):
        emit('schedule:'+s['week']+':'+str(s['revision']),[u['id'] for u in s['users'] if u['role'] in ('student','parent','teacher')],'Opublikowano nową wersję planu','plan',week=s['week'])

    previous={a['id']:a for a in before.get('assessments',[])};current={a['id']:a for a in s['assessments']}
    if action in ('assessment','assessment_edit','assessment_cancel'):
        for aid in sorted(set(previous)|set(current)):
            old=previous.get(aid);new=current.get(aid)
            if old==new:continue
            row=new or old;group=next((g for g in s['groups'] if g['id']==row['group_id']),None)
            members=set(group['student_ids']) if group else set()
            users=[u['id'] for u in s['users'] if u.get('student_id') in members or members.intersection(u.get('children',[]))]
            emit(f"assessment:{aid}:{s['revision']}",users,'Odwołano termin' if not new else 'Zmieniono termin sprawdzianu' if old else 'Nowy termin w kalendarzu','assessments',aid)
