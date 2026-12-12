import http.client,json,tempfile,threading,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import App

class HTTP(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=App(('127.0.0.1',0),str(Path(self.tmp.name)/'test.sqlite'));self.thread=threading.Thread(target=self.app.serve_forever,daemon=True);self.thread.start();self.cookie=''
    def tearDown(self): self.app.shutdown();self.app.server_close();self.thread.join();self.tmp.cleanup()
    def req(self,path,data=None,origin=None):
        c=http.client.HTTPConnection('127.0.0.1',self.app.server_port,timeout=5);h={'Cookie':self.cookie};
        if data is not None:h['Content-Type']='application/json'
        if origin:h['Origin']=origin
        c.request('GET' if data is None else 'POST',path,body=json.dumps(data) if data is not None else None,headers=h);r=c.getresponse();raw=r.read();cookie=r.getheader('Set-Cookie');
        if cookie:self.cookie=cookie.split(';')[0]
        code=r.status;ctype=r.getheader('Content-Type');c.close();return code,json.loads(raw) if 'json' in ctype else raw
    def test_assets_and_access(self):
        for p in ('/','/style.css','/app.js','/manifest.webmanifest','/icon.svg'):self.assertEqual(self.req(p)[0],200)
        self.assertEqual(self.req('/api/state')[0],401);self.assertEqual(self.req('/api/demo-login',{'user':'student'})[0],200);code,body=self.req('/api/state');self.assertEqual(code,200);self.assertEqual(body['me']['id'],'student');self.assertEqual(self.req('/api/command',{'action':'absence','data':{}})[0],400)
    def test_cross_role_flow(self):
        self.req('/api/demo-login',{'user':'teacher'});r=self.req('/api/command',{'action':'save_grade','data':{'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'HTTP Test','published':True}});self.assertEqual(r[0],200);self.req('/api/demo-login',{'user':'parent'});self.assertTrue(any(g['title']=='HTTP Test' for g in self.req('/api/state')[1]['grades']));self.assertEqual(self.req('/api/command',{'action':'preferences','data':{'theme':'dark'}},origin='https://other.invalid')[0],400)
if __name__=='__main__':unittest.main()
