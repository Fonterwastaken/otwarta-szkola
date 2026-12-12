"""Reproducible, synthetic 800-pupil schedule benchmark. Never real school data.
The independently constructed feasible witness checks fixture consistency; it is
not a solver result. --solve requires an actual mathematical solver, and exits nonzero on failure.
"""
import argparse,json,time,sys
from collections import Counter
from domain import validate_schedule,schedule_score
from scheduler import solve

def fixture():
    groups=[{'id':f'G{g:02}','student_ids':[f'S{g:02}-{i:02}' for i in range(25)]} for g in range(32)]
    subjects=['math','pol','eng','hist','phys','it'];teachers={f'T-{sub}-{g}':{'id':f'T-{sub}-{g}','subjects':[sub]} for sub in subjects for g in range(6)}
    rooms={f'R{i:02}':{'id':f'R{i:02}','capacity':30,'type':'general' if i<27 else 'lab'} for i in range(33)}
    reqs=[];witness=[];reqmap={}
    for g,group in enumerate(groups):
        for sub in subjects:
            q={'group_id':group['id'],'student_ids':group['student_ids'],'subject_id':sub,'teacher_id':f'T-{sub}-{g//6}','room_type':'lab' if sub=='it' else 'general','hours':5};reqs.append(q);reqmap[g,sub]=q
    for d in range(5):
        for slot in range(6):
            available={kind:[k for k,v in rooms.items() if v['type']==kind] for kind in ('general','lab')}
            for g in range(32):
                q=reqmap[g,subjects[(g+slot)%6]];witness.append({**q,'day':d,'slot':slot,'room_id':available[q['room_type']].pop()})
    return reqs,teachers,rooms,witness

def check(rows,reqs,teachers,rooms):
    keys=lambda q:(q['group_id'],q['subject_id'],q['teacher_id'],tuple(q['student_ids']),q['room_type'])
    expected=Counter()
    for q in reqs:expected[keys(q)]+=q['hours']
    return validate_schedule(rows,teachers,rooms)+([] if Counter(keys(q) for q in rows)==expected else ['Incorrect lesson counts'])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--solve',action='store_true');ap.add_argument('--time-limit',type=int,default=120);args=ap.parse_args();reqs,t,r,w=fixture();start=time.monotonic();errors=check(w,reqs,t,r);report={'pupils':800,'classes':32,'teachers':len(t),'rooms':len(r),'weekly_lessons':len(w),'witness_errors':errors,'validation_seconds':round(time.monotonic()-start,3),'witness_score':schedule_score(w),'solver_executed':False}
    if errors:print(json.dumps(report,indent=2));return 1
    if args.solve:
        start=time.monotonic();result=solve(reqs,t,r,time_limit=args.time_limit);report.update(solver_executed=result.get('engine') in ('cp-sat','scipy-milp'),solver_engine=result.get('engine'),solver_status=result['status'],solver_seconds=round(time.monotonic()-start,3),solver_errors=check(result['lessons'],reqs,t,r) if result['status']=='feasible' else [])
        print(json.dumps(report,indent=2));return 0 if report['solver_executed'] and result['status']=='feasible' and not report['solver_errors'] else 2
    print(json.dumps(report,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
