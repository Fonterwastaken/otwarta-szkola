"""Render Free entrypoint. Always a fresh, synthetic, isolated preview.
Never reads SKEDIO_DATABASE_URL or any user-supplied DB path.
TLS terminates at the managed hosting edge; do not expose this port directly.
"""
import os,re,tempfile,signal,threading
from pathlib import Path

def settings(env):
    host=env.get('RENDER_EXTERNAL_HOSTNAME','')
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com',host):
        raise ValueError('RENDER_EXTERNAL_HOSTNAME must be the assigned onrender.com hostname')
    port=int(env.get('PORT','10000'))
    if not 1024<=port<=65535:raise ValueError('Invalid PORT')
    return 'https://'+host,port

def main():
    origin,port=settings(os.environ)
    # Limit native numerical threads before importing scipy or numpy.
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    os.environ['SKEDIO_SOLVER_ENGINE']='milp'
    from server import App
    with tempfile.TemporaryDirectory(prefix='skedio-synthetic-') as tmp:
        app=App(('0.0.0.0',port),str(Path(tmp)/'preview.sqlite3'),public_demo=True,secure_cookie=True,managed_origin=origin)
        def stop(*_):threading.Thread(target=app.shutdown,daemon=True).start()
        signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
        print(f'Skedio synthetic preview ready: {origin}, port {port}',flush=True)
        try:app.serve_forever()
        finally:app.server_close()
if __name__=='__main__':main()
