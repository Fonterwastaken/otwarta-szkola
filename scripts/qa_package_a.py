"""Package A browser acceptance on synthetic data. No production service access.

Run from repository root: python scripts/qa_package_a.py --engine chromium --output qa
With optional --axe path/to/axe.min.js, accessibility reports are produced for
representative routes; deterministic name/ARIA rules are gates. The broader
WCAG report requires human review, not a certificate.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import threading
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server import App
from playwright.sync_api import sync_playwright, expect

WIDTHS = (320, 360, 390, 430, 768, 1024, 1440, 1920)
ROLES = ('teacher', 'student', 'parent', 'director', 'secretary', 'admin')
GATE_RULES = {'button-name', 'document-title', 'html-has-lang', 'label',
              'aria-valid-attr', 'aria-valid-attr-value', 'duplicate-id-aria',
              'aria-hidden-focus', 'select-name', 'input-button-name', 'aria-prohibited-attr'}

def run(engine, output, axe_path=None):
    report = {'engine': engine, 'synthetic_only': True, 'reflow_note': '320 CSS px is a narrow viewport proxy, not a physical 200% browser zoom or screen reader test', 'views': [],
              'accessibility': [], 'performance': {}, 'journeys': [], 'errors': []}
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        app = App(('127.0.0.1', 0), str(Path(tmp) / 'qa.sqlite'), public_demo=True)
        thread = threading.Thread(target=app.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                options = {'headless': True}
                if engine == 'chromium':
                    options['args'] = ['--no-sandbox']
                    if os.environ.get('CHROMIUM_PATH'):
                        options['executable_path'] = os.environ['CHROMIUM_PATH']
                browser = getattr(pw, engine).launch(**options)
                # CSP bypass is restricted to this audit context, never the deployed app.
                context = browser.new_context(viewport={'width': 1440, 'height': 900},
                                              bypass_csp=bool(axe_path), reduced_motion='reduce')
                p = context.new_page()
                p.on('pageerror', lambda e: report['errors'].append(str(e)))
                p.goto(f'http://127.0.0.1:{app.server_port}/')
                p.locator('[data-action=login][data-id=teacher]').wait_for()
                if axe_path:
                    p.add_script_tag(path=str(axe_path))
                def audit(label):
                    if not axe_path:
                        return
                    findings = p.evaluate("""async()=>{const result=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return result.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))}""")
                    report['accessibility'].append({'view': label, 'violations': findings})
                def capture(label):
                    p.screenshot(path=str(output / (label + '.png')), animations='disabled', full_page=False)
                def switch(role):
                    p.set_viewport_size({'width':1440,'height':900})
                    if p.locator('#role').input_value()!=role:
                        p.locator('#role').select_option(role)
                    expect(p.locator('.layout')).to_have_attribute('data-role', role)
                def route(id):
                    p.set_viewport_size({'width':1440,'height':900})
                    target=p.locator('.sidebar [data-action=nav][data-id="'+id+'"]')
                    if target.count():target.first.click()
                    else:
                        p.locator('.sidebar [data-id=settings]').first.click()
                        p.locator('main [data-action=nav][data-id="'+id+'"]').click()
                    if id!='journal':expect(p.locator('.layout')).to_have_attribute('data-page',id)
                    else:
                        expect(p.locator('.layout')).to_have_attribute('data-page',re.compile(r'^(journal|grades|assessments)
                    expect(p.locator('h1')).to_be_visible()
                def reflow(label):
                    report['last_scenario']=label
                    for width in WIDTHS:
                        p.set_viewport_size({'width':width,'height':900})
                        state = p.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,h1:!!document.querySelector('h1'),nav:[...document.querySelectorAll('.mobile-nav button')].map(e=>{const r=e.getBoundingClientRect();return {w:r.width,h:r.height,right:r.right,left:r.left}})})""")
                        assert state['h1'] and state['scroll'] <= width+1, (engine,label,width,state)
                        if width <= 768:
                            assert all(n['h']>=44 and n['w']>=44 and n['left']>=-1 and n['right']<=width+1 for n in state['nav']), (label,width,state)
                        report['views'].append({'route':label,'width':width,'scroll':state['scroll']})
                reflow('landing')
                for width in WIDTHS:
                    p.set_viewport_size({'width':width,'height':900})
                    rect=p.locator('[data-action=landing-enter]').bounding_box()
                    assert rect and rect['height']>=44 and rect['y']+rect['height']<=900, (engine,width,rect)
                p.set_viewport_size({'width':1440,'height':900})
                audit('landing')
                capture('landing-desktop')
                p.set_viewport_size({'width':390,'height':844})
                capture('landing-mobile')
                p.set_viewport_size({'width':1440,'height':900})
                p.locator('[data-action=login][data-id=teacher]').click()
                expect(p.locator('.dashboard')).to_be_visible()
                audit('teacher-home')
                p.locator('.skip').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#main')).to_be_focused()
                p.locator('.sidebar-search').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#search')).to_be_focused()
                p.keyboard.press('Escape')
                expect(p.locator('dialog')).to_be_hidden()
                expect(p.locator('.sidebar-search')).to_be_focused()
                for role in ROLES:
                    switch(role)
                    routes=p.locator('.sidebar .nav button').evaluate_all('(xs)=>[...new Set(xs.map(x=>x.dataset.id))]')
                    if role in ('student','parent'):
                        routes.extend(x for x in ('tools','year') if x not in routes)
                        self_duplicate=p.locator('.sidebar [data-id=attendance]').count()
                        assert self_duplicate==0
                    for id in routes:
                        route(id)
                        if id in ('today','people','plan','results','messages','settings','year','tools'):
                            audit(role+'-'+id)
                        if role=='director' and id=='plan':
                            expect(p.locator('#group')).to_have_value('')
                            assert p.locator('.calendar-slot').evaluate_all('(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)')==p.evaluate('S.schedule.length')
                        if role in ('director','secretary') and id=='year':
                            section=p.locator('[data-action=workspace-section][data-id="Zestawienia klasyfikacji"]')
                            if section.count():section.click()
                            reports=p.locator('[data-collection=reports]')
                            if reports.count():
                                rows=reports.locator('[data-workspace-row]')
                                total=rows.count()
                                query=rows.first.get_attribute('data-workspace-row').split()[0]
                                reports.locator('[data-workspace-filter]').fill(query)
                                assert 0<reports.locator('[data-workspace-row]:visible').count()<=total
                                reports.locator('[data-workspace-filter]').fill('zzzz-no-match')
                                expect(reports.locator('.workspace-record-count')).to_have_text('0 / '+str(total))
                                reports.locator('[data-workspace-filter]').fill('')
                        reflow(role+'-'+id)
                        if id in ('tools','year'):
                            p.set_viewport_size({'width':1440,'height':900})
                            sections=p.locator('[data-action=workspace-section]').evaluate_all('(xs)=>xs.map(x=>x.dataset.id)')
                            for i,section in enumerate(sections):
                                p.set_viewport_size({'width':1440,'height':900})
                                p.locator('[data-action=workspace-section]').nth(i).click()
                                expect(p.locator('.selected-workspace>.card')).to_have_count(1)
                                audit(role+'-'+id+'-section-'+str(i))
                                reflow(role+'-'+id+'-section-'+str(i))
                        if id in ('people','results','plan','messages'):
                            p.set_viewport_size({'width':320,'height':844})
                            p.evaluate("document.documentElement.dataset.large='true';document.documentElement.dataset.theme='dark'")
                            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (role,id,'320 large dark')
                            if id=='people':
                                assert p.locator('.records-table tbody tr:not([hidden])').first.evaluate("e=>{const r=e.getBoundingClientRect();return [...e.children].every(c=>{const b=c.getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1})}")
                            if id=='results':
                                assert p.locator('.subject-score').evaluate_all("xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1&&getComputedStyle(e).whiteSpace==='nowrap')")
                            capture(role+'-'+id+'-320-dark-large')
                            p.evaluate("document.documentElement.dataset.large='false';document.documentElement.dataset.theme='light'")
                    if role=='teacher':
                        route('journal')
                        for tab in ('journal','grades','class-attendance','assessments','class-materials','class-roster'):
                            p.set_viewport_size({'width':1440,'height':900})
                            p.locator('[data-action=class-tab][data-id="'+tab+'"]').click()
                            expect(p.locator('.layout')).to_have_attribute('data-page',tab if tab in ('grades','assessments') else 'journal')
                            expect(p.locator('[data-action=class-tab][data-id="'+tab+'"][aria-pressed=true]')).to_be_visible()
                            expect(p.locator('h1')).to_be_visible()
                            if tab=='grades':
                                audit('teacher-grades')
                            if tab=='journal':
                                expect(p.locator('.journal-week')).to_be_visible()
                                audit('teacher-journal')
                            reflow('teacher-'+tab)
                    route('today')
                    if role in ('teacher','student','parent'):
                        p.set_viewport_size({'width':390,'height':844})
                        expected=p.evaluate("""()=>{const r=currentRole(),now=today(),rows=getPlan().filter(l=>l.date===now&&!l.cancelled&&(r!=='teacher'||l.teacher_id===S.me.teacher_id));return rows.length?now:(S.next_school_day_lessons||[]).filter(l=>!l.cancelled&&(r==='teacher'||l.student_ids.includes(person()?.id))).map(l=>l.date).sort()[0]||null}""")
                        started=perf_counter()
                        p.locator('.mobile-nav [data-id=plan]').click();expect(p.locator('.layout')).to_have_attribute('data-page','plan')
                        if expected:assert p.evaluate('weekDate(day)')==expected,(role,expected,p.evaluate('weekDate(day)'))
                        report['journeys'].append({'role':role,'task':'open relevant school day from home','scripted_clicks':1,'elapsed_ms':round((perf_counter()-started)*1000,1),'success':True,'synthetic':True,'expected_date':expected})
                        p.locator('.mobile-nav [data-id=today]').click();expect(p.locator('.dashboard')).to_be_visible()
                    p.set_viewport_size({'width':390,'height':844})
                    capture(role+'-mobile')
                    if role=='student':
                        p.locator('.mobile-nav [data-id=learning]').click()
                        expect(p.locator('h1')).to_have_text('Do zrobienia')
                        p.locator('.mobile-nav [data-id=today]').click()
                        expect(p.locator('.dashboard')).to_be_visible()
                    if role=='parent':
                        expect(p.locator('.mobile-nav [data-id=messages]')).to_be_visible()
                    p.set_viewport_size({'width':320,'height':844})
                    p.evaluate("document.documentElement.dataset.large='true';document.documentElement.dataset.theme='dark'")
                    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), role
                    capture(role+'-320-dark-large')
                    p.evaluate("document.documentElement.dataset.large='false';document.documentElement.dataset.theme='light'")
                    # A newly configured school or empty account must be usable without fixtures.
                    # Keep actual role and person identity; change only the browser projection.
                    p.evaluate("""()=>{window.qaSavedState=S;window.qaSavedPage=page;window.qaSavedClassView=classView;S={...S};for(const k of ['schedule','schedule_history','requirements','grades','grade_columns','lessons','assessments','groups','classifications','materials','school_tasks','learning_progress','notifications','messages','requests','documents','personal_tasks','teaching_assignments','substitutions','absences','next_school_lessons','next_school_day_lessons'])S[k]=[];classView='journal'}""")
                    for id in routes:
                        p.set_viewport_size({'width':320,'height':844})
                        p.evaluate("(id)=>{page=id;render()}",id)
                        expect(p.locator('h1')).to_be_visible()
                        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (engine,role,id,'empty')
                        report['views'].append({'route':role+'-'+id+'-empty','width':320,'scroll':p.evaluate('document.documentElement.scrollWidth')})
                    p.evaluate("S=window.qaSavedState;page=window.qaSavedPage;classView=window.qaSavedClassView;render()")
                switch('teacher')
                route('messages')
                p.locator('[data-action=new-message]').click()
                trigger=p.locator('.sk-field-control:has([name=to]) .sk-trigger')
                trigger.focus()
                p.keyboard.press('Enter')
                expect(p.locator('.sk-pop:visible')).to_be_visible()
                p.keyboard.press('Escape')
                expect(p.locator('.sk-pop:visible')).to_have_count(0)
                expect(trigger).to_be_focused()
                audit('teacher-compose')
                p.keyboard.press('Escape')
                expect(p.locator('dialog')).to_be_hidden()
                if engine=='chromium':
                    # Synthetic render stress uses only the browser projection. It never writes
                    # fake rows into the DB or changes actual school capacity/permissions.
                    switch('director'); route('plan')
                    p.locator('#group').select_option('')
                    p.evaluate("""()=>{const base=S.schedule[0];window.savedSchedule=S.schedule;S.schedule=Array.from({length:960},(_,i)=>({...base,id:'qa-plan-'+i,day:i%5,slot:Math.floor(i/5)%S.times.length,date:weekDate(i%5),group_id:'Grupa '+(i%32),room_id:'Sala '+(i%33),teacher_id:'Nauczyciel '+(i%36)}));render()}""")
                    assert p.locator('.calendar-slot').evaluate_all("(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)")==960
                    report['performance']['calendar_960_ms']=measure(p)
                    p.set_viewport_size({'width':320,'height':844})
                    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    capture('calendar-960-mobile')
                    p.evaluate("S.schedule=window.savedSchedule;render()")
                    switch('secretary'); route('people')
                    p.evaluate("""()=>{const base=S.students[0];window.savedStudents=S.students;S.students=Array.from({length:800},(_,i)=>({...base,id:'qa-pupil-'+i,name:'Uczeń demonstracyjny o długim nazwisku '+i,number:i+1,active:true}));render()}""")
                    assert p.locator('.records-table tbody tr').count()==800
                    report['performance']['roster_800_ms']=measure(p)
                    p.locator('#people-filter').fill('nazwisku 799')
                    expect(p.locator('#people-count')).to_have_text('1 wyników')
                    p.evaluate("S.students=window.savedStudents;render()")
                    switch('teacher'); route('journal')
                    p.locator('[data-action=class-tab][data-id=grades]').click()
                    p.evaluate("""()=>{window.savedGradeProjection=S;S={...S};const q=S.teaching_assignments.find(x=>x.group_id===group&&x.subject_id===subject),base=S.students[0],students=Array.from({length:30},(_,i)=>({...base,id:'qa-grade-pupil-'+i,name:'Uczeń demonstracyjny '+i,number:i+1,class_id:group}));S.students=students;S.teaching_assignments=[{...q,student_ids:students.map(x=>x.id)}];S.grade_columns=Array.from({length:20},(_,i)=>({id:'qa-column-'+i,title:'Kolumna '+(i+1),weight:1,kind:'numeric',group_id:group,subject_id:subject,version:1,teacher_id:S.me.teacher_id}));S.grades=students.flatMap((st,i)=>S.grade_columns.map((c,j)=>({id:'qa-grade-'+i+'-'+j,student_id:st.id,column_id:c.id,group_id:group,subject_id:subject,title:c.title,weight:1,kind:'numeric',value:4,date:today(),published:true,version:1})));gradeFilter='';render()}""")
                    assert p.locator('.grade-matrix tbody tr').count()==30
                    assert p.locator('.grade-matrix tbody [data-action=edit-grade]').count()==600
                    report['performance']['gradebook_30x20_ms']=measure(p)
                    capture('gradebook-30x20-desktop')
                    p.evaluate('S=window.savedGradeProjection;render()')
                    route('messages')
                    p.evaluate("""()=>{window.savedMessages=S.messages;const base=S.messages[0];S.messages=Array.from({length:1000},(_,i)=>({...base,id:'qa-msg-'+i,thread_id:'qa-thread-'+i,to:[S.me.id],from:S.contacts[0].id,title:'Rozmowa demonstracyjna '+i,body:'Treść testowa '+i,read_by:[],date:today()}));messageTab='inbox';messageSelected=null;viewFilters.messages='';render()}""")
                    assert p.locator('.inbox-row').count()==1000
                    report['performance']['inbox_1000_ms']=measure(p)
                    p.locator('#message-filter').fill('Rozmowa demonstracyjna 999')
                    expect(p.locator('.inbox-row:visible')).to_have_count(1)
                    p.evaluate('S.messages=window.savedMessages;render()')
                assert not report['errors'], report['errors']
                failures=[{'view':r['view'],'rule':v['id'],'nodes':v['nodes']} for r in report['accessibility'] for v in r['violations'] if v['id'] in GATE_RULES]
                report['accessibility_gate_failures']=failures
                assert not failures, json.dumps(failures, ensure_ascii=False)
                browser.close()
        except Exception as exc:
            report['failure']=str(exc)
            raise
        finally:
            app.shutdown();app.server_close();thread.join()
            (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

def measure(p):
    # Force layout; keep cold cost separate. Limits are coarse CI regression guards, not user timings.
    samples=p.evaluate("""()=>Array.from({length:5},()=>{const t=performance.now();render();document.querySelector('#main').getBoundingClientRect();return performance.now()-t})""")
    assert max(samples)<3000, samples
    return {'samples_ms':samples,'median_ms':median(samples),'max_ms':max(samples)}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine',choices=('chromium','firefox','webkit'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--axe',type=Path)
    args=parser.parse_args()
    result=run(args.engine,args.output,args.axe)
    print(json.dumps({'engine':args.engine,'viewport_checks':len(result['views']),'performance':result['performance']},ensure_ascii=False))
))
                        expect(p.locator('.sidebar [data-id=journal]')).to_have_attribute('aria-current','page')
                        expect(p.locator('.class-workspace')).to_be_visible()
                    expect(p.locator('h1')).to_be_visible()
                def reflow(label):
                    report['last_scenario']=label
                    for width in WIDTHS:
                        p.set_viewport_size({'width':width,'height':900})
                        state = p.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,h1:!!document.querySelector('h1'),nav:[...document.querySelectorAll('.mobile-nav button')].map(e=>{const r=e.getBoundingClientRect();return {w:r.width,h:r.height,right:r.right,left:r.left}})})""")
                        assert state['h1'] and state['scroll'] <= width+1, (engine,label,width,state)
                        if width <= 768:
                            assert all(n['h']>=44 and n['w']>=44 and n['left']>=-1 and n['right']<=width+1 for n in state['nav']), (label,width,state)
                        report['views'].append({'route':label,'width':width,'scroll':state['scroll']})
                reflow('landing')
                for width in WIDTHS:
                    p.set_viewport_size({'width':width,'height':900})
                    rect=p.locator('[data-action=landing-enter]').bounding_box()
                    assert rect and rect['height']>=44 and rect['y']+rect['height']<=900, (engine,width,rect)
                p.set_viewport_size({'width':1440,'height':900})
                audit('landing')
                capture('landing-desktop')
                p.set_viewport_size({'width':390,'height':844})
                capture('landing-mobile')
                p.set_viewport_size({'width':1440,'height':900})
                p.locator('[data-action=login][data-id=teacher]').click()
                expect(p.locator('.dashboard')).to_be_visible()
                audit('teacher-home')
                p.locator('.skip').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#main')).to_be_focused()
                p.locator('.sidebar-search').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#search')).to_be_focused()
                p.keyboard.press('Escape')
                expect(p.locator('dialog')).to_be_hidden()
                expect(p.locator('.sidebar-search')).to_be_focused()
                for role in ROLES:
                    switch(role)
                    routes=p.locator('.sidebar .nav button').evaluate_all('(xs)=>[...new Set(xs.map(x=>x.dataset.id))]')
                    if role in ('student','parent'):
                        routes.extend(x for x in ('tools','year') if x not in routes)
                        self_duplicate=p.locator('.sidebar [data-id=attendance]').count()
                        assert self_duplicate==0
                    for id in routes:
                        route(id)
                        if id in ('today','people','plan','results','messages','settings','year','tools'):
                            audit(role+'-'+id)
                        if role=='director' and id=='plan':
                            expect(p.locator('#group')).to_have_value('')
                            assert p.locator('.calendar-slot').evaluate_all('(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)')==p.evaluate('S.schedule.length')
                        if role in ('director','secretary') and id=='year':
                            section=p.locator('[data-action=workspace-section][data-id="Zestawienia klasyfikacji"]')
                            if section.count():section.click()
                            reports=p.locator('[data-collection=reports]')
                            if reports.count():
                                rows=reports.locator('[data-workspace-row]')
                                total=rows.count()
                                query=rows.first.get_attribute('data-workspace-row').split()[0]
                                reports.locator('[data-workspace-filter]').fill(query)
                                assert 0<reports.locator('[data-workspace-row]:visible').count()<=total
                                reports.locator('[data-workspace-filter]').fill('zzzz-no-match')
                                expect(reports.locator('.workspace-record-count')).to_have_text('0 / '+str(total))
                                reports.locator('[data-workspace-filter]').fill('')
                        reflow(role+'-'+id)
                        if id in ('tools','year'):
                            p.set_viewport_size({'width':1440,'height':900})
                            sections=p.locator('[data-action=workspace-section]').evaluate_all('(xs)=>xs.map(x=>x.dataset.id)')
                            for i,section in enumerate(sections):
                                p.set_viewport_size({'width':1440,'height':900})
                                p.locator('[data-action=workspace-section]').nth(i).click()
                                expect(p.locator('.selected-workspace>.card')).to_have_count(1)
                                audit(role+'-'+id+'-section-'+str(i))
                                reflow(role+'-'+id+'-section-'+str(i))
                        if id in ('people','results','plan','messages'):
                            p.set_viewport_size({'width':320,'height':844})
                            p.evaluate("document.documentElement.dataset.large='true';document.documentElement.dataset.theme='dark'")
                            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (role,id,'320 large dark')
                            if id=='people':
                                assert p.locator('.records-table tbody tr:not([hidden])').first.evaluate("e=>{const r=e.getBoundingClientRect();return [...e.children].every(c=>{const b=c.getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1})}")
                            if id=='results':
                                assert p.locator('.subject-score').evaluate_all("xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1&&getComputedStyle(e).whiteSpace==='nowrap')")
                            capture(role+'-'+id+'-320-dark-large')
                            p.evaluate("document.documentElement.dataset.large='false';document.documentElement.dataset.theme='light'")
                    if role=='teacher':
                        route('journal')
                        for tab in ('journal','grades','class-attendance','assessments','class-materials','class-roster'):
                            p.set_viewport_size({'width':1440,'height':900})
                            p.locator('[data-action=class-tab][data-id="'+tab+'"]').click()
                            expect(p.locator('h1')).to_be_visible()
                            if tab=='grades':
                                audit('teacher-grades')
                            if tab=='journal':
                                expect(p.locator('.journal-week')).to_be_visible()
                                audit('teacher-journal')
                            reflow('teacher-'+tab)
                    route('today')
                    if role in ('teacher','student','parent'):
                        p.set_viewport_size({'width':390,'height':844})
                        expected=p.evaluate("""()=>{const r=currentRole(),now=today(),rows=getPlan().filter(l=>l.date===now&&!l.cancelled&&(r!=='teacher'||l.teacher_id===S.me.teacher_id));return rows.length?now:(S.next_school_day_lessons||[]).filter(l=>!l.cancelled&&(r==='teacher'||l.student_ids.includes(person()?.id))).map(l=>l.date).sort()[0]||null}""")
                        started=perf_counter()
                        p.locator('.mobile-nav [data-id=plan]').click();expect(p.locator('.layout')).to_have_attribute('data-page','plan')
                        if expected:assert p.evaluate('weekDate(day)')==expected,(role,expected,p.evaluate('weekDate(day)'))
                        report['journeys'].append({'role':role,'task':'open relevant school day from home','scripted_clicks':1,'elapsed_ms':round((perf_counter()-started)*1000,1),'success':True,'synthetic':True,'expected_date':expected})
                        p.locator('.mobile-nav [data-id=today]').click();expect(p.locator('.dashboard')).to_be_visible()
                    p.set_viewport_size({'width':390,'height':844})
                    capture(role+'-mobile')
                    if role=='student':
                        p.locator('.mobile-nav [data-id=learning]').click()
                        expect(p.locator('h1')).to_have_text('Do zrobienia')
                        p.locator('.mobile-nav [data-id=today]').click()
                        expect(p.locator('.dashboard')).to_be_visible()
                    if role=='parent':
                        expect(p.locator('.mobile-nav [data-id=messages]')).to_be_visible()
                    p.set_viewport_size({'width':320,'height':844})
                    p.evaluate("document.documentElement.dataset.large='true';document.documentElement.dataset.theme='dark'")
                    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), role
                    capture(role+'-320-dark-large')
                    p.evaluate("document.documentElement.dataset.large='false';document.documentElement.dataset.theme='light'")
                    # A newly configured school or empty account must be usable without fixtures.
                    # Keep actual role and person identity; change only the browser projection.
                    p.evaluate("""()=>{window.qaSavedState=S;window.qaSavedPage=page;window.qaSavedClassView=classView;S={...S};for(const k of ['schedule','schedule_history','requirements','grades','grade_columns','lessons','assessments','groups','classifications','materials','school_tasks','learning_progress','notifications','messages','requests','documents','personal_tasks','teaching_assignments','substitutions','absences','next_school_lessons','next_school_day_lessons'])S[k]=[];classView='journal'}""")
                    for id in routes:
                        p.set_viewport_size({'width':320,'height':844})
                        p.evaluate("(id)=>{page=id;render()}",id)
                        expect(p.locator('h1')).to_be_visible()
                        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (engine,role,id,'empty')
                        report['views'].append({'route':role+'-'+id+'-empty','width':320,'scroll':p.evaluate('document.documentElement.scrollWidth')})
                    p.evaluate("S=window.qaSavedState;page=window.qaSavedPage;classView=window.qaSavedClassView;render()")
                switch('teacher')
                route('messages')
                p.locator('[data-action=new-message]').click()
                trigger=p.locator('.sk-field-control:has([name=to]) .sk-trigger')
                trigger.focus()
                p.keyboard.press('Enter')
                expect(p.locator('.sk-pop:visible')).to_be_visible()
                p.keyboard.press('Escape')
                expect(p.locator('.sk-pop:visible')).to_have_count(0)
                expect(trigger).to_be_focused()
                audit('teacher-compose')
                p.keyboard.press('Escape')
                expect(p.locator('dialog')).to_be_hidden()
                if engine=='chromium':
                    # Synthetic render stress uses only the browser projection. It never writes
                    # fake rows into the DB or changes actual school capacity/permissions.
                    switch('director'); route('plan')
                    p.locator('#group').select_option('')
                    p.evaluate("""()=>{const base=S.schedule[0];window.savedSchedule=S.schedule;S.schedule=Array.from({length:960},(_,i)=>({...base,id:'qa-plan-'+i,day:i%5,slot:Math.floor(i/5)%S.times.length,date:weekDate(i%5),group_id:'Grupa '+(i%32),room_id:'Sala '+(i%33),teacher_id:'Nauczyciel '+(i%36)}));render()}""")
                    assert p.locator('.calendar-slot').evaluate_all("(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)")==960
                    report['performance']['calendar_960_ms']=measure(p)
                    p.set_viewport_size({'width':320,'height':844})
                    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    capture('calendar-960-mobile')
                    p.evaluate("S.schedule=window.savedSchedule;render()")
                    switch('secretary'); route('people')
                    p.evaluate("""()=>{const base=S.students[0];window.savedStudents=S.students;S.students=Array.from({length:800},(_,i)=>({...base,id:'qa-pupil-'+i,name:'Uczeń demonstracyjny o długim nazwisku '+i,number:i+1,active:true}));render()}""")
                    assert p.locator('.records-table tbody tr').count()==800
                    report['performance']['roster_800_ms']=measure(p)
                    p.locator('#people-filter').fill('nazwisku 799')
                    expect(p.locator('#people-count')).to_have_text('1 wyników')
                    p.evaluate("S.students=window.savedStudents;render()")
                    switch('teacher'); route('journal')
                    p.locator('[data-action=class-tab][data-id=grades]').click()
                    p.evaluate("""()=>{window.savedGradeProjection=S;S={...S};const q=S.teaching_assignments.find(x=>x.group_id===group&&x.subject_id===subject),base=S.students[0],students=Array.from({length:30},(_,i)=>({...base,id:'qa-grade-pupil-'+i,name:'Uczeń demonstracyjny '+i,number:i+1,class_id:group}));S.students=students;S.teaching_assignments=[{...q,student_ids:students.map(x=>x.id)}];S.grade_columns=Array.from({length:20},(_,i)=>({id:'qa-column-'+i,title:'Kolumna '+(i+1),weight:1,kind:'numeric',group_id:group,subject_id:subject,version:1,teacher_id:S.me.teacher_id}));S.grades=students.flatMap((st,i)=>S.grade_columns.map((c,j)=>({id:'qa-grade-'+i+'-'+j,student_id:st.id,column_id:c.id,group_id:group,subject_id:subject,title:c.title,weight:1,kind:'numeric',value:4,date:today(),published:true,version:1})));gradeFilter='';render()}""")
                    assert p.locator('.grade-matrix tbody tr').count()==30
                    assert p.locator('.grade-matrix tbody [data-action=edit-grade]').count()==600
                    report['performance']['gradebook_30x20_ms']=measure(p)
                    capture('gradebook-30x20-desktop')
                    p.evaluate('S=window.savedGradeProjection;render()')
                    route('messages')
                    p.evaluate("""()=>{window.savedMessages=S.messages;const base=S.messages[0];S.messages=Array.from({length:1000},(_,i)=>({...base,id:'qa-msg-'+i,thread_id:'qa-thread-'+i,to:[S.me.id],from:S.contacts[0].id,title:'Rozmowa demonstracyjna '+i,body:'Treść testowa '+i,read_by:[],date:today()}));messageTab='inbox';messageSelected=null;viewFilters.messages='';render()}""")
                    assert p.locator('.inbox-row').count()==1000
                    report['performance']['inbox_1000_ms']=measure(p)
                    p.locator('#message-filter').fill('Rozmowa demonstracyjna 999')
                    expect(p.locator('.inbox-row:visible')).to_have_count(1)
                    p.evaluate('S.messages=window.savedMessages;render()')
                assert not report['errors'], report['errors']
                failures=[{'view':r['view'],'rule':v['id'],'nodes':v['nodes']} for r in report['accessibility'] for v in r['violations'] if v['id'] in GATE_RULES]
                report['accessibility_gate_failures']=failures
                assert not failures, json.dumps(failures, ensure_ascii=False)
                browser.close()
        except Exception as exc:
            report['failure']=str(exc)
            raise
        finally:
            app.shutdown();app.server_close();thread.join()
            (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

def measure(p):
    # Force layout; keep cold cost separate. Limits are coarse CI regression guards, not user timings.
    samples=p.evaluate("""()=>Array.from({length:5},()=>{const t=performance.now();render();document.querySelector('#main').getBoundingClientRect();return performance.now()-t})""")
    assert max(samples)<3000, samples
    return {'samples_ms':samples,'median_ms':median(samples),'max_ms':max(samples)}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine',choices=('chromium','firefox','webkit'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--axe',type=Path)
    args=parser.parse_args()
    result=run(args.engine,args.output,args.axe)
    print(json.dumps({'engine':args.engine,'viewport_checks':len(result['views']),'performance':result['performance']},ensure_ascii=False))
