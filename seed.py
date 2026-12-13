from domain import monday, day_of, solve_schedule, school_today
from datetime import date, timedelta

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


def preview_seed():
    """Rich, deterministic fictional fixtures for new isolated public preview tenants."""
    s=seed();now=school_today();week=s['week'];start=int(s['school']['year'].split('/')[0]);lower=date(start,9,1);upper=date(start+1,8,31)
    names=['Natalia Wrona','Jakub Zielony','Lena Czerwińska','Kacper Krawiec','Emilia Sowa','Antoni Król','Hanna Brzoza','Oliwier Wróbel','Maja Gajda','Leon Wilk','Pola Łuczak','Jan Wesoły','Alicja Zając','Franciszek Wysocki','Nina Bąk','Igor Kłos']
    for i,n in enumerate(names):
        group='4B' if i<8 else '2A'
        s['students'].append({'id':f's{i+9}','name':n,'class_id':group,'number':5+i%8,'active':True})
    rosters={g['id']:[p['id'] for p in s['students'] if p['class_id']==g['id']] for g in s['groups']}
    for g in s['groups']:g['student_ids']=list(rosters[g['id']])
    for q in s['requirements']+s['schedule']:q['student_ids']=list(rosters[q['group_id']])
    for lesson in s['lessons']:
        for sid in rosters[lesson['group_id']]:lesson['attendance'].setdefault(sid,'present')
    topics={'math':['Funkcje i wykresy','Równania i nierówności','Powtórzenie przed sprawdzianem'],'pol':['Interpretacja tekstu','Argumentacja i rozprawka','Czytanie ze zrozumieniem'],'phys':['Ruch i jego opis','Energia i praca','Ćwiczenia obliczeniowe'],'eng':['Reading and vocabulary','Present and past tenses','Speaking practice'],'it':['Algorytmy i struktury danych','Ćwiczenia programistyczne','Projekt zespołowy'],'hist':['Chronologia wydarzeń','Analiza źródeł','Powtórzenie działu']}
    for offset in (7,14,21):
        past=(date.fromisoformat(week)-timedelta(days=offset)).isoformat()
        for p in s['schedule']:
            dt=day_of(past,p['day'])
            if not lower<=date.fromisoformat(dt)<=min(now,upper):continue
            roster=rosters[p['group_id']]
            s['lessons'].append({'id':f"{past}:{p['id']}",'plan_id':p['id'],'date':dt,'group_id':p['group_id'],'subject_id':p['subject_id'],'teacher_id':p['teacher_id'],'topic':topics[p['subject_id']][(p['slot']+offset//7)%3],'attendance':{sid:('late' if (i+p['slot']+offset)%13==0 else 'absent' if i>0 and (i+p['day']+offset)%17==0 else 'present') for i,sid in enumerate(roster)},'version':1})
    by_subject={q['subject_id']:q['teacher_id'] for q in s['requirements']}
    for i,subject in enumerate(s['subjects']):
        for j,st in enumerate(s['students']):
            rounds=range(3) if j<8 else range(4)
            for k in rounds:
                dt=max(lower,min(now,upper,date.fromisoformat(week)-timedelta(days=7*(k+1)))).isoformat()
                title=['Kartkówka','Praca na lekcji','Zadanie domowe','Sprawdzian 1'][k]
                s['grades'].append({'id':f'preview-g-{i}-{j}-{k}','student_id':st['id'],'subject_id':subject['id'],'group_id':st['class_id'],'teacher_id':by_subject[subject['id']],'value':2+(i*3+j+k*2)%5,'weight':[2,1,1,2][k],'title':title,'comment':'','date':dt,'published':True,'version':1})
    audience=[u['id'] for u in s['users'] if u['role']!='admin' and u['id']!='director']
    s['messages'][0].update(to=audience,schoolwide=True)
    for i,(title,body) in enumerate([('Konsultacje z nauczycielami','Terminy konsultacji dostępne są w sekretariacie. Uczniowie mogą zgłaszać pytania przed zajęciami.'),('Biblioteka szkolna','Zachęcamy do wypożyczania lektur i korzystania z czytelni podczas długiej przerwy.'),('Szkolny dzień projektów','Klasy przygotowują krótkie prezentacje swoich projektów. Szczegóły przekażą wychowawcy.')]):
        s['messages'].append({'id':f'preview-ann-{i}','from':'director','to':list(audience),'title':title,'body':body,'date':max(lower,min(now,upper)-timedelta(days=i+1)).isoformat(),'kind':'announcement','schoolwide':True,'read_by':['teacher'] if i==1 else []})
    for i,(sender,receivers,title,body) in enumerate([('teacher',['parent'],'Postępy z matematyki','Dziękuję za kontakt. Zachęcam do powtórzenia funkcji przed kolejną lekcją.'),('parent',['teacher'],'Pytanie o konsultacje','Czy możemy ustalić termin krótkiej rozmowy?'),('teacher',['student'],'Materiały do powtórki','Proszę przejrzeć przykłady z ostatniej lekcji.'),('secretary',['parent'],'Dokument szkolny','W sekretariacie można odebrać przygotowany dokument.'),('director',['secretary','teacher'],'Organizacja konsultacji','Proszę sprawdzić terminy przed udostępnieniem uczniom.'),('teacher2',['director'],'Pracownia informatyczna','Przesyłam informację o przygotowaniu stanowisk.')]):
        s['messages'].append({'id':f'preview-msg-{i}','from':sender,'to':receivers,'title':title,'body':body,'date':max(lower,min(now,upper)-timedelta(days=i%3)).isoformat(),'read_by':[],'kind':'message','thread_id':f'preview-thread-{i}'})
    for i,(sid,kind,status,body) in enumerate([('s1','Konsultacja','Oczekuje','Prośba o termin rozmowy.'),('s5','Zaświadczenie','Oczekuje','Prośba o zaświadczenie o uczęszczaniu do szkoły.'),('s1','Zgoda','Zaakceptowany','Zgoda na udział w zajęciach dodatkowych.'),('s5','Konsultacja','Odrzucony','Termin wymaga ponownego ustalenia.')]):
        s['requests'].append({'id':f'preview-request-{i}','from':'parent','student_id':sid,'type':kind,'lesson_id':None,'body':body,'date':max(lower,min(now,upper)-timedelta(days=i)).isoformat(),'status':status})
    s['materials']=[]
    for i,q in enumerate(s['requirements']):
        s['materials'].append({'id':f'preview-material-{i}','group_id':q['group_id'],'subject_id':q['subject_id'],'teacher_id':q['teacher_id'],'title':'Materiały do powtórki – '+topics[q['subject_id']][0],'body':'Powtórz zagadnienia z lekcji. Rozwiąż przykładowe ćwiczenia i zapisz pytania na konsultacje.','published':True,'date':max(lower,min(now,upper)).isoformat()})
        dt=min(upper,max(lower,now+timedelta(days=3+i%5)))
        if dt>=now:
            s['school_tasks'].append({'id':f'preview-task-{i}','group_id':q['group_id'],'subject_id':q['subject_id'],'teacher_id':q['teacher_id'],'student_ids':list(q['student_ids']),'title':'Przygotuj się: '+topics[q['subject_id']][1],'description':'Przeczytaj notatki z lekcji i rozwiąż dwa przykłady.','date':dt.isoformat(),'cancelled':False,'version':1})
    for i,(sid,kind) in enumerate([('s1','Zaświadczenie o uczęszczaniu do szkoły'),('s5','Potwierdzenie danych ucznia')]):
        s['documents'].append({'id':f'preview-doc-{i}','student_id':sid,'type':kind,'date':max(lower,min(now,upper)).isoformat(),'body':'DEMONSTRACJA – DOKUMENT NIEOFICJALNY\n'+kind,'status':'Szkic','version':1,'created_by':'secretary'})
    return s
