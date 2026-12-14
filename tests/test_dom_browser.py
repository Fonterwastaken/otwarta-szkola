"""Chromium DOM/UI harness: real page layout and clicks, HTTP through a test binding.
No native network navigation, cookies, CSP, or service worker verification; full
browser test remains separate and mandatory. This uses synthetic local data only.
"""
import os,sys,unittest,tempfile,threading,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import App
from test_v06 import Client
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(os.environ.get('SKEDIO_DOM_TEST')=='1','Set SKEDIO_DOM_TEST=1 for DOM harness')
class DOMBrowser(unittest.TestCase):
    def test_full_ui(self):
        from playwright.sync_api import sync_playwright
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'),public_demo=True);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox']);client=Client(server);errors=[]
                    def mount(width=1440):
                        p=browser.new_page(viewport={'width':width,'height':900});p.set_default_timeout(10000);p.on('pageerror',lambda e:errors.append(str(e)));p.expose_binding('testAPI',lambda source,path,body:dict(zip(('status','body'),client.request(path,json.loads(body) if body else None))));p.set_content('<html lang="pl"><body><div id="app"></div><dialog id="modal"></dialog><div id="toast"></div></body></html>');p.add_style_tag(path=str(ROOT/'web/style.css'));p.evaluate("()=>{window.fetch=async (url,options={})=>{let r=await window.testAPI(url,options.body||null);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>r.body}};}");p.add_script_tag(path=str(ROOT/'web/features.js'));p.add_script_tag(path=str(ROOT/'web/app.js'));return p
                    p=mount();p.locator('[data-action=login][data-id=teacher]').wait_for();
                    for width in (320,360,390,430,768,1024,1440,1920):
                        p.set_viewport_size({'width':width,'height':844});self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),f'landing overflow {width}');self.assertTrue(p.locator('[data-action=login][data-id=teacher]').is_visible())
                    p.set_viewport_size({'width':1440,'height':900});p.locator('[data-action=login][data-id=teacher]').click();p.locator('.preview-banner').wait_for();p.locator('.sidebar [data-id=messages]').click();p.locator('[data-action=new-message]').click();p.locator('[name=to]').select_option('parent');p.locator('[name=title]').fill('Trwały szkic');p.locator('[name=body]').fill('Odzyskana treść');p.locator('#draft-status').filter(has_text='Szkic zapisany').wait_for();p.close();p=mount();p.locator('.preview-banner').wait_for();p.locator('.sidebar [data-id=messages]').click();p.locator('[data-action=new-message]').click();self.assertEqual(p.locator('[name=title]').input_value(),'Trwały szkic');self.assertEqual(p.locator('[name=body]').input_value(),'Odzyskana treść');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertFalse(client.request('/api/drafts')[1]['drafts']);p.locator('.sidebar [data-id=journal]').click();p.locator('[data-action=class-tab][data-id=grades]').click();p.locator('[data-action=add-grade]').first.click();p.locator('[name=title]').fill('DOM ocena');p.locator('[name=value]').fill('6');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');p.locator('#role').select_option('student');p.wait_for_function("document.querySelector('#role').value==='student' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=results]').click();p.locator('[data-action=subject][data-id=math]').click();self.assertIn('DOM ocena',p.locator('dialog').inner_text());p.locator('dialog .modalfoot [data-action=close]').click()
                    p.locator('#role').select_option('teacher');p.wait_for_function("document.querySelector('#role').value==='teacher' && document.querySelector('#role').selectedOptions[0].defaultSelected")
                    p.locator('.sidebar [data-id=journal]').click();p.locator('[data-action=class-tab][data-id=grades]').click();p.locator('[data-action=edit-grade][title^="DOM ocena"]').click();p.locator('[data-action=retake-grade]').click();p.locator('[name=title]').fill('DOM poprawa');p.locator('[name=value]').fill('5');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertIn('↻',p.locator('[data-action=edit-grade][title^="DOM poprawa"]').inner_text())
                    state=client.request('/api/state')[1];g=next(g for g in state['grades'] if g['title']=='DOM ocena');r=next(g for g in state['grades'] if g['title']=='DOM poprawa');self.assertEqual(r['retake_of'],g['id'])
                    p.keyboard.press('Control+k');self.assertTrue(p.locator('dialog #search').evaluate('(e)=>document.activeElement===e'));p.locator('dialog #search').fill('Oceny');self.assertGreater(p.locator('dialog #search-results button').count(),0);p.keyboard.press('Escape');p.locator('dialog').wait_for(state='hidden')
                    p.locator('#role').select_option('director');p.wait_for_function("document.querySelector('#role').value==='director' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=tools]').click();p.locator('[data-action=grading-policy]').click();p.locator('[name=subject_id]').select_option('math');p.locator('#modal-form button[type=submit]').click();p.locator('[name=retake]').select_option('best');p.locator('[name=convert_points]').select_option('yes');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertEqual(client.request('/api/state')[1]['policy']['grading']['math']['retake'],'best');p.locator('[data-action=organization-report]').click();self.assertIn('Tydzień A',p.locator('dialog').inner_text());p.locator('dialog .modalfoot [data-action=close]').click()
                    p.locator('[data-action=pattern-hours]').click();p.locator('[name=pair]').select_option('4B|math');p.locator('#modal-form button[type=submit]').click();p.locator('[name=hours_A]').fill('2');p.locator('[name=hours_B]').fill('4');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');q=next(q for q in client.request('/api/state')[1]['requirements'] if q['group_id']=='4B' and q['subject_id']=='math');self.assertEqual((q['hours_A'],q['hours_B']),(2,4))
                    p.locator('#role').select_option('teacher');p.wait_for_function("document.querySelector('#role').value==='teacher' && document.querySelector('#role').selectedOptions[0].defaultSelected")
                    from domain import day_of,monday
                    p.locator('.sidebar [data-id=journal]').click();p.locator('[data-action=class-tab][data-id=assessments]').click();p.locator('[data-action=new-assessment]').click();p.locator('[name=date]').fill(day_of(monday(),7));p.locator('[name=title]').fill('DOM termin');p.locator('[name=scope]').fill('Fikcyjny zakres');p.locator('#workload').filter(has_text='Limit:').wait_for();p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');row=p.locator('.listrow').filter(has_text='DOM termin');row.locator('[data-action=assessment-edit]').click();p.locator('[name=title]').fill('DOM termin po zmianie');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');p.locator('.listrow').filter(has_text='DOM termin po zmianie').locator('[data-action=assessment-cancel]').click();p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertEqual(p.locator('.listrow').filter(has_text='DOM termin').count(),0)
                    print('DOM v08 curriculum',flush=True)
                    p.locator('.sidebar [data-id=tools]').click();p.locator('[data-action=curriculum-new]').click();p.locator('[name=pair]').select_option('4B|math');p.locator('[name=title]').fill('DOM rozkład');p.locator('[name=planned_hours]').fill('3');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertIn('DOM rozkład',p.locator('main').inner_text())
                    print('DOM v08 form template',flush=True)
                    p.locator('#role').select_option('director');p.wait_for_function("document.querySelector('#role').value==='director' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=tools]').click();p.locator('[data-action=workspace-section][data-id="Formularze szkoły"]').click();p.locator('[data-action=form-template-new]').click();p.locator('[name=title]').fill('DOM formularz');p.locator('[name=route]').select_option('secretary,director');p.locator('[name=label_0]').fill('Zgoda');p.locator('[name=kind_0]').select_option('yesno');p.locator('[name=required_0]').check();p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertIn('DOM formularz',p.locator('main').inner_text())
                    print('DOM v08 form submit',flush=True)
                    p.locator('#role').select_option('parent');p.wait_for_function("document.querySelector('#role').value==='parent' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=requests]').click();p.locator('[data-action=form-submit]').click();p.locator('[name=answer_1]').select_option('Tak');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');self.assertIn('Oczekuje',p.locator('main').inner_text())
                    print('DOM v08 form approvals',flush=True)
                    for who in ('secretary','director'):
                        p.locator('#role').select_option(who);p.wait_for_function('(r)=>document.querySelector("#role").value===r && document.querySelector("#role").selectedOptions[0].defaultSelected',arg=who);p.locator('.sidebar [data-id=requests]').click();p.locator('.listrow').filter(has_text='DOM formularz').locator('[data-action=decide-request]').click();p.locator('[name=status]').select_option('Zaakceptowany');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden')
                    self.assertEqual(next(q for q in client.request('/api/state')[1]['requests'] if q['type']=='DOM formularz')['status'],'Zaakceptowany')
                    print('DOM v08 document publication',flush=True)
                    p.locator('#role').select_option('secretary');p.wait_for_function("document.querySelector('#role').value==='secretary' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=documents]').click();before=set(p.evaluate('S.documents.map(d=>d.id)'));p.locator('[data-action=new-document]').click();p.locator('[name=student_id]').select_option('s1');p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');created=set(p.evaluate('S.documents.map(d=>d.id)'))-before;self.assertEqual(len(created),1);document_id=created.pop()
                    p.locator('#role').select_option('director');p.wait_for_function("document.querySelector('#role').value==='director' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=documents]').click();p.locator('[data-action=document-publish][data-id="'+document_id+'"]').click();p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden')
                    p.locator('#role').select_option('parent');p.wait_for_function("document.querySelector('#role').value==='parent' && document.querySelector('#role').selectedOptions[0].defaultSelected");p.locator('.sidebar [data-id=documents]').click();self.assertIn('Udostępniony',p.locator('.listrow:has([data-action=open-document][data-id="'+document_id+'"])').inner_text())
                    routes=0;mobile_routes=0
                    for role in ['student','parent','teacher','director','secretary','admin']:
                        p.locator('#role').select_option(role);p.wait_for_function('(r)=>document.querySelector("#role").value===r && document.querySelector("#role").selectedOptions[0].defaultSelected',arg=role)
                        p.locator('.sidebar [data-id=today]').click()
                        p.evaluate("window.shellHeader=document.querySelector('.topbar');window.shellSidebar=document.querySelector('.sidebar')")
                        origin=p.locator('h1').bounding_box()['x']
                        for i in range(p.locator('.sidebar .nav button').count()):
                            p.locator('.sidebar .nav button').nth(i).click();p.wait_for_timeout(30);self.assertTrue(p.locator('h1').is_visible());routes+=1
                            self.assertTrue(p.evaluate("window.shellHeader===document.querySelector('.topbar') && window.shellSidebar===document.querySelector('.sidebar')"))
                            self.assertAlmostEqual(p.locator('h1').bounding_box()['x'],origin,delta=1)
                        paths=p.locator('.sidebar .nav button').evaluate_all('(bs)=>[...new Set(bs.map(b=>b.dataset.id))]')
                        p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(80)
                        p.locator('.mobile-nav [data-id=today]').click()
                        count=0 if role in ('teacher','student','parent') else 3 if role=='admin' else 4
                        self.assertEqual(p.locator('.dash-metric').count(),count)
                        if count:
                            for tile in p.locator('.dash-metric').all():
                                self.assertTrue(tile.evaluate('(e)=>{const r=e.getBoundingClientRect();return r.width>=44 && r.height>=44 && r.left>=0 && r.right<=innerWidth}'),role+' metric clipped')
                            p.locator('.dash-metric').first.click()
                            self.assertTrue(p.locator('h1').is_visible())
                        else:
                            self.assertTrue(p.locator('.priority-work').is_visible())
                        p.locator('.mobile-nav [data-id=settings]').click()
                        self.assertTrue(p.locator('.quick-tile').first.is_visible())
                        for target in paths:
                            direct=p.locator(f'.mobile-nav [data-id="{target}"]')
                            if direct.count():direct.click()
                            else:
                                p.locator('.mobile-nav [data-id=settings]').click();p.locator(f'main [data-id="{target}"][data-action=nav]').click()
                            p.wait_for_timeout(30);self.assertTrue(p.locator('h1').is_visible())
                            for width in (320,360,390,430,768):
                                p.set_viewport_size({'width':width,'height':844});self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),f'{role} overflow {target} at {width}');self.assertTrue(p.locator('.sk-field-control:has(#role) .sk-trigger').is_visible());self.assertTrue(p.locator('.sk-field-control:has(#role) .sk-trigger').evaluate('(e)=>{const r=e.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth}'),f'role selector clipped at {width}')
                            p.set_viewport_size({'width':390,'height':844})
                            if target=='results' and p.locator('.subject-open').count():self.assertTrue(p.locator('.subject-open').first.is_visible())
                            if target=='grades':self.assertTrue(p.locator('.grade-mobile-roster').is_visible());self.assertFalse(p.locator('.grade-matrix').is_visible())
                            mobile_routes+=1
                        p.set_viewport_size({'width':1440,'height':900})
                    self.assertEqual(errors,[]);print(f'Chromium DOM: {routes} desktop routes, {mobile_routes} mobile routes, message draft recovery, grade roundtrip, linked retake, grading policy, A/B configuration, command search assessment create/edit/cancel, curriculum, custom form, two-stage approval and document publication');browser.close()
            finally:server.shutdown();server.server_close();thread.join()

    def test_conflict_requires_explicit_choice(self):
        from playwright.sync_api import sync_playwright
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'),public_demo=True);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox']);client=Client(server);client.login('teacher')
                    def mount():
                        p=browser.new_page(viewport={'width':390,'height':844});p.set_default_timeout(10000);p.expose_binding('testAPI',lambda source,path,body:dict(zip(('status','body'),client.request(path,json.loads(body) if body else None))));p.set_content('<html lang="pl"><body><div id="app"></div><dialog id="modal"></dialog><div id="toast"></div></body></html>');p.add_style_tag(path=str(ROOT/'web/style.css'));p.evaluate("()=>{window.fetch=async (url,options={})=>{let r=await window.testAPI(url,options.body||null);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>r.body}};}");p.add_script_tag(path=str(ROOT/'web/features.js'));p.add_script_tag(path=str(ROOT/'web/app.js'));p.locator('.preview-banner').wait_for();p.locator('.mobile-nav [data-id=settings]').click();p.locator('main [data-id=messages]').click();p.locator('[data-action=new-message]').click();return p
                    a,b=mount(),mount();a.locator('[name=title]').fill('Pierwsze okno');a.locator('#draft-status').filter(has_text='Szkic zapisany').wait_for();b.locator('[name=title]').fill('Drugie okno');b.locator('#draft-status').filter(has_text='Konflikt szkicu').wait_for();b.locator('[name=body]').fill('Treść lokalna');b.get_by_role('button',name='Zachowaj moją wersję').click();b.locator('#draft-status').filter(has_text='Szkic zapisany').wait_for();d=client.request('/api/drafts')[1];self.assertTrue(any(any(f.get('value')=='Drugie okno' for f in val) for k,val in d['drafts'] if isinstance(val,list)));self.assertTrue(b.evaluate('document.documentElement.scrollWidth <= window.innerWidth'));browser.close()
            finally:server.shutdown();server.server_close();thread.join()
