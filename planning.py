"""Independent planning requirements and non-mutating capacity diagnostics."""
from collections import Counter,defaultdict
from domain import TIMES,pattern_rows,schedule_score

def requirements_for(rows,pattern):
    result=[]
    for r in rows:
        value=r.get('hours_'+pattern,r['hours']) if pattern in ('A','B') else r['hours']
        if value:result.append({**r,'hours':value})
    return result

def diagnostics(s,pattern='all'):
    from server import require
    require(pattern in ('all','A','B'),'Nieznany cykl')
    rows=requirements_for(s['requirements'],pattern);blocked=set(map(tuple,s['availability']));slots=5*len(TIMES);teachers={x['id']:x for x in s['teachers']};issues=[];loads=Counter();pupils=Counter();types=Counter();rooms=Counter(r['type'] for r in s['rooms'])
    for q in rows:
        h=q['hours'];t=q['teacher_id'];loads[t]+=h;types[q['room_type']]+=h
        for p in set(q['student_ids']):pupils[p]+=h
        if q['subject_id'] not in teachers.get(t,{}).get('subjects',[]):issues.append({'code':'qualification','group':q['group_id'],'subject':q['subject_id']})
        if not any(r['type']==q['room_type'] and r['capacity']>=len(q['student_ids']) for r in s['rooms']):issues.append({'code':'room_capacity','group':q['group_id'],'subject':q['subject_id']})
    for t,h in loads.items():
        available=slots-sum(x[0]==t for x in blocked)
        if h>available:issues.append({'code':'teacher_overload','teacher':t,'hours':h,'available':available})
    for p,h in pupils.items():
        if h>slots:issues.append({'code':'student_overload','student':p,'hours':h,'available':slots})
    for kind,h in types.items():
        if h>rooms[kind]*slots:issues.append({'code':'room_overload','room_type':kind,'hours':h,'available':rooms[kind]*slots})
    return {'pattern':pattern,'issues':issues,'necessary_checks_only':True,'hours':sum(q['hours'] for q in rows)}

def organization(s):
    rows=[]
    for t in s['teachers']:
        qs=[q for q in s['requirements'] if q['teacher_id']==t['id']];a=sum(q['hours'] for q in requirements_for(qs,'A'));b=sum(q['hours'] for q in requirements_for(qs,'B'))
        rows.append({'teacher_id':t['id'],'teacher':t['name'],'weekly':sum(q['hours'] for q in qs),'hours_A':a,'hours_B':b,'average':(a+b)/2,'assignments':len(qs)})
    return {'rows':rows,'total_A':sum(x['hours_A'] for x in rows),'total_B':sum(x['hours_B'] for x in rows),'diagnostics':[diagnostics(s,p) for p in ('A','B')],'label':'Zestawienie organizacyjne — nie jest urzędowym arkuszem organizacyjnym'}

def metrics(rows,cycle='weekly'):
    """Comparable gaps per pupil and teacher; A/B summed over two weeks."""
    by_pattern=('A','B') if cycle=='ab' else ('all',);result={'teacher_gaps':0,'student_gaps':0,'late_lessons':0,'lessons':0}
    for pat in by_pattern:
        slots=defaultdict(set);current=pattern_rows(rows,pat)
        for p in current:
            slots[('teacher',p['teacher_id'],p['day'])].add(p['slot'])
            for student in set(p['student_ids']):slots[('student',student,p['day'])].add(p['slot'])
        for (kind,_,_),hours in slots.items():result[kind+'_gaps']+=max(hours)-min(hours)+1-len(hours)
        result['late_lessons']+=sum(p['slot']>=6 for p in current);result['lessons']+=len(current)
    return result


def scoped_locks(s,cycle,group):
    """Freeze other groups and preserve explicit locks. Never mutates the published plan."""
    from server import require,find
    if not group:return s['locks']
    find(s['groups'],group);require(s['schedule'] and any(x['group_id']==group for x in s['schedule']),'Brak opublikowanego planu tej grupy')
    ab=any(x.get('pattern','all')!='all' for x in s['schedule']);require((cycle=='ab')==ab,'Częściowa zmiana wymaga zachowania dotychczasowego cyklu')
    keys=('group_id','subject_id','teacher_id','day','slot','room_id','pattern');rows={tuple(x.get(k,'all') for k in keys):x for x in s['locks']}
    for x in s['schedule']:
        if x['group_id']!=group:rows[tuple(x.get(k,'all') for k in keys)]=x
    return list(rows.values())
