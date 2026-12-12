"""Bounded concurrent smoke test, synthetic isolated preview, local only."""
import argparse,concurrent.futures,http.client,json,statistics,tempfile,threading,time
from pathlib import Path
from server import App

def run(n,reads,proxy_sim=False):
    with tempfile.TemporaryDirectory() as tmp:
        app=App(('127.0.0.1',0),str(Path(tmp)/'load.sqlite'),public_demo=True,trusted_proxy='127.0.0.1' if proxy_sim else None);t=threading.Thread(target=app.serve_forever,daemon=True);t.start()
        def client(i):
            jar={};lat=[]
            def call(path,payload=None):
                start=time.monotonic();c=http.client.HTTPConnection('127.0.0.1',app.server_port,timeout=20);headers={'Cookie':'; '.join(f'{k}={v}' for k,v in jar.items())}
                if proxy_sim:headers['X-Skedio-Client-IP']=f'198.51.100.{i+1}'
                if payload is not None:headers['Content-Type']='application/json'
                try:
                    c.request('GET' if payload is None else 'POST',path,body=json.dumps(payload) if payload is not None else None,headers=headers);r=c.getresponse();data=json.loads(r.read())
                    for k,v in r.getheaders():
                        if k.lower()=='set-cookie':key,value=v.split(';')[0].split('=',1);jar[key]=value
                    if r.status!=200:raise RuntimeError(f'{path}: {r.status} {data}')
                    lat.append((time.monotonic()-start)*1000);return data
                finally:c.close()
            call('/api/demo-login',{'user':'teacher'});title=f'Load fixture {i}'
            call('/api/command',{'action':'save_grade','data':{'student_id':'s1','subject_id':'math','title':title,'value':5,'weight':1,'published':True}})
            call('/api/demo-login',{'user':'student'})
            for _ in range(reads):
                state=call('/api/state');titles=[g['title'] for g in state['grades'] if g['title'].startswith('Load fixture ')]
                if titles!=[title]:raise RuntimeError('Preview isolation failure')
            return lat
        start=time.monotonic()
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:results=list(pool.map(client,range(n)))
            values=sorted(x for arr in results for x in arr);seconds=time.monotonic()-start
            return {'synthetic_workspaces':n,'requests':len(values),'errors':0,'seconds':round(seconds,3),'median_ms':round(statistics.median(values),1),'p95_ms':round(values[min(len(values)-1,int(.95*len(values)))],1),'max_ms':round(max(values),1),'isolated_grade_roundtrip':True,'scope':'Local SQLite smoke; not production capacity benchmark','trusted_proxy_simulation':proxy_sim}
        finally:app.shutdown();app.server_close();t.join()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--clients',type=int,default=6,choices=range(1,33));p.add_argument('--reads',type=int,default=15,choices=range(1,51));p.add_argument('--proxy-sim',action='store_true');a=p.parse_args();
    if a.clients>8 and not a.proxy_sim:p.error('More than eight synthetic clients require explicit --proxy-sim')
    print(json.dumps(run(a.clients,a.reads,a.proxy_sim),indent=2))
