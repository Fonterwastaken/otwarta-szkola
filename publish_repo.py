"""Import this source-only release into a fresh clone and optionally push a review branch.
No force push, no direct main updates, no credentials stored. Uses installed Git.
"""
import argparse,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REMOTE='https://github.com/Fonterwastaken/otwarta-szkola.git'
BRANCH='release/skedio-v1.0-rc2'
ROOT_FILES={'.dockerignore','.env.example','.gitignore','README.md','CONTRIBUTING.md','SECURITY.md','Dockerfile','Dockerfile.free','render.yaml','requirements-free.txt','requirements-optional.txt','compose.yaml','compose.preview.yaml','compose.preview.tls.yaml'}
TREES={'web','tests','deploy','docs','.github'}

def git(*args,cwd=None):
    return subprocess.run(['git',*args],cwd=cwd,check=True,text=True,capture_output=True).stdout.strip()

def allowed_files(root):
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.is_symlink():continue
        rel=p.relative_to(root);parts=rel.parts
        if any(x in ('.git','__pycache__','.venv','node_modules','men-schemas') for x in parts):continue
        if len(parts)==1 and (p.suffix=='.py' or p.name in ROOT_FILES):yield rel
        elif parts[0] in TREES and p.suffix.lower() in ('.py','.js','.css','.html','.svg','.webmanifest','.md','.yaml','.yml','.sh','.conf','.json','.txt'):yield rel
        elif parts[0]=='evidence' and len(parts)==2 and '-v10' in p.name and p.suffix in ('.txt','.json'):yield rel

def import_source(source,dest,remote=REMOTE,branch=BRANCH,push=False):
    dest=Path(dest).resolve();source=Path(source).resolve()
    if dest.exists():raise ValueError('Destination must be new; choose a different directory (never overwrites your checkout).')
    if source in dest.parents:raise ValueError('Destination must be outside the source tree.')
    if branch=='main':raise ValueError('Import must use review branch')
    git('clone','--branch','main','--single-branch',remote,str(dest))
    if git('ls-remote','--heads','origin',f'refs/heads/{branch}',cwd=dest):raise ValueError('Review branch already exists; inspect it rather than overwriting')
    git('switch','-c',branch,cwd=dest)
    files=list(allowed_files(source))
    for rel in files:
        target=dest/rel
        if target.is_symlink() or any(parent.is_symlink() for parent in target.parents if parent!=dest.parent):raise ValueError(f'Unsafe target {rel}')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/rel,target)
    git('add','--',*(str(x) for x in files),cwd=dest)
    print(git('diff','--cached','--stat',cwd=dest))
    git('commit','-m','Import Skedio v1.0-rc2 synthetic preview release',cwd=dest)
    sha=git('rev-parse','HEAD',cwd=dest)
    if push:git('push','-u','origin',branch,cwd=dest)
    return {'checkout':str(dest),'commit':sha,'branch':branch,'pushed':push,'files':len(files)}

def main():
    import json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checkout',required=True,type=Path);p.add_argument('--push',action='store_true',help='Push review branch using your authenticated Git credentials');a=p.parse_args()
    try:print(json.dumps(import_source(ROOT,a.checkout,push=a.push),indent=2))
    except subprocess.CalledProcessError as e:
        print('Git operation failed. Check your local Git authentication / user.name / user.email; nothing is force-pushed.',file=sys.stderr)
        print(e.stderr or str(e),file=sys.stderr);return 1
    except ValueError as e:print(e,file=sys.stderr);return 1
    if a.push:print('Open review: https://github.com/Fonterwastaken/otwarta-szkola/compare/main...release/skedio-v1.0-rc2?expand=1')
    return 0
if __name__=='__main__':raise SystemExit(main())
