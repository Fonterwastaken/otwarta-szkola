import http.client,json,tempfile,threading,unittest
from pathlib import Path
from server import App
from start_free import settings

ORIGIN='https://skedio-test.onrender.com'

class ManagedPreview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=App(('127.0.0.1',0),str(Path(self.tmp.name)/'db.sqlite'),public_demo=True,secure_cookie=True,managed_origin=ORIGIN)
        self.t=threading.Thread(target=self.app.serve_forever,daemon=True);self.t.start()
        self.cookies={}
    def tearDown(self):
        self.app.shutdown();self.app.server_close();self.t.join();self.tmp.cleanup()
    def request(self,path,data=None,origin=ORIGIN,cookies=None):
        jar=self.cookies if cookies is None else cookies
        headers={'Cookie':'; '.join(f'{k}={v}' for k,v in jar.items())}
        if data is not None:
            headers['Content-Type']='application/json'
            if origin is not None:headers['Origin']=origin
        # A caller cannot spoof the client IP or override configured origin.
        headers['X-Skedio-Client-IP']='192.0.2.1'
        c=http.client.HTTPConnection('127.0.0.1',self.app.server_port,timeout=10)
        try:
            c.request('GET' if data is None else 'POST',path,body=json.dumps(data) if data is not None else None,headers=headers)
            r=c.getresponse();body=json.loads(r.read());hs=r.getheaders()
            for k,v in hs:
                if k.lower()=='set-cookie':key,value=v.split(';')[0].split('=',1);jar[key]=value
            return r.status,body,hs
        finally:c.close()
    def test_origin_security_and_isolation(self):
        self.assertEqual(self.request('/api/ready')[0],200)
        for origin in (None,'https://evil.test','http://skedio-test.onrender.com'):
            self.assertEqual(self.request('/api/demo-login',{'user':'teacher'},origin)[0],400)
        status,body,headers=self.request('/api/demo-login',{'user':'teacher'});self.assertEqual(status,200)
        self.assertTrue(all('Secure' in v and 'HttpOnly' in v and 'SameSite=Strict' in v for k,v in headers if k.lower()=='set-cookie'))
        self.assertIn(('Strict-Transport-Security','max-age=86400'),headers)
        self.assertEqual(self.request('/api/command',{'action':'save_grade','data':{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'Isolation free host','published':True}})[0],200)
        other={};self.assertEqual(self.request('/api/demo-login',{'user':'student'},cookies=other)[0],200)
        self.assertFalse(any(g['title']=='Isolation free host' for g in self.request('/api/state',cookies=other)[1]['grades']))
        self.assertEqual(self.request('/api/demo-login',{'user':'student'})[0],200)
        self.assertTrue(any(g['title']=='Isolation free host' for g in self.request('/api/state')[1]['grades']))
        self.assertEqual(self.request('/api/demo-reset',{})[0],200)
        self.assertEqual(self.request('/api/state')[0],401)
        self.assertEqual(self.request('/api/state',cookies=other)[0],200)
    def test_workspace_limit_and_busy_solver(self):
        self.app.max_workspaces=1
        self.assertEqual(self.request('/api/demo-login',{'user':'director'})[0],200)
        self.assertEqual(self.request('/api/demo-login',{'user':'student'},cookies={})[0],400)
        self.app.solver_slot.acquire()
        try:self.assertEqual(self.request('/api/command',{'action':'generate_schedule','data':{}})[0],503)
        finally:self.app.solver_slot.release()
        self.assertEqual(self.request('/api/demo-reset',{})[0],200)
        self.assertEqual(self.request('/api/demo-login',{'user':'student'},cookies={})[0],200)

class FreeSettings(unittest.TestCase):
    def test_host_port_allowlist(self):
        self.assertEqual(settings({'RENDER_EXTERNAL_HOSTNAME':'skedio-test.onrender.com','PORT':'10000'}),(ORIGIN,10000))
        for host in ('','evil.test','foo.onrender.com/','foo.onrender.com.evil.test'):
            with self.assertRaises(ValueError):settings({'RENDER_EXTERNAL_HOSTNAME':host})
        with self.assertRaises(ValueError):settings({'RENDER_EXTERNAL_HOSTNAME':'skedio-test.onrender.com','PORT':'80'})
    def test_managed_mode_requires_isolation(self):
        with tempfile.TemporaryDirectory() as p:
            # Validate constructor before binding a listener for invalid mode.
            with self.assertRaises(ValueError):App(('127.0.0.1',0),str(Path(p)/'db.sqlite'),public_demo=False,secure_cookie=True,managed_origin=ORIGIN)
