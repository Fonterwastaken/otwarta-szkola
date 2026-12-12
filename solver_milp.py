"""Independent exact-constraint timetable solver using SciPy/HiGHS MILP.
No fixture-specific assumptions. Timeouts are not proofs of infeasibility.
Hard constraints identical to CP-SAT; objective intentionally simpler (late lessons).
"""
from collections import defaultdict, Counter
from domain import TIMES, validate_schedule, schedule_score


def solve_milp(requirements, teachers, rooms, unavailable=(), locks=(), priority='balanced', time_limit=12):
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint
    from scipy.sparse import coo_matrix
    from scheduler import allocate_rooms
    engine='scipy-milp'
    def fail(reason, status='infeasible'):
        return {'engine':engine,'status':status,'reason':reason,'lessons':[]}
    blocked=set(map(tuple,unavailable)); reqkeys=defaultdict(list); reserved=defaultdict(set); fixed={}
    def key(q):return (q['group_id'],q['subject_id'],q['teacher_id'])
    for i,q in enumerate(requirements):reqkeys[key(q)].append(i)
    for lock in locks:
        ids=reqkeys.get(key(lock),[]); d=lock.get('day'); s=lock.get('slot'); rid=lock.get('room_id')
        if len(ids)!=1 or type(d)!=int or type(s)!=int or not 0<=d<5 or not 0<=s<len(TIMES) or rid not in rooms:return fail('Nieprawidłowa blokada')
        i=ids[0]; q=requirements[i]; r=rooms[rid]
        if (i,d,s) in fixed or rid in reserved[d,s] or r['type']!=q.get('room_type','general') or r['capacity']<len(q['student_ids']) or (q['teacher_id'],d,s) in blocked:return fail('Sprzeczne blokady')
        fixed[i,d,s]=rid; reserved[d,s].add(rid)
    membership=defaultdict(set)
    for i,q in enumerate(requirements):
        for sid in q['student_ids']:membership[sid].add(i)
    signatures=set(tuple(sorted(v)) for v in membership.values()); by_req=defaultdict(list)
    for cid,sig in enumerate(sorted(signatures)):
        for i in sig:by_req[i].append(cid)
    variables=[]; lower=[]; upper=[]; costs=[]; groups=defaultdict(list); resources=defaultdict(list); room_needs=defaultdict(list); daily=defaultdict(list)
    for i,q in enumerate(requirements):
        size=len(q['student_ids']); kind=q.get('room_type','general'); teacher=q['teacher_id']
        if q['subject_id'] not in teachers.get(teacher,{}).get('subjects',[]):return fail('Brak kwalifikacji')
        if type(q['hours'])!=int or q['hours']<0:return fail('Nieprawidłowa liczba godzin')
        for d in range(5):
            for s in range(len(TIMES)):
                locked=(i,d,s) in fixed
                if (teacher,d,s) in blocked:continue
                if not locked and not any(r['type']==kind and r['capacity']>=size and rid not in reserved[d,s] for rid,r in rooms.items()):continue
                j=len(variables);variables.append((i,d,s));lower.append(int(locked));upper.append(1);costs.append(float(max(0,s-5)));groups[i].append(j);daily[i,d].append(j)
                for rk in [('t',teacher,d,s)]+[('s',cid,d,s) for cid in by_req[i]]:resources[rk].append(j)
                if not locked:room_needs[kind,d,s].append((size,j))
        if len(groups[i])<q['hours']:return fail('Za mało dostępnych godzin')
    if not variables:return {'engine':engine,'status':'feasible','lessons':[],'score':0,'optimal':True} if not any(q['hours'] for q in requirements) else fail('Brak zmiennych')
    rr=[];cc=[];vv=[];lo=[];hi=[]
    def constraint(indices,lb,ub,coeff=None):
        n=len(lo);lo.append(lb);hi.append(ub)
        for j,c in zip(indices,coeff if coeff is not None else [1]*len(indices)):rr.append(n);cc.append(j);vv.append(c)
    for i,q in enumerate(requirements):constraint(groups[i],q['hours'],q['hours'])
    for vs in resources.values():constraint(vs,0,1)
    for (kind,d,s),needs in room_needs.items():
        caps=[r['capacity'] for rid,r in rooms.items() if r['type']==kind and rid not in reserved[d,s]]
        for threshold in {size for size,_ in needs}:constraint([j for size,j in needs if size>=threshold],0,sum(c>=threshold for c in caps))
    # Penalize repeated lessons of the same subject on one day, without making them impossible.
    for (i,d),vs in daily.items():
        j=len(costs);costs.append(2.0);lower.append(0);upper.append(len(TIMES));constraint(vs+[j],-np.inf,1,[1]*len(vs)+[-1])
    A=coo_matrix((np.array(vv,dtype=float),(np.array(rr,dtype=np.int32),np.array(cc,dtype=np.int32))),shape=(len(lo),len(costs))).tocsc()
    result=milp(np.array(costs),integrality=np.ones(len(costs)),bounds=Bounds(lower,upper),constraints=LinearConstraint(A,lo,hi),options={'time_limit':max(0.1,float(time_limit)),'mip_rel_gap':0.05})
    if result.x is None:return fail(str(result.message),'infeasible' if result.status==2 else 'limit')
    selected=[(i,d,s) for j,(i,d,s) in enumerate(variables) if result.x[j]>0.5]
    if Counter(i for i,_,_ in selected)!=Counter({i:q['hours'] for i,q in enumerate(requirements) if q['hours']}):return fail('Niekompletny wynik solvera','invalid')
    try:rows=allocate_rooms([{**requirements[i],'day':d,'slot':s} for i,d,s in selected],rooms,locks)
    except ValueError as e:return fail(str(e),'invalid')
    errors=validate_schedule(rows,teachers,rooms,unavailable)
    return {'engine':engine,'status':'invalid' if errors else 'feasible','lessons':rows if not errors else [],'errors':errors,'score':schedule_score(rows),'optimal':result.status==0 and getattr(result,'mip_gap',1)==0,'time_variables':len(variables),'objective':'late-and-repeat-penalty'}
