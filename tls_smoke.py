"""Exercise the actual Nginx TLS configuration with an ephemeral loopback instance.
No external hosting, public exposure, or browser-policy bypass. Requires nginx + openssl.
"""
import argparse,http.client,json,os,shutil,socket,ssl,subprocess,tempfile,threading,time
from pathlib import Path
from server import App
ROOT=Path(__file__).resolve().parent

def run():
    if not shutil.which('nginx') or not shutil.which('openssl'):raise RuntimeError('nginx and openssl required')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);cert=p/'fullchain.pem';key=p/'privkey.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-keyout',str(key),'-out',str(cert),'-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost'],check=True,capture_output=True)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        app=App(('127.0.0.1',0),str(p/'preview.sqlite'),secure_cookie=True,public_demo=True,trusted_proxy='127.0.0.1');thread=threading.Thread(target=app.serve_forever,daemon=True);thread.start()
        worker=None
        try:
            conf=(ROOT/'deploy/nginx.preview.conf').read_text().replace('listen 8443 ssl;','listen 127.0.0.1:'+str(port)+' ssl;').replace('/etc/nginx/tls/fullchain.pem',str(cert)).replace('/etc/nginx/tls/privkey.pem',str(key)).replace('http://preview:8000','http://127.0.0.1:'+str(app.server_port))
            config=p/'nginx.conf';config.write_text(f'worker_processes 1; pid {p}/nginx.pid; error_log stderr; events {{ worker_connections 128; }} http {{ client_body_temp_path {p}/body; proxy_temp_path {p}/proxy; fastcgi_temp_path {p}/fastcgi; uwsgi_temp_path {p}/uwsgi; scgi_temp_path {p}/scgi; '+conf+' }')
            subprocess.run(['nginx','-p',str(p),'-c',str(config),'-t'],check=True,capture_output=True)
            worker=subprocess.Popen(['nginx','-p',str(p),'-c',str(config),'-g','daemon off;'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            ctx=ssl.create_default_context(cafile=str(cert));cookies={}
            def req(path,body=None,headers=None):
                c=http.client.HTTPSConnection('localhost',port,context=ctx,timeout=5);h={'Cookie':'; '.join(f'{k}={v}' for k,v in cookies.items()),**(headers or {})}
                if body is not None:h['Content-Type']='application/json'
                try:
                    c.request('POST' if body is not None else 'GET',path,json.dumps(body) if body is not None else None,h);r=c.getresponse();data=r.read();return r.status,r.getheaders(),data
                finally:c.close()
            for i in range(50):
                if worker.poll() is not None:raise RuntimeError(worker.stderr.read().decode())
                try:status,headers,_=req('/api/ready');break
                except OSError:time.sleep(.1)
            else:raise RuntimeError('TLS server did not start')
            assert status==200 and dict(headers)['Strict-Transport-Security'].startswith('max-age=')
            status,headers,data=req('/api/demo-login',{'user':'teacher'});assert status==200,data
            for k,v in headers:
                if k.lower()=='set-cookie':
                    assert 'Secure' in v and 'HttpOnly' in v and 'SameSite=Strict' in v
                    key,val=v.split(';',1)[0].split('=',1);cookies[key]=val
            assert set(cookies)=={'skedio','skedio_preview'}
            status,headers,data=req('/api/state');assert status==200 and json.loads(data)['me']['id']=='teacher'
            assert dict(headers)['Cache-Control']=='no-store' and "frame-ancestors 'none'" in dict(headers)['Content-Security-Policy']
            status,_,_=req('/api/command',{'action':'preferences','data':{}},{'Origin':'https://example.invalid'});assert status==400
            status,_,_=req('/api/logout',{});assert status==200
            assert req('/api/state')[0]==401
            return {'https':True,'certificate_verified':True,'hsts':True,'secure_session_cookies':True,'authenticated_read':True,'cross_origin_rejected':True,'logout_revokes_session':True,'public_hosting':False}
        finally:
            if worker:
                worker.terminate();worker.communicate(timeout=10)
            app.shutdown();app.server_close();thread.join()
if __name__=='__main__':print(json.dumps(run(),indent=2))
