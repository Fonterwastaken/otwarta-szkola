"""Reproducible engineering checks. Full mode fails on any skipped test.
This does not certify legal/security readiness or authorize real school data.
"""
import argparse,importlib.util,os,shutil,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser();p.add_argument('--full',action='store_true');a=p.parse_args();missing=[]
    if a.full:
        for name in ('ortools','psycopg','lxml','jwt','cryptography','playwright','scipy'):
            if not importlib.util.find_spec(name):missing.append(name)
        if not os.environ.get('SKEDIO_TEST_POSTGRES'):missing.append('SKEDIO_TEST_POSTGRES')
        os.environ['SKEDIO_BROWSER_TEST']='1';os.environ['SKEDIO_DOM_TEST']='1'
    if not shutil.which('node'):missing.append('node')
    if a.full:
        for binary in ('nginx','openssl'):
            if not shutil.which(binary):missing.append(binary)
    if missing:print('BLOCKED: '+', '.join(missing));return 2
    os.chdir(ROOT);suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'));result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():return 1
    if a.full and result.skipped:
        print('BLOCKED: full mode cannot pass with skipped tests:',len(result.skipped));return 2
    checks=[[sys.executable,'benchmark.py']]+[['node','--check',str(f)] for f in sorted((ROOT/'web').glob('*.js'))]
    if a.full:checks.extend([[sys.executable,'benchmark.py','--solve'],[sys.executable,'load_preview.py','--clients','24','--reads','8','--proxy-sim']])
    for check in checks:
        if subprocess.run(check,cwd=ROOT).returncode:return 1
    print('PASS: '+('full engineering suite (zero skips)' if a.full else f'local suite ({len(result.skipped)} skipped)'))
    return 0
if __name__=='__main__':raise SystemExit(main())
