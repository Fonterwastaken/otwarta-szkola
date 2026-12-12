"""Conservative, explicit student departure workflow; preserve historical records."""
from copy import deepcopy
from domain import monday, day_of, validate_schedule

def leave_school(s,u,d):
    from server import require,find,txt,today,uid
    from school_year import within_year
    require(u['role']=='secretary');require(d.get('revision')==s['revision'],'Dane szkoły zmieniły się')
    st=find(s['students'],d.get('student_id'));sid=st['id'];require(st.get('active',True),'Uczeń nieaktywny');require(d.get('confirm')==st['name'],'Potwierdź imię i nazwisko ucznia');reason=txt(d.get('reason'),300)
    start=monday(today());require(within_year(s,today()),'Poza rokiem szkolnym');require(s['week']<=start,'Opublikowany późniejszy plan wymaga korekty');require(not any(l['date']>=start for l in s['lessons']) and not any(q['date']>=start for q in s['substitutions']),'Istnieje dokumentacja lub zastępstwa w tym tygodniu; wymagana procedura ręczna');require(not any(x['student_id']==sid and x.get('status')=='pending' for x in s['enrollments']),'Najpierw rozstrzygnij przeniesienie');require(not any(x['student_id']==sid and x['status']=='Oczekuje' for x in s['requests']),'Najpierw rozstrzygnij formalności');require(not any(x['student_id']==sid and not x['published'] for x in s['grades']),'Najpierw opublikuj lub rozstrzygnij szkice ocen')
    if s['week']<start:
        s['schedule_history'].append({'week':s['week'],'schedule':deepcopy(s['schedule'])});s['week']=start;mapping={x['id']:uid() for x in s['schedule']}
        for x in s['schedule']+s['locks']:x['id']=mapping[x['id']]
    for x in s['groups']+s['requirements']+s['schedule']:x['student_ids']=[v for v in x['student_ids'] if v!=sid]
    st.update(active=False,departed_at=today());s['enrollments'].append({'id':uid(),'student_id':sid,'from_group':st['class_id'],'to_group':None,'effective':today(),'status':'departed','reason':reason})
    # Account remains available for authorized historic records; no current assignments or grades can be added.
    return {'ok':True,'historical_records_retained':True}
