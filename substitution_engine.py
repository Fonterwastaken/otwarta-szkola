"""Maximum coverage per slot; balance accumulated daily substitution load as a secondary heuristic."""
from collections import Counter

def propose(s,dt):
    from server import candidates,plan_record
    pending=[q for q in s['substitutions'] if q['date']==dt and q['status']=='draft']
    by_slot={};loads=Counter(q.get('teacher_id') for q in s['substitutions'] if q['date']==dt and q['status']=='published' and not q.get('cancelled'))
    for q in pending:
        p=plan_record(s,q['plan_id']);by_slot.setdefault(p['slot'],[]).append((q,p))
    for slot,items in sorted(by_slot.items()):
        options={q['id']:sorted((t['id'] for t in candidates(s,p,dt)),key=lambda t:(loads[t],t)) for q,p in items};match={}
        def assign(qid,seen):
            for t in options[qid]:
                if t in seen:continue
                seen.add(t)
                if t not in match or assign(match[t],seen):match[t]=qid;return True
            return False
        for q,p in sorted(items,key=lambda pair:(len(options[pair[0]['id']]),pair[0]['id'])):assign(q['id'],set())
        chosen={qid:t for t,qid in match.items()}
        for q,p in items:q['teacher_id']=chosen.get(q['id'])
        loads.update(match.keys())
