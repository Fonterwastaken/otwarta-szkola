"""Assessment workload based on actual overlapping pupil rosters, not class labels."""
from datetime import date

def assessment_workload(s,group_id,day,exclude=None):
    from server import find
    group=find(s['groups'],group_id);ids=set(group['student_ids']);counts={i:0 for i in ids};overlaps=[]
    groups={g['id']:set(g['student_ids']) for g in s['groups']}
    for a in s['assessments']:
        if a['id']==exclude or a['date']!=day or a['type']!='Sprawdzian':continue
        common=ids & groups.get(a['group_id'],set())
        if common:
            overlaps.append({'id':a['id'],'group_id':a['group_id'],'subject_id':a['subject_id'],'title':a['title'],'count':len(common)})
            for i in common:counts[i]+=1
    limit=s['policy'].get('max_assessments_per_day',2)
    return {'existing_max':max(counts.values(),default=0),'affected_count':sum(n>=limit for n in counts.values()),'limit':limit,'overlaps':overlaps}

def check(s,u,d,old=None):
    from server import require,can_teach,valid_date,txt
    from school_year import within_year,day_exception
    group=d.get('group_id');subject=d.get('subject_id');dt=valid_date(d.get('date'));kind=d.get('type')
    require(can_teach(s,u,group,subject),'Brak przydziału')
    require(within_year(s,dt),'Termin poza rokiem szkolnym')
    require(kind in ('Sprawdzian','Kartkówka','Projekt','Zadanie'),'Nieznany typ')
    if kind in ('Sprawdzian','Kartkówka'):
        require(date.fromisoformat(dt).weekday()<5 and not day_exception(s,dt),'Wybierz dzień zajęć')
    data=assessment_workload(s,group,dt,old['id'] if old else None)
    reason=''
    if kind=='Sprawdzian' and data['affected_count']:
        reason=txt(d.get('override_reason'),300) if d.get('override_reason') else ''
        require(bool(reason),f"Limit sprawdzianów: {data['affected_count']} uczniów przekroczyłoby limit {data['limit']}. Zmień termin lub podaj uzasadnienie.")
    return dt,reason

def alternatives(s,group_id,day,exclude=None):
    from datetime import timedelta
    from school_year import within_year,day_exception
    from server import today
    base=date.fromisoformat(day);rows=[]
    for i in range(1,22):
        dt=(base+timedelta(days=i)).isoformat()
        if dt<today() or not within_year(s,dt) or date.fromisoformat(dt).weekday()>=5 or day_exception(s,dt):continue
        x=assessment_workload(s,group_id,dt,exclude)
        if not x['affected_count']:rows.append({'date':dt,'existing_max':x['existing_max'],'limit':x['limit']})
    return sorted(rows,key=lambda x:(x['existing_max'],x['date']))[:5]

def calendar_workload(s,group_id,start,exclude=None):
    from datetime import timedelta
    from school_year import within_year,day_exception
    base=date.fromisoformat(start);rows=[]
    for i in range(42):
        day=base+timedelta(days=i);dt=day.isoformat()
        valid=within_year(s,dt)
        result=assessment_workload(s,group_id,dt,exclude) if valid else {'existing_max':0,'affected_count':0}
        rows.append({'date':dt,'in_year':valid,'school_day':valid and day.weekday()<5 and not day_exception(s,dt),'existing_max':result['existing_max'],'affected_count':result['affected_count']})
    return rows
