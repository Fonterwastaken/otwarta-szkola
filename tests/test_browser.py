"""Optional Playwright smoke tests, executed against fresh synthetic database."""
import tempfile,threading,unittest,sys,os,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import App
if os.environ.get("SKEDIO_BROWSER_TEST") == "1":
    from playwright.sync_api import sync_playwright, expect

@unittest.skipUnless(os.environ.get("SKEDIO_BROWSER_TEST") == "1", "Set SKEDIO_BROWSER_TEST=1 to run Chromium smoke tests")
class Browser(unittest.TestCase):
    def test_roles_and_flows(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e: errors.append(str(e)));
                    page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('[data-action=login][data-id=teacher]').click();page.locator('h1').wait_for();page.locator('.sidebar [data-id=grades]').click();page.locator('[data-action=add-grade]').first.click();page.locator('[name=title]').fill('Test przeglądarkowy');page.locator('[name=value]').fill('6');page.locator('#modal-form button[type=submit]').click();page.locator('dialog').wait_for(state='hidden');page.locator('#role').select_option('student');expect(page.locator('h1')).to_contain_text('Cześć,');page.locator('.sidebar [data-id=results]').click();page.locator('[data-action=result-tab][data-id=attendance]').click();expect(page.get_by_role('heading',name='Frekwencja ogółem')).to_be_visible();page.locator('[data-action=result-tab][data-id=grades]').click();page.locator('[data-action=subject][data-id=math]').click();self.assertIn('Test przeglądarkowy',page.locator('dialog').inner_text());page.locator('dialog [data-action=close]').first.click()
                    for role in ['parent','director','secretary','admin','teacher2']:
                        page.locator('#role').select_option(role);page.locator(f'#role option[value="{role}"][selected]').wait_for(state='attached');expect(page.locator('#role')).to_have_value(role)
                        for i in range(page.locator('.sidebar .nav button').count()):
                            page.locator('.sidebar .nav button').nth(i).click();page.wait_for_timeout(40);self.assertTrue(page.locator('h1').is_visible())
                    page.locator('#role').select_option('director');page.locator('#role option[value="director"][selected]').wait_for(state='attached');expect(page.locator('#role')).to_have_value('director');page.locator('.sidebar [data-id=plan]').click();page.locator('[data-action=generate]').click();page.locator('#modal-form button[type=submit]').click();page.locator('[data-action=publish-plan]').wait_for();self.assertIn('38',page.locator('main').inner_text());page.locator('#role').select_option('student');page.locator('#role option[value="student"][selected]').wait_for(state='attached');expect(page.locator('#role')).to_have_value('student');page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(120);page.locator('.mobile-nav [data-id=plan]').click();self.assertTrue(page.locator('.lesson-list-mobile').is_visible());self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'));self.assertEqual(errors,[]);browser.close()
            finally: server.shutdown();server.server_close();thread.join()
    def test_workspace_visual_review(self):
        from playwright.sync_api import expect
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'),public_demo=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox'])
                    p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
                    output=os.environ.get('SKEDIO_SCREENSHOTS')
                    if output: Path(output).mkdir(parents=True,exist_ok=True)
                    def capture(name):
                        if output:p.screenshot(path=str(Path(output)/(name+'.png')),animations='disabled',full_page=True)
                    p.goto(f'http://127.0.0.1:{server.server_port}/')
                    p.locator('[data-action=login][data-id=teacher]').wait_for();capture('00-landing')
                    p.locator('[data-action=login][data-id=teacher]').click();p.locator('.dashboard').wait_for()
                    for role in ('teacher','student','parent','director','secretary','admin'):
                        p.set_viewport_size({'width':1440,'height':1000})
                        if p.locator('#role').input_value()!=role:
                            p.locator('#role').select_option(role)
                        p.locator(f'#role option[value="{role}"][selected]').wait_for(state='attached')
                        expect(p.locator('.layout')).to_have_attribute('data-role',role)
                        expect(p.locator('.dashboard')).to_be_visible()
                        self.assertTrue(p.locator('.sidebar-search').is_visible())
                        capture(role+'-desktop')
                        p.set_viewport_size({'width':390,'height':844})
                        expect(p.locator('.mobile-nav')).to_be_visible()
                        self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
                        capture(role+'-mobile')
                    p.set_viewport_size({'width':1440,'height':1000})
                    p.locator('#role').select_option('secretary')
                    p.locator('#role option[value="secretary"][selected]').wait_for(state='attached')
                    p.locator('.sidebar [data-id=people]').click()
                    expect(p.locator('.records-table')).to_be_visible();capture('secretary-records')
                    p.locator('#people-filter').fill('zzzz-no-match')
                    expect(p.locator('#people-empty')).to_be_visible()
                    expect(p.locator('#people-count')).to_have_text('0 wyników')
                    p.locator('#people-filter').fill('')
                    expect(p.locator('#people-empty')).to_be_hidden()
                    self.assertGreater(p.locator('.records-table tbody tr:visible').count(),0)
                    self.assertEqual(errors,[]);browser.close()
            finally:server.shutdown();server.server_close();thread.join()

    def test_effortless_grade_and_filter(self):
        import time
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'),public_demo=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox'])
                    p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
                    p.goto(f'http://127.0.0.1:{server.server_port}/')
                    p.locator('[data-action=login][data-id=teacher]').click()
                    expect(p.locator('.priority-work')).to_be_visible()
                    p.locator('.sidebar [data-id=grades]').click()
                    start=time.monotonic()
                    p.locator('[data-action=add-grade]').first.click()
                    expect(p.locator('dialog.work-drawer')).to_be_visible()
                    expect(p.locator('[name=value]')).to_have_value('')
                    p.locator('[data-grade-value="5"]').click()
                    expect(p.locator('[name=value]')).to_have_value('5')
                    p.locator('[name=title]').fill('Effortless test')
                    p.locator('#modal-form button[type=submit]').click()
                    expect(p.locator('dialog')).to_be_hidden()
                    print('Effortless grade: 4 actions, automated seconds:',round(time.monotonic()-start,2),flush=True)
                    p.locator('.sidebar-search').click()
                    expect(p.locator('dialog #search')).to_be_focused()
                    p.locator('dialog #search').fill('ocny')
                    expect(p.locator('.palette-result').filter(has_text='Oceny').first).to_be_visible()
                    p.mouse.click(10,10)
                    expect(p.locator('dialog')).to_be_hidden()
                    p.locator('[data-action=new-column]').click()
                    p.locator('[name=title]').fill('Kolumna trwała')
                    p.locator('.sk-field-control:has([name=kind]) .sk-trigger').click()
                    p.locator('.sk-field-control:has([name=kind]) [data-sk-value=points]').click()
                    expect(p.locator('[name=kind]')).to_have_value('points')
                    p.locator('[name=maximum]').fill('20')
                    p.locator('#modal-form button[type=submit]').click()
                    expect(p.locator('dialog')).to_be_hidden()
                    expect(p.locator('.grade-matrix th').filter(has_text='Kolumna trwała')).to_be_visible()
                    p.locator('.column-entry').first.fill('15')
                    p.locator('[data-action=save-column]').click()
                    expect(p.locator('.column-entry').first).to_have_value('15')
                    p.locator('[data-action=publish-column]').click()
                    p.locator('#modal-form button[type=submit]').click()
                    expect(p.locator('dialog')).to_be_hidden()
                    p.locator('[data-action=close-column]').click()
                    p.locator('main [data-action=bulk]').click()
                    p.locator('[name=title]').fill('Seria testowa')
                    cells=p.locator('.bulk-cell');self.assertGreaterEqual(cells.count(),2)
                    cells.nth(0).fill('5')
                    cells.nth(0).press('Enter')
                    expect(cells.nth(1)).to_be_focused()
                    cells.nth(1).fill('4')
                    p.locator('#modal-form button[type=submit]').click()
                    expect(p.locator('dialog')).to_be_hidden()
                    expect(p.locator('.grade-matrix th').filter(has_text='Seria testowa')).to_be_visible()
                    p.locator('main [data-action=bulk]').click()
                    p.set_viewport_size({'width':390,'height':844})
                    p.locator('#bulk-mode').click()
                    expect(p.locator('.bulk-sequence')).to_be_visible()
                    p.locator('[data-bulk-value="6"]').click()
                    expect(p.locator('#bulk-position')).to_contain_text('2 z')
                    p.keyboard.press('Escape')
                    expect(p.locator('dialog')).to_be_hidden()
                    p.set_viewport_size({'width':1440,'height':1000})
                    p.locator('.sidebar [data-id=journal]').click()
                    editable=p.locator('main [data-action=lesson-detail][data-editable=true]')
                    if not editable.count():
                        p.locator('.sidebar [data-id=plan]').click()
                        p.locator('[data-action=week-prev]').click()
                        p.locator('.schedule-desktop [data-action=lesson-detail]').first.click()
                    else:editable.first.click()
                    expect(p.locator('#att-progress')).to_be_visible()
                    initial=p.locator('#att-list [aria-pressed=true]').evaluate_all('(xs)=>xs.map(x=>x.dataset.att+":"+x.dataset.value)')
                    p.locator('[data-action=all-present]').click()
                    expect(p.locator('[data-action=undo-present]')).to_be_visible()
                    p.locator('[data-action=undo-present]').click()
                    self.assertEqual(p.locator('#att-list [aria-pressed=true]').evaluate_all('(xs)=>xs.map(x=>x.dataset.att+":"+x.dataset.value)'),initial)
                    p.locator('[name=topic]').fill('Szkic tematu lekcji')
                    p.locator('[data-action=lesson-grades]').click()
                    expect(p.locator('#modal-title')).to_have_text('Oceny na lekcji')
                    p.locator('[data-action=lesson-grade]').first.click()
                    expect(p.locator('[name=value]')).to_have_value('')
                    p.locator('[data-grade-value="6"]').click()
                    p.locator('[name=title]').fill('Ocena z lekcji')
                    p.locator('#modal-form button[type=submit]').click()
                    expect(p.locator('#modal-title')).to_have_text('Oceny na lekcji')
                    p.locator('dialog [data-action=lesson-detail]').click()
                    expect(p.locator('[name=topic]')).to_have_value('Szkic tematu lekcji')
                    p.set_viewport_size({'width':390,'height':844})
                    expect(p.locator('dialog.work-drawer')).to_be_visible()
                    self.assertTrue(p.locator('dialog.work-drawer').evaluate('(e)=>{const r=e.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=innerHeight+1}'))
                    p.locator('[data-action=lesson-assessment]').click()
                    expect(p.locator('#modal-title')).to_have_text('Zaplanuj sprawdzian')
                    self.assertNotEqual(p.locator('[name=pair]').input_value(),'')
                    p.locator('dialog [data-action=lesson-detail]').click()
                    expect(p.locator('[name=topic]')).to_have_value('Szkic tematu lekcji')
                    p.set_viewport_size({'width':1440,'height':1000})
                    p.locator('dialog .modalfoot [data-action=close]').click()
                    p.locator('#role').select_option('secretary')
                    p.locator('#role option[value="secretary"][selected]').wait_for(state='attached')
                    p.locator('.sidebar [data-id=people]').click()
                    p.locator('#people-filter').fill('zzzz-no-match')
                    p.locator('.sidebar [data-id=today]').click()
                    p.locator('.sidebar [data-id=people]').click()
                    expect(p.locator('#people-filter')).to_have_value('zzzz-no-match')
                    expect(p.locator('#people-empty')).to_be_visible()
                    self.assertEqual(errors,[]);browser.close()
            finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()

@unittest.skipUnless(os.environ.get('SKEDIO_BROWSER_TEST')=='1','Set SKEDIO_BROWSER_TEST=1 to run Chromium smoke tests')
class PreviewBrowser(unittest.TestCase):
    def test_isolated_preview_and_attachments(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=App(('127.0.0.1',0),str(Path(tmp)/'demo.sqlite'),public_demo=True);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),args=['--no-sandbox'])
                    a=browser.new_context(viewport={'width':1440,'height':1000});b=browser.new_context(viewport={'width':390,'height':844});p=a.new_page();q=b.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)));q.on('pageerror',lambda e:errors.append(str(e)))
                    url=f'http://127.0.0.1:{server.server_port}/';p.goto(url);p.locator('[data-action=login][data-id=teacher]').click();p.locator('.preview-banner').wait_for();p.locator('.sidebar [data-id=messages]').click();p.locator('[data-action=new-message]').click();p.locator('[name=to]').select_option('parent');p.locator('[name=title]').fill('Szkic demonstracji');p.locator('[name=body]').fill('Wersja robocza');p.locator('dialog .modalfoot [data-action=close]').click();p.locator('[data-action=new-message]').click();self.assertEqual(p.locator('[name=title]').input_value(),'Szkic demonstracji');self.assertEqual(p.locator('[name=body]').input_value(),'Wersja robocza');p.locator('[name=files]').set_input_files({'name':'test.txt','mimeType':'text/plain','buffer':b'Fikcyjny material'});p.locator('#modal-form button[type=submit]').click();p.locator('dialog').wait_for(state='hidden');p.locator('#role').select_option('parent');p.locator('#role option[value="parent"][selected]').wait_for(state='attached');expect(p.locator('#role')).to_have_value('parent');p.locator('.sidebar [data-id=messages]').click();p.locator('.listrow').filter(has_text='Szkic demonstracji').wait_for();p.locator('.listrow').filter(has_text='Szkic demonstracji').locator('[data-action=open-message]').click();p.locator('[data-action=attachment-download]').wait_for();self.assertIn('test.txt',p.locator('.inbox-detail').inner_text());p.locator('[data-action=message-back]').click();q.goto(url);q.locator('[data-action=login][data-id=parent]').click();q.locator('.preview-banner').wait_for();q.locator('.mobile-nav [data-id=settings]').click();q.locator('main [data-id=messages]').click();self.assertNotIn('Szkic demonstracji',q.locator('main').inner_text());p.locator('[data-action=reset-demo]').click();p.locator('#modal-form button[type=submit]').click();p.locator('[data-action=login][data-id=teacher]').wait_for();self.assertEqual(errors,[]);browser.close()
            finally:server.shutdown();server.server_close();thread.join()
