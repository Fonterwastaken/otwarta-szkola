"""Explicit grading policies and linked retakes; never alter historical published grades."""
from copy import deepcopy

DEFAULT_THRESHOLDS=[0,30,50,70,85,95]

def policy_for(s,subject):
    return deepcopy(s['policy'].get('grading',{}).get(subject,{'retake':'all','thresholds':DEFAULT_THRESHOLDS,'convert_points':False}))

def set_policy(s,u,d):
    from server import require,find
    require(u['role']=='director');find(s['subjects'],d.get('subject_id'))
    require(d.get('revision')==s['revision'],'Zasady zostały zmienione. Odśwież dane.')
    thresholds=d.get('thresholds');mode=d.get('retake');convert=d.get('convert_points')
    require(isinstance(thresholds,list) and len(thresholds)==6 and all(type(x)==int and 0<=x<=100 for x in thresholds) and thresholds[0]==0 and all(a<b for a,b in zip(thresholds,thresholds[1:])),'Podaj sześć rosnących progów procentowych, od 0 do 100')
    require(mode in ('all','replace','best') and type(convert)==bool,'Nieprawidłowa polityka oceniania')
    s['policy'].setdefault('grading',{})[d['subject_id']]={'retake':mode,'thresholds':thresholds,'convert_points':convert}
    return {'ok':True}

def enrich(s,d,row,old):
    from server import require,find
    policy=policy_for(s,row['subject_id']);original_id=old.get('retake_of') if old else d.get('retake_of')
    if old:require('retake_of' not in d or d['retake_of']==original_id,'Nie zmieniaj powiązania istniejącej oceny')
    if original_id:
        original=find(s['grades'],original_id)
        require(original['published'] and not original.get('retake_of') and original['id']!=row['id'],'Wybierz pierwotną opublikowaną ocenę')
        require(all(original[k]==row[k] for k in ('student_id','subject_id','group_id','teacher_id')),'Poprawa musi dotyczyć tego samego ucznia, przedmiotu i przydziału')
        require(not any(g.get('retake_of')==original_id and g['id']!=row['id'] for g in s['grades']),'Poprawa już istnieje. Edytuj istniejący wpis.')
        row['retake_of']=original_id;row['retake_rule']=old.get('retake_rule','all') if old else policy['retake']
    if old and any(g.get('retake_of')==old['id'] for g in s['grades']):require(row['published'],'Ocena z powiązaną poprawą musi pozostać opublikowana')
    if row['kind']=='points':
        # Freeze the threshold policy on first creation/conversion; corrections do not silently change it.
        thresholds=old.get('point_thresholds') if old and old.get('kind')=='points' else (policy['thresholds'] if policy['convert_points'] else None)
        if thresholds is not None:
            row['point_thresholds']=deepcopy(thresholds);row['value']=max(i+1 for i,t in enumerate(thresholds) if row['points']*100>=t*row['maximum'])
    return row

def average_rows(grades):
    rows=list(grades);lookup={g.get('id'):g for g in rows if g.get('id')};exclude=set()
    for retake in rows:
        original=lookup.get(retake.get('retake_of'))
        if not original or not retake.get('published',True) or not original.get('published',True):continue
        if retake.get('value') is None or original.get('value') is None:continue
        rule=retake.get('retake_rule','all')
        if rule=='replace' or rule=='best' and retake['value']>=original['value']:exclude.add(original['id'])
        elif rule=='best':exclude.add(retake['id'])
    return [g for g in rows if g.get('id') not in exclude]
