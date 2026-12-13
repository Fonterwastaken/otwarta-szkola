"""Pure domain functions for Skedio. No personal data or network access."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from math import isfinite

DAYS = ['Poniedziałek','Wtorek','Środa','Czwartek','Piątek']
TIMES = ['08:00','08:55','09:50','10:45','11:40','12:35','13:30','14:25']
STATUSES = {'present','absent','late','excused','exempt'}

SCHOOL_TIMEZONE = 'Europe/Warsaw'

def school_today(now=None):
    instant=now or datetime.now(timezone.utc)
    if instant.tzinfo is None:raise ValueError('School clock requires an aware instant')
    return instant.astimezone(ZoneInfo(SCHOOL_TIMEZONE)).date()

def monday(value=None):
    day = date.fromisoformat(value) if value else school_today()
    return (day-timedelta(days=day.weekday())).isoformat()

def day_of(week, offset):
    return (date.fromisoformat(week)+timedelta(days=offset)).isoformat()

def average(grades):
    from grading import average_rows
    vals = [(g['value'],g['weight']) for g in average_rows(grades) if g.get('value') is not None]
    return round(sum(v*w for v,w in vals)/sum(w for _,w in vals),2) if vals and sum(w for _,w in vals) else None

def attendance_summary(records):
    counts = {s:0 for s in STATUSES}
    for r in records:
        if r['status'] in counts: counts[r['status']]+=1
    denominator = counts['present']+counts['late']+counts['absent']+counts['excused']
    return {**counts,'total':denominator,'percent':round(100*(counts['present']+counts['late'])/denominator,1) if denominator else None}

def week_pattern(year,week):
    start=int(year.split('/')[0]);anchor=date.fromisoformat(monday(f'{start}-09-01'))
    return 'A' if (date.fromisoformat(week)-anchor).days//7%2==0 else 'B'

def pattern_rows(rows,pattern):
    return [x for x in rows if x.get('pattern','all') in ('all',pattern)]

def validate_schedule(lessons, teachers, rooms, unavailable=()):
    if any(x.get('pattern','all') not in ('all','A','B') for x in lessons):return ['Nieznany cykl planu']
    if any(x.get('pattern','all')!='all' for x in lessons):
        return list(dict.fromkeys(f'Tydzień {pattern}: {e}' for pattern in ('A','B') for e in validate_schedule([{k:v for k,v in x.items() if k!='pattern'} for x in pattern_rows(lessons,pattern)],teachers,rooms,unavailable)))
    """Hard constraints: group membership intersections, teacher/room collisions,
    room capacity/type, qualification, availability. Input groups include student IDs."""
    seen={}; errors=[]; blocked={tuple(x) for x in unavailable}
    for x in lessons:
        t=teachers.get(x['teacher_id']); r=rooms.get(x['room_id'])
        if not t or not r: errors.append('Nieznany nauczyciel lub sala'); continue
        d,s=x['day'],x['slot']
        if not (isinstance(d,int) and 0<=d<5 and isinstance(s,int) and 0<=s<len(TIMES)):
            errors.append('Termin poza planem'); continue
        if x['subject_id'] not in t['subjects']: errors.append('Brak kwalifikacji')
        if len(x['student_ids'])>r['capacity'] or x.get('room_type','general')!=r['type']: errors.append('Niewłaściwa sala')
        if (x['teacher_id'],d,s) in blocked: errors.append('Nauczyciel niedostępny')
        keys=[('teacher',x['teacher_id'],d,s),('room',x['room_id'],d,s)]+[('student',v,d,s) for v in x['student_ids']]
        for k in keys:
            if k in seen: errors.append(f'Kolizja: {k[0]} {k[1]} · {DAYS[d]} {TIMES[s]}')
            seen[k]=True
    return list(dict.fromkeys(errors))

def schedule_score(lessons):
    slots=defaultdict(set)
    for x in lessons:
        for k in [('t',x['teacher_id'],x['day'])]+[('s',v,x['day']) for v in x['student_ids']]: slots[k].add(x['slot'])
    gaps=sum(max(a)-min(a)+1-len(a) for a in slots.values() if a)
    late=sum(max(0,x['slot']-5) for x in lessons)
    return gaps*3+late

def solve_schedule(requirements, teachers, rooms, unavailable=(), max_nodes=20000, locks=()):
    """Bounded deterministic backtracking. Returns a feasible plan, not a proof of
    optimality. Small demonstration instances only; a CP-SAT adapter is a future step."""
    blocked={tuple(x) for x in unavailable}; occupied=set(); result=[]; nodes=0
    items=[]
    lock_keys=('group_id','subject_id','teacher_id','day','slot','room_id')
    locked=[];remaining=[q['hours'] for q in requirements];seen=set()
    for lock in locks:
        key=tuple(lock.get(k) for k in lock_keys)
        if key in seen:continue
        seen.add(key)
        idx=next((i for i,q in enumerate(requirements) if all(q.get(k)==lock.get(k) for k in lock_keys[:3])),None)
        if idx is None or remaining[idx]<=0:return {'status':'infeasible','reason':'Blokada nie odpowiada przydziałowi','lessons':[],'nodes':nodes}
        req=requirements[idx];remaining[idx]-=1;locked.append({**req,**{k:lock[k] for k in lock_keys[3:]}})
    errors=validate_schedule(locked,teachers,rooms,unavailable)
    if errors:return {'status':'infeasible','reason':'; '.join(errors),'lessons':[],'nodes':nodes}
    for x in locked:
        d,slot=x['day'],x['slot'];occupied.update({('t',x['teacher_id'],d,slot),('r',x['room_id'],d,slot)}|{('s',v,d,slot) for v in x['student_ids']});result.append(x)
    for idx,req in enumerate(requirements):
        for i in range(remaining[idx]):
            options=[]
            for d in range(5):
                for s in range(len(TIMES)):
                    if (req['teacher_id'],d,s) in blocked: continue
                    for rid,r in sorted(rooms.items()):
                        if r['type']==req.get('room_type','general') and r['capacity']>=len(req['student_ids']):
                            options.append((d,s,rid))
            if req['subject_id'] not in teachers.get(req['teacher_id'],{}).get('subjects',[]): return {'status':'infeasible','reason':'Brak kwalifikacji','lessons':[],'nodes':nodes}
            items.append((req,i,options))
    items.sort(key=lambda v:len(v[2]))
    def dfs(idx):
        nonlocal nodes
        if idx==len(items): return True
        if nodes>=max_nodes: return False
        req,i,opts=items[idx]
        def rank(o):
            d,s,rid=o
            same=sum(x['group_id']==req['group_id'] and x['subject_id']==req['subject_id'] and x['day']==d for x in result)
            group=sum(x['group_id']==req['group_id'] and x['day']==d for x in result)
            return (same,group,s,d,rid)
        for d,s,rid in sorted(opts,key=rank):
            if nodes>=max_nodes: break
            nodes+=1
            keys={('t',req['teacher_id'],d,s),('r',rid,d,s)}|{('s',v,d,s) for v in req['student_ids']}
            if occupied&keys: continue
            occupied.update(keys); result.append({**req,'day':d,'slot':s,'room_id':rid})
            if dfs(idx+1): return True
            result.pop(); occupied.difference_update(keys)
        return False
    if not dfs(0): return {'status':'limit' if nodes>=max_nodes else 'infeasible','reason':'Nie znaleziono planu w limicie; sprawdź ograniczenia.','lessons':[],'nodes':nodes}
    errors=validate_schedule(result,teachers,rooms,unavailable)
    return {'status':'feasible' if not errors else 'invalid','lessons':result,'nodes':nodes,'score':schedule_score(result),'errors':errors}
