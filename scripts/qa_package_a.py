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

WIDTHS = (320, 360, 390, 430, 768, 900, 1024, 1440, 1920)
ROLES = ('teacher', 'student', 'parent', 'director', 'secretary', 'admin')
GATE_RULES = {'button-name', 'document-title', 'html-has-lang', 'label',
              'aria-valid-attr', 'aria-valid-attr-value', 'duplicate-id-aria',
              'aria-hidden-focus', 'select-name', 'input-button-name', 'aria-prohibited-attr', 'color-contrast'}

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
                assert p.evaluate("""()=>{const b=document.querySelector('[data-action=landing-enter]'),s=getComputedStyle(b);return !!b&&b.classList.contains('bui-button')&&b.classList.contains('bg-button-primary')&&s.getPropertyValue('--color-background-full').trim()!==''&&s.backgroundImage.includes('linear-gradient')&&[...document.styleSheets].some(s=>s.href?.endsWith('/boardui.css')&&s.cssRules.length>0)&&![...document.styleSheets].some(s=>s.href?.endsWith('/heroui.css'))}"""), 'BoardUI tokens, native button recipe or single-theme contract missing'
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
                        expect(p.locator('.layout')).to_have_attribute('data-page',re.compile(r'^(journal|grades|assessments)$'))
                        expect(p.locator('.sidebar [data-id=journal]')).to_have_attribute('aria-current','page')
                        expect(p.locator('.class-workspace')).to_be_visible()
                    expect(p.locator('h1')).to_be_visible()
                def choose_context(control,value):
                    field=p.locator('.sk-field-control:has(#'+control+')')
                    trigger=field.locator('.sk-trigger')
                    expect(trigger).to_be_visible()
                    label=field.locator('#'+control+' option').evaluate_all('(xs,v)=>xs.find(o=>o.value===v).textContent',value)
                    trigger.click()
                    if field.locator('[data-boardui-react-root=Select]').count():
                        menu=p.locator('.bui-field-popover')
                        expect(menu).to_be_visible()
                        menu.get_by_role('option',name=label,exact=True).click()
                    else:
                        field.locator('[data-sk-value="'+value+'"]').click()
                    expect(p.locator('#'+control)).to_have_value(value)
                shell_geometry={}
                def reflow(label):
                    report['last_scenario']=label
                    for width in WIDTHS:
                        p.set_viewport_size({'width':width,'height':900})
                        state = p.evaluate("""()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,h1:!!document.querySelector('h1'),nav:[...document.querySelectorAll('.mobile-nav button')].map(e=>{const r=e.getBoundingClientRect();return {w:r.width,h:r.height,right:r.right,left:r.left}})})""")
                        assert state['h1'] and state['scroll'] <= width+1, (engine,label,width,state)
                        if width <= 768:
                            assert all(n['h']>=44 and n['w']>=44 and n['left']>=-1 and n['right']<=width+1 for n in state['nav']), (label,width,state)
                            overflowing=p.locator('.mobile-nav button').evaluate_all("""buttons=>buttons.flatMap(b=>{const bounds=b.getBoundingClientRect();return [...b.querySelectorAll('.nav-long,.nav-short')].filter(s=>getComputedStyle(s).display!=='none').flatMap(s=>{const range=document.createRange();range.selectNodeContents(s);return [...range.getClientRects()].some(r=>r.left<bounds.left-1||r.right>bounds.right+1)?[s.textContent]:[]})})""")
                            assert not overflowing, (engine,label,width,'navigation text overflow',overflowing)
                        # Catch cross-library flex-basis explosions and clipped labels that horizontal reflow misses.
                        bad_fields=p.locator('.card>.choice-shell,.card>.field').evaluate_all("""xs=>xs.filter(e=>e.getClientRects().length&&e.querySelector('.sk-trigger')).flatMap(e=>{const r=e.getBoundingClientRect(),b=e.querySelector('.sk-trigger').getBoundingClientRect();return b.top-r.top>90?[{label:e.innerText.slice(0,80),gap:b.top-r.top}]:[]})""")
                        assert not bad_fields,(engine,label,width,'field layout',bad_fields)
                        frame=p.evaluate("""()=>{const m=document.querySelector('#main'),t=document.querySelector('.topbar');if(!m||!t)return null;const r=m.getBoundingClientRect(),s=getComputedStyle(m),b=t.getBoundingClientRect();return [r.left+parseFloat(s.paddingLeft),r.right-parseFloat(s.paddingRight),b.height]}""")
                        if frame:
                            key=(p.locator('.layout').get_attribute('data-role'),width)
                            old=shell_geometry.setdefault(key,frame)
                            assert all(abs(a-b)<=2 for a,b in zip(old,frame)),(engine,label,width,'shell shifts',old,frame)
                        report['views'].append({'route':label,'width':width,'scroll':state['scroll']})
                def field_geometry(label):
                    collisions=p.evaluate("""()=>{const root=document.querySelector('#modal[open] .modalbody');if(!root)return [];const rows=[...root.querySelectorAll('.field')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('[hidden]')&&!e.querySelector('.field'));const items=rows.map(e=>({label:e.textContent.trim().slice(0,55),r:e.getBoundingClientRect()})).filter(x=>x.r.width>0&&x.r.height>0);const out=[];for(let i=0;i<items.length;i++)for(let j=i+1;j<items.length;j++){const a=items[i],b=items[j];if(Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left)>2&&Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top)>2)out.push([a.label,b.label]);}return out}""")
                    assert not collisions,(engine,label,'overlapping fields',collisions)
                def dialog_geometry(label,kind):
                    for width,height in ((1440,900),(1024,768),(900,844),(390,844),(320,640)):
                        p.set_viewport_size({'width':width,'height':height})
                        expect(p.locator('#modal')).to_be_visible()
                        rect=p.locator('#modal').bounding_box()
                        vx,vy,vw,vh=p.evaluate("""()=>{const probe=document.createElement('div');probe.style.cssText='position:fixed;inset:0;visibility:hidden;pointer-events:none;margin:0;padding:0;border:0;';document.body.append(probe);const r=probe.getBoundingClientRect();const result=[r.left,r.top,r.width,r.height];probe.remove();return result}""")
                        assert rect and rect['width']>0 and rect['height']>0,(label,width,rect)
                        assert rect['x']>=vx-2 and rect['y']>=vy-2 and rect['x']+rect['width']<=vx+vw+2 and rect['y']+rect['height']<=vy+vh+2,(engine,label,width,rect)
                        if kind=='center':
                            assert abs(rect['x']+rect['width']/2-(vx+vw/2))<=2 and abs(rect['y']+rect['height']/2-(vy+vh/2))<=2,(engine,label,width,'not centered',rect)
                        elif kind=='drawer':
                            if width>900: assert abs(rect['x']+rect['width']-(vx+vw))<=2 and abs(rect['y']-vy)<=2,(engine,label,width,'drawer',rect,(vx,vy,vw,vh))
                            else: assert abs(rect['x']-vx)<=2 and abs(rect['y']+rect['height']-(vy+vh))<=2,(label,width,'bottom sheet',rect)
                        elif kind=='search':
                            assert abs(rect['x']+rect['width']/2-(vx+vw/2))<=2,(engine,label,width,'search',rect,(vx,vy,vw,vh))
                        field_geometry(label+'-'+str(width))
                        capture(label+'-'+str(width))
                    p.set_viewport_size({'width':1440,'height':900})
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
                capture('teacher-home-desktop')
                p.locator('.skip').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#main')).to_be_focused()
                p.locator('.sidebar-search').focus()
                p.keyboard.press('Enter')
                expect(p.locator('#search')).to_be_focused()
                dialog_geometry('search-palette','search')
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
                        if id in ('today','people','plan','results','messages','announcements','settings','year','tools'):
                            audit(role+'-'+id)
                        if id in ('today','people','plan','results','messages','announcements'):
                            capture(role+'-'+id+'-desktop')
                        if id=='announcements':
                            assert p.locator('.announcement-card').count()>0,(role,'empty public preview feed')
                            assert p.locator('[data-action=publish-announcement]').count()==int(role=='director'),(role,'announcement permission')
                        if id=='messages':
                            assert p.locator('[data-action=msg-tab][data-id=announcements]').count()==0
                            assert p.locator('.message-open').evaluate_all("xs=>xs.every(e=>S.messages.find(m=>m.id===e.dataset.id)?.kind!=='announcement')")
                        if role=='director' and id=='plan':
                            expect(p.locator('#group')).to_have_value('')
                            assert p.locator('.calendar-slot').evaluate_all('(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)')==p.evaluate('S.schedule.length')
                            # Actual user interactions must preserve the other independent selectors.
                            values=[]
                            for control in ('group','calendar-teacher','calendar-room'):
                                field=p.locator('.sk-field-control:has(#'+control+')')
                                value=field.locator('select option:not([value=""])').first.get_attribute('value')
                                choose_context(control,value)
                                values.append((control,value))
                                for key,expected in values:
                                    expect(p.locator('#'+key)).to_have_value(expected)
                                    expect(p.locator('.sk-field-control:has(#'+key+') .sk-trigger')).to_contain_text(p.locator('#'+key+' option:checked').inner_text())
                            for control,_ in reversed(values):
                                field=p.locator('.sk-field-control:has(#'+control+')')
                                choose_context(control,'')
                                expect(p.locator('#'+control)).to_have_value('')
                            assert p.locator('.calendar-slot').evaluate_all('(xs)=>xs.reduce((n,x)=>n+Number(x.dataset.count),0)')==p.evaluate('S.schedule.length')
                            # Short context selects must be actual upstream components; long lists keep search.
                            for key in ('group','calendar-teacher','calendar-room'):
                                native=p.locator('#'+key)
                                count=native.locator('option').count()
                                field=p.locator('.sk-field-control:has(#'+key+')')
                                if 0<count<=8:
                                    trigger=field.locator('[data-boardui-react-root=Select] .bui-field-trigger')
                                    expect(trigger).to_be_visible()
                                    for width,height in ((1440,900),(390,844),(320,640)):
                                        p.set_viewport_size({'width':width,'height':height})
                                        trigger.click()
                                        menu=p.locator('.bui-field-popover')
                                        expect(menu).to_be_visible()
                                        assert menu.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1}"),(engine,key,width,'BoardUI filter popover clipped')
                                        p.keyboard.press('Escape')
                                        expect(menu).to_be_hidden()
                                    p.set_viewport_size({'width':1440,'height':900})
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
                # Audit a real editable lesson and each of its tabs, not only top-level routes.
                switch('teacher')
                route('journal')
                p.locator('[data-action=class-tab][data-id=journal]').click()
                expect(p.locator('.journal-week')).to_be_visible()
                p.wait_for_function('()=>!busy')
                editable=p.locator('main [data-action=lesson-detail][data-editable=true]')
                if editable.count():
                    editable.first.click()
                else:
                    route('plan')
                    p.wait_for_function('()=>!busy')
                    week=p.evaluate('S.week')
                    p.locator('[data-action=week-prev]').click()
                    p.wait_for_function('(week)=>S.week!==week&&!busy',arg=week)
                    p.locator('.schedule-desktop [data-action=lesson-detail]').first.click()
                expect(p.locator('#lesson-host #modal.inline-workspace')).to_be_visible()
                expect(p.locator('.lesson-attendance-panel')).to_be_visible()
                lesson_geometry={}
                for tab in ('lesson-detail','lesson-grades','lesson-materials','lesson-assessment'):
                    p.set_viewport_size({'width':1440,'height':900})
                    if tab!='lesson-detail':p.locator('.lesson-tabs [data-action="'+tab+'"]').click()
                    expect(p.locator('.lesson-tabs [data-action="'+tab+'"]')).to_have_attribute('aria-current','page')
                    expect(p.locator('.lesson-identity')).to_be_visible()
                    if tab=='lesson-grades':
                        expect(p.locator('.lesson-grade-panel')).to_be_visible()
                        assert p.locator('.lesson-grade-row').count()==p.evaluate('ownedLesson(lessonRoute.id).student_ids.length')
                    for width,height in ((1440,900),(900,844),(390,844),(320,640)):
                        p.set_viewport_size({'width':width,'height':height})
                        bounds=p.locator('#lesson-host #modal').bounding_box()
                        assert bounds and bounds['x']>=-1 and bounds['x']+bounds['width']<=width+1,(engine,tab,width,bounds)
                        assert p.locator('#lesson-host #modal').evaluate("e=>e.scrollWidth<=e.clientWidth+1"),(engine,tab,width,'lesson horizontal overflow')
                        assert p.locator('.lesson-tabs button').evaluate_all("xs=>xs.every(e=>{const r=e.getBoundingClientRect();return r.width>=44&&r.height>=44})"),(engine,tab,width,'lesson tabs')
                        if tab=='lesson-detail':
                            rails=p.evaluate("""()=>{const r=document.querySelector('.lesson-chrome .lesson-identity').getBoundingClientRect(),b=document.querySelector('.lesson-topic-panel').getBoundingClientRect();return [Math.abs(r.left-b.left),Math.abs(r.right-b.right)]}""")
                            assert max(rails)<=2,(engine,width,'lesson content rail',rails)
                            assert p.locator('.attendance-controls .status-btn').evaluate_all("xs=>xs.every(e=>{const r=e.getBoundingClientRect();return r.width>=44&&r.height>=44})"),(engine,width,'attendance targets')
                        frame=p.evaluate("""()=>['#modal','#modal .modalhead','.lesson-chrome .lesson-identity','.lesson-chrome .lesson-tabs'].map(q=>{const r=document.querySelector(q).getBoundingClientRect();return [r.x,r.y,r.width,r.height]})""")
                        old=lesson_geometry.setdefault(width,frame)
                        assert all(abs(a-b)<=2 for x,y in zip(old,frame) for a,b in zip(x,y)),(engine,tab,width,'lesson chrome shifts',old,frame)
                        field_geometry(tab+'-'+str(width))
                        capture(tab+'-workspace-'+str(width))
                        if width==320:
                            p.evaluate("document.documentElement.dataset.large='true';document.documentElement.dataset.theme='dark'")
                            field_geometry(tab+'-workspace-320-dark-large')
                            capture(tab+'-workspace-320-dark-large')
                            p.evaluate("document.documentElement.dataset.large='false';document.documentElement.dataset.theme='light'")
                    p.set_viewport_size({'width':1440,'height':900})
                    audit(tab+'-workspace')
                p.locator('#modal .modalhead [data-action=close]').click()
                expect(p.locator('#lesson-host')).to_be_hidden()
                route('plan')
                expect(p.locator('[data-boardui-react-root=Select] .bui-role-trigger')).to_be_visible()
                assert p.evaluate("!!globalThis.SkedioBoardUIReact?.source && !!globalThis.SkedioBoardUIRecipes?.buttons")
                assert p.locator('[data-boardui-rendered=Button]').count()>0
                assert p.evaluate("!!globalThis.SkedioBoardUIRecipes?.fields?.input && !!globalThis.SkedioBoardUIRecipes?.fields?.textarea")
                p.locator('.role-field .sk-trigger').click()
                expect(p.locator('.bui-role-popover')).to_be_visible()
                assert p.locator('.bui-role-popover').evaluate("""e=>{const r=e.getBoundingClientRect(),target=document.elementFromPoint(r.left+r.width/2,r.top+Math.min(r.height/2,24));return e.contains(target)}"""),(engine,'role menu occluded')
                p.keyboard.press('Escape')
                expect(p.locator('.bui-role-popover')).to_be_hidden()
                # Real React Aria selection must switch the actual app actor, not just its label.
                p.locator('.role-field .sk-trigger').click()
                p.locator('.bui-role-popover [role=option]').filter(has_text='Uczeń').first.click()
                expect(p.locator('.layout')).to_have_attribute('data-role','student')
                expect(p.locator('#role')).to_have_value('student')
                switch('teacher')
                route('settings')
                p.locator('[data-action=settings-view][data-id=preferences]').click()
                expect(p.locator('#prefs')).to_be_visible()
                theme=p.locator('.sk-segments:has(select[name=theme]) [data-boardui-react-root=SegmentedControl]')
                expect(theme).to_be_visible()
                theme.locator('button[data-value=dark]').click()
                expect(p.locator('select[name=theme]')).to_have_value('dark')
                expect(theme.get_by_role('radio',name='Ciemny')).to_have_attribute('aria-checked','true')
                theme.locator('button[data-value=light]').click()
                expect(p.locator('select[name=theme]')).to_have_value('light')
                expect(theme.get_by_role('radio',name='Jasny')).to_have_attribute('aria-checked','true')
                expect(theme.get_by_role('radio',name='Ciemny')).to_have_attribute('aria-checked','false')
                expect(p.locator('#prefs .bui-checkbox').first).to_be_visible()
                assert p.locator('#prefs').evaluate("f=>new FormData(f).getAll('theme').length===1"), 'duplicate theme form control'
                route('messages')
                p.locator('[data-action=new-message]').click()
                dialog_geometry('compose-message','drawer')
                assert p.locator('.sk-field-control:has([name=to]) .sk-trigger').get_attribute('aria-invalid')!='true'
                expect(p.locator('.file-picker')).to_be_visible()
                expect(p.locator('#modal textarea[data-boardui-recipe=Textarea]').first).to_be_visible()
                expect(p.locator('#modal input[data-boardui-recipe=Input]').first).to_be_visible()
                p.locator('.file-picker input').set_input_files({'name':'test.txt','mimeType':'text/plain','buffer':b'Fikcyjny zalacznik'})
                expect(p.locator('.file-selection')).to_have_text('test.txt')
                p.locator('.file-picker input').set_input_files([])
                expect(p.locator('.file-selection')).to_have_text('Nie wybrano plików')
                trigger=p.locator('.sk-field-control:has([name=to]) .sk-trigger')
                trigger.focus()
                p.keyboard.press('Enter')
                expect(p.locator('.sk-pop:visible')).to_be_visible()
                for width,height in ((1440,900),(390,844),(320,640)):
                    p.set_viewport_size({'width':width,'height':height})
                    p.evaluate("()=>positionFieldMenu(document.querySelector('.sk-trigger[aria-expanded=true]').closest('.sk-field-control'))")
                    bounds=p.locator('.sk-pop:visible').bounding_box()
                    anchor=trigger.bounding_box()
                    vw,vh=p.evaluate('()=>[document.documentElement.clientWidth,document.documentElement.clientHeight]')
                    assert bounds and anchor and bounds['x']>=-1 and bounds['y']>=-1 and bounds['x']+bounds['width']<=vw+1 and bounds['y']+bounds['height']<=vh+1,(engine,'popover bounds',width,bounds)
                    assert abs(bounds['x']-anchor['x'])<=max(12,bounds['width']-anchor['width']+12),(engine,'popover anchor',width,bounds,anchor)
                    capture('recipient-popover-'+str(width))
                p.set_viewport_size({'width':1440,'height':900})
                p.keyboard.press('Escape')
                expect(p.locator('.sk-pop:visible')).to_have_count(0)
                expect(trigger).to_be_focused()
                audit('teacher-compose')
                p.keyboard.press('Escape')
                expect(p.locator('dialog')).to_be_hidden()
                # A non-drawer native dialog must center independently of the original browser stylesheet.
                p.evaluate("()=>dialog('Test położenia', '<p>Treść testowa</p>', null)")
                dialog_geometry('centered-dialog','center')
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
                    p.evaluate("""()=>{window.savedMessages=S.messages;const base=S.messages.find(m=>m.kind!=='announcement')||{};S.messages=Array.from({length:1000},(_,i)=>({...base,kind:'message',schoolwide:false,id:'qa-msg-'+i,thread_id:'qa-thread-'+i,to:[S.me.id],from:S.contacts[0].id,title:'Rozmowa demonstracyjna '+i,body:'Treść testowa '+i,read_by:[],date:today()}));messageTab='inbox';messageSelected=null;viewFilters.messages='';render()}""")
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
