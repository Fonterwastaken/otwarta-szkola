"""CP-SAT timetable with separate exact room assignment.
Room capacity/type constraints are nested, so per-slot threshold counts are
necessary and sufficient for an injective assignment. Fixed room locks reserve
specific rooms. This avoids a Boolean per requirement × slot × room.
"""
from collections import defaultdict
from domain import TIMES, validate_schedule, schedule_score, solve_schedule as fallback


def allocate_rooms(rows, rooms, locks=()):
    """Assign rooms without changing times. Raise on impossible/ambiguous locks."""
    keys=lambda x: (x['group_id'],x['subject_id'],x['teacher_id'],x['day'],x['slot'])
    by_slot=defaultdict(list); fixed={}; occupied=set()
    for lock in locks:
        k=keys(lock);rk=(lock['day'],lock['slot'],lock['room_id'])
        if k in fixed or rk in occupied or lock['room_id'] not in rooms:raise ValueError('Conflicting room locks')
        fixed[k]=lock['room_id'];occupied.add(rk)
    used=set();result=[]
    for row in rows:by_slot[row['day'],row['slot']].append(row)
    for (day,slot),batch in sorted(by_slot.items()):
        available={rid:r for rid,r in rooms.items() if (day,slot,rid) not in occupied}
        for row in sorted(batch,key=lambda x:(-len(x['student_ids']),keys(x))):
            k=keys(row);kind=row.get('room_type','general');size=len(row['student_ids'])
            if k in fixed:
                rid=fixed[k];r=rooms[rid]
                if k in used or r['type']!=kind or r['capacity']<size:raise ValueError('Invalid fixed room')
                used.add(k)
            else:
                choices=[(r['capacity'],rid) for rid,r in available.items() if r['type']==kind and r['capacity']>=size]
                if not choices:raise ValueError('No feasible room')
                _,rid=min(choices);available.pop(rid)
            result.append({**row,'room_id':rid})
    if used!=set(fixed):raise ValueError('Unmatched room locks')
    return result


def solve(requirements,teachers,rooms,unavailable=(),locks=(),priority='balanced',hint=(),time_limit=12):
    import os
    if os.environ.get('SKEDIO_SOLVER_ENGINE')=='milp':
        from solver_milp import solve_milp
        return solve_milp(requirements,teachers,rooms,unavailable,locks,priority,time_limit)
    try:from ortools.sat.python import cp_model
    except ImportError:
        if sum(q['hours'] for q in requirements)>250:
            try:
                from solver_milp import solve_milp
                import scipy
            except ImportError:pass
            else:return solve_milp(requirements,teachers,rooms,unavailable,locks,priority,time_limit)
        if sum(q['hours'] for q in requirements)>250:return {'status':'unavailable','reason':'Duża szkoła wymaga OR-Tools.','lessons':[],'engine':'bounded-backtracking'}
        return {**fallback(requirements,teachers,rooms,unavailable,locks=locks),'engine':'bounded-backtracking'}
    model=cp_model.CpModel();blocked={tuple(x) for x in unavailable};resources=defaultdict(list);cost=[];choices=[];daily=defaultdict(list);room_needs=defaultdict(list);reserved=defaultdict(set);fixed={};positions={}
    def failure(reason):return {'status':'infeasible','reason':reason,'lessons':[],'engine':'cp-sat'}
    def reqkey(q):return (q['group_id'],q['subject_id'],q['teacher_id'])
    reqids=defaultdict(list)
    for i,req in enumerate(requirements):reqids[reqkey(req)].append(i)
    for l in locks:
        ids=reqids.get(reqkey(l),[]);d=l.get('day');slot=l.get('slot');rid=l.get('room_id')
        if len(ids)!=1 or type(d)!=int or type(slot)!=int or not 0<=d<5 or not 0<=slot<len(TIMES) or rid not in rooms:return failure('Nieprawidłowa blokada')
        i=ids[0];req=requirements[i];r=rooms[rid]
        if (i,d,slot) in fixed or rid in reserved[d,slot] or r['type']!=req.get('room_type','general') or r['capacity']<len(req['student_ids']) or (req['teacher_id'],d,slot) in blocked:return failure('Sprzeczne blokady sal lub dostępności')
        fixed[i,d,slot]=rid;reserved[d,slot].add(rid)
    membership=defaultdict(set)
    for i,req in enumerate(requirements):
        for sid in req['student_ids']:membership[sid].add(i)
    cohorts=defaultdict(list)
    for sid,signature in membership.items():cohorts[tuple(sorted(signature))].append(sid)
    by_req=defaultdict(list);cohort_weight={}
    for cid,(signature,members) in enumerate(cohorts.items()):
        cohort_weight[cid]=len(members)
        for i in signature:by_req[i].append(cid)
    for i,req in enumerate(requirements):
        if req['subject_id'] not in teachers.get(req['teacher_id'],{}).get('subjects',[]):return failure('Brak kwalifikacji')
        size=len(req['student_ids']);kind=req.get('room_type','general');opts=[]
        if not any(r['type']==kind and r['capacity']>=size for r in rooms.values()):return failure('Brak odpowiedniej sali')
        for d in range(5):
            for slot in range(len(TIMES)):
                if (req['teacher_id'],d,slot) in blocked:continue
                if (i,d,slot) not in fixed and not any(r['type']==kind and r['capacity']>=size and rid not in reserved[d,slot] for rid,r in rooms.items()):continue
                v=model.NewBoolVar(f'x_{i}_{d}_{slot}');opts.append(v);positions[i,d,slot]=v;choices.append((v,req,d,slot));daily[i,d].append(v)
                for key in [('t',req['teacher_id'],d,slot)]+[('s',cid,d,slot) for cid in by_req[i]]:resources[key].append(v)
                if (i,d,slot) in fixed:model.Add(v==1)
                else:room_needs[kind,d,slot].append((size,v))
                cost.append(v*max(0,slot-4)*2)
        model.Add(sum(opts)==req['hours'])
    for vs in resources.values():model.Add(sum(vs)<=1)
    for (kind,d,slot),needs in room_needs.items():
        capacities=[r['capacity'] for rid,r in rooms.items() if r['type']==kind and rid not in reserved[d,slot]]
        for threshold in {size for size,_ in needs}:
            model.Add(sum(v for size,v in needs if size>=threshold)<=sum(c>=threshold for c in capacities))
    actors={(k[0],k[1],k[2]) for k in resources}
    for typ,actor,d in actors:
        occ=[]
        for slot in range(len(TIMES)):
            b=model.NewBoolVar(f'occ_{typ}_{actor}_{d}_{slot}');model.Add(b==sum(resources.get((typ,actor,d,slot),[])));occ.append(b)
        for slot in range(1,len(TIMES)-1):
            before=model.NewBoolVar(f'b_{typ}_{actor}_{d}_{slot}');after=model.NewBoolVar(f'a_{typ}_{actor}_{d}_{slot}');gap=model.NewBoolVar(f'g_{typ}_{actor}_{d}_{slot}');model.AddMaxEquality(before,occ[:slot]);model.AddMaxEquality(after,occ[slot+1:]);model.Add(gap>=before+after-occ[slot]-1);cost.append(gap*(8 if priority==('teacher' if typ=='t' else 'student') else 3)*(cohort_weight[actor] if typ=='s' else 1))
    for k,vs in daily.items():
        extra=model.NewIntVar(0,len(TIMES),f'extra_{k}');model.Add(extra>=sum(vs)-1);cost.append(extra*2)
    # Optional known plan used only as search hint, never as the claimed solver result.
    if hint:
        selected={(reqkey(x),x['day'],x['slot']) for x in hint}
        for (i,d,slot),v in positions.items():model.AddHint(v,int((reqkey(requirements[i]),d,slot) in selected))
    model.Minimize(sum(cost));solver=cp_model.CpSolver();solver.parameters.max_time_in_seconds=time_limit;solver.parameters.num_search_workers=1;solver.parameters.random_seed=7;status=solver.Solve(model)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE):return {'status':'infeasible' if status==cp_model.INFEASIBLE else 'limit','reason':solver.StatusName(status),'lessons':[],'engine':'cp-sat'}
    rows=[{**req,'day':d,'slot':slot} for v,req,d,slot in choices if solver.Value(v)]
    try:rows=allocate_rooms(rows,rooms,locks)
    except ValueError as e:return {'status':'invalid','reason':str(e),'lessons':[],'engine':'cp-sat'}
    errors=validate_schedule(rows,teachers,rooms,unavailable)
    return {'status':'invalid' if errors else 'feasible','lessons':rows,'score':schedule_score(rows),'errors':errors,'engine':'cp-sat','optimal':status==cp_model.OPTIMAL,'time_variables':len(positions)}
