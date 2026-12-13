from domain import monday, day_of, solve_schedule, school_today
from datetime import date

ROLES={'student':'Uczeń','parent':'Rodzic','teacher':'Nauczyciel','director':'Dyrekcja','secretary':'Sekretariat','admin':'Administrator'}

def seed():
    now=school_today(); week=monday(now.isoformat()); start=now.year if now.month>=9 else now.year-1
    users=[{'id':'student','name':'Aleksander Mazur','role':'student','student_id':'s1'}, {'id':'parent','name':'Marta Mazur','role':'parent','children':['s1','s5']}, {'id':'teacher','name':'Anna Kowalska','role':'teacher','teacher_id':'t1'}, {'id':'teacher2','name':'Piotr Nowak','role':'teacher','teacher_id':'t2'}, {'id':'director','name':'Ewa Wiśniewska','role':'director'}, {'id':'secretary','name':'Maria Zielińska','role':'secretary'}, {'id':'admin','name':'Administrator demo','role':'admin'}]
    subjects=[{'id':'math','name':'Matematyka','color':'indigo'},{'id':'pol','name':'Język polski','color':'rose'},{'id':'phys','name':'Fizyka','color':'teal'},{'id':'eng','name':'Język angielski','color':'blue'},{'id':'it','name':'Informatyka','color':'amber'},{'id':'hist','name':'Historia','color':'slate'}]
    teachers=[{'id':'t1','name':'Anna Kowalska','subjects':['math','phys']},{'id':'t2','name':'Piotr Nowak','subjects':['math','it']},{'id':'t3','name':'Joanna Lis','subjects':['pol','hist']},{'id':'t4','name':'Magdalena Wójcik','subjects':['eng','hist']},{'id':'t5','name':'Tomasz Pawlak','subjects':['phys','it']}]
    users.extend({'id':f'teacher{i}','name':t['name'],'role':'teacher','teacher_id':t['id']} for i,t in enumerate(teachers[2:],3))
    students=[{'id':f's{i+1}','name':n,'class_id':'4B' if i<4 else '2A','number':i%4+1,'active':True} for i,n in enumerate(['Aleksander Mazur','Julia Dąbrowska','Michał Kowal','Zofia Lis','Klara Mazur','Adam Baran','Maria Wójcik','Filip Nowak'])]
    groups=[{'id':g,'name':g,'student_ids':[s['id'] for s in students if s['class_id']==g]} for g in ['4B','2A']]
    rooms=[{'id':'204','name':'204','capacity':32,'type':'general'},{'id':'108','name':'108','capacity':30,'type':'general'},{'id':'112','name':'112','capacity':30,'type':'general'},{'id':'301','name':'301','capacity':24,'type':'lab'}]
    requirements=[]
    for group in groups:
        for sub,teacher,hours in [('math','t1',5),('pol','t3',4),('phys','t5',3),('eng','t4',3),('it','t2',2),('hist','t3',2)]:
            requirements.append({'group_id':group['id'],'student_ids':group['student_ids'],'subject_id':sub,'teacher_id':teacher,'hours':hours,'room_type':'lab' if sub=='it' else 'general'})
    solved=solve_schedule(requirements,{t['id']:t for t in teachers},{r['id']:r for r in rooms})
    schedule=[{**x,'id':f'p{i+1}'} for i,x in enumerate(solved['lessons'])]
    lessons=[]
    for x in schedule:
        if x['day']<2:
            lessons.append({'id':f"{week}:{x['id']}",'plan_id':x['id'],'date':day_of(week,x['day']),'group_id':x['group_id'],'subject_id':x['subject_id'],'teacher_id':x['teacher_id'],'topic':'Powtórzenie i ćwiczenia','attendance':{s:('absent' if s=='s1' and x['slot']==0 else 'present') for s in x['student_ids']},'version':1})
    grades=[]
    for i,sub in enumerate(subjects):
        for j,student in enumerate(students):
            grades.append({'id':f'g{i}-{j}','student_id':student['id'],'subject_id':sub['id'],'group_id':student['class_id'],'teacher_id':next(t for s,t,_ in [('math','t1',5),('pol','t3',4),('phys','t5',3),('eng','t4',3),('it','t2',2),('hist','t3',2)] if s==sub['id']),'value':[4,5,3,5,4,4,6,3][j],'weight':2,'title':'Sprawdzian 1','comment':'','date':day_of(week,0),'published':True,'version':1})
    return {'school':{'name':'Liceum demonstracyjne','year':f'{start}/{start+1}','profile':'Liceum ogólnokształcące','lesson_minutes':45},'week':week,'users':users,'subjects':subjects,'teachers':teachers,'students':students,'groups':groups,'rooms':rooms,'requirements':requirements,'schedule':schedule,'schedule_history':[],'lessons':lessons,'grades':grades,'grade_columns':[],'school_tasks':[],'learning_progress':[],'assessments':[{'id':'a1','group_id':'4B','subject_id':'math','teacher_id':'t1','title':'Sprawdzian – funkcje','date':day_of(week,4),'scope':'Funkcje i ich własności','type':'Sprawdzian'},{'id':'a2','group_id':'4B','subject_id':'phys','teacher_id':'t5','title':'Kartkówka – ruch','date':day_of(week,3),'scope':'Ruch jednostajny','type':'Kartkówka'}],'messages':[{'id':'m1','from':'director','to':['teacher','parent','student'],'title':'Organizacja tygodnia','body':'W piątek odbędzie się spotkanie informacyjne. Szczegóły w sekretariacie.','date':day_of(week,0),'read_by':[],'kind':'announcement'}],'requests':[],'substitutions':[],'absences':[],'documents':[],'personal_tasks':[],'audit':[],'preferences':{},'revision':1}
