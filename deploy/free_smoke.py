"""Smoke check Render deployment or local managed container. Synthetic data only."""
import argparse,http.client,json,urllib.parse

def run(url,origin,expected_sha=None,probe_only=False):
    p=urllib.parse.urlsplit(url);cookies={}
    def request(path,data=None,jar=None,source=origin):
        jar=cookies if jar is None else jar
        conn=(http.client.HTTPSConnection if p.scheme=='https' else http.client.HTTPConnection)(p.netloc,timeout=60)
        headers={'Cookie':'; '.join(f'{k}={v}' for k,v in jar.items())}
        if data is not None:headers.update({'Content-Type':'application/json','Origin':source})
        try:
            conn.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,headers)
            r=conn.getresponse();raw=r.read();hs=r.getheaders()
            for k,v in hs:
                if k.lower()=='set-cookie':
                    name,value=v.split(';')[0].split('=',1);jar[name]=value
                    assert 'Secure' in v and 'HttpOnly' in v and 'SameSite=Strict' in v
            return r.status,json.loads(raw),hs
        finally:conn.close()
    try:
        assert request('/api/ready')[0]==200
        assert request('/api/config')[1]['public_demo'] is True
        status,version,_=request('/api/version');assert status==200 and version['synthetic_preview'] is True
        if expected_sha:assert version['sha']==expected_sha.lower(), ('Deployment SHA mismatch',version['sha'],expected_sha)
        print('Preview SHA:',version['sha'] or 'not supplied by build environment')
        if probe_only:
            assert p.scheme=='https', 'Public read-only probe requires HTTPS'
            _,_,headers=request('/api/ready')
            assert any(k.lower()=='strict-transport-security' for k,_ in headers)
            print('PASS: HTTPS, readiness, synthetic-only mode, expected version; no workspace allocated')
            return
        assert request('/api/demo-login',{'user':'teacher'},source='https://invalid.example')[0]==400
        status,_,headers=request('/api/demo-login',{'user':'teacher'});assert status==200
        assert any(k.lower()=='strict-transport-security' for k,_ in headers)
        grade={'student_id':'s1','subject_id':'math','value':6,'weight':1,'title':'Free hosting smoke synthetic','published':True}
        assert request('/api/command',{'action':'save_grade','data':grade})[0]==200
        assert request('/api/demo-login',{'user':'student'})[0]==200
        assert any(g['title']==grade['title'] for g in request('/api/state')[1]['grades'])
        other={}
        try:
            assert request('/api/demo-login',{'user':'student'},other)[0]==200
            assert not any(g['title']==grade['title'] for g in request('/api/state',jar=other)[1]['grades'])
        finally:
            if other:request('/api/demo-reset',{},other)
        assert request('/api/demo-login',{'user':'director'})[0]==200
        status,data,_=request('/api/command',{'action':'generate_schedule','data':{}})
        assert status==200 and data['result']['status']=='feasible',data
        assert data['result']['engine']=='scipy-milp',data['result'].get('engine')
        print('PASS: managed origin, Secure cookies, isolation, grades, MILP schedule, health')
    finally:
        if cookies:request('/api/demo-reset',{})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('url');p.add_argument('--origin',help='Only for testing behind a local simulated managed edge');p.add_argument('--expected-sha',help='Exact 40-character approved Git commit');p.add_argument('--probe-only',action='store_true',help='Read-only HTTPS checks; no synthetic login or state mutation');a=p.parse_args();u=urllib.parse.urlsplit(a.url)
    if u.scheme!='https' and (u.hostname not in ('127.0.0.1','localhost') or not a.origin):p.error('Public smoke checks require HTTPS')
    if a.expected_sha and (len(a.expected_sha)!=40 or any(c not in '0123456789abcdefABCDEF' for c in a.expected_sha)):p.error('Invalid expected SHA')
    run(a.url,a.origin or f'{u.scheme}://{u.netloc}',a.expected_sha,a.probe_only)
