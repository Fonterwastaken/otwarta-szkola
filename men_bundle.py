"""Install reviewed MEN schema ZIP and produce a local integrity manifest.
This does not map Skedio records to MEN or certify legal compliance.
Only XML/XSD/XSL/XSLT files are accepted and no archive entry is executed.
"""
import argparse, hashlib, json, stat, zipfile
from pathlib import Path, PurePosixPath
MAX_FILES=300;MAX_BYTES=16*1024*1024

def sha(data):return hashlib.sha256(data).hexdigest()
def install(source,dest,expected):
    src=Path(source);out=Path(dest)
    if src.stat().st_size>MAX_BYTES or out.exists():raise ValueError('Invalid input or destination already exists')
    raw=src.read_bytes()
    if sha(raw)!=expected.lower():raise ValueError('ZIP checksum mismatch')
    files={};total=0
    with zipfile.ZipFile(src) as z:
        if len(z.infolist())>MAX_FILES:raise ValueError('Too many files')
        for info in z.infolist():
            name=PurePosixPath(info.filename)
            if name.is_absolute() or '..' in name.parts or '\\' in info.filename or ':' in info.filename or stat.S_ISLNK(info.external_attr>>16):raise ValueError('Unsafe archive entry')
            if info.is_dir():continue
            total+=info.file_size
            if total>MAX_BYTES:raise ValueError('Expanded archive too large')
            if name.suffix.lower() not in ('.xsd','.xml','.xsl','.xslt'):continue
            if str(name).casefold() in {k.casefold() for k in files}:raise ValueError('Duplicate file')
            files[str(name)]=z.read(info)
    if not any(k.lower().endswith('.xsd') for k in files):raise ValueError('No XSD found')
    out.mkdir(parents=True,exist_ok=False)
    for name,data in files.items():
        f=out/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
    manifest={'source_sha256':expected.lower(),'files':{k:sha(v) for k,v in files.items()},'mapping_verified':False};(out/'manifest.json').write_text(json.dumps(manifest,indent=2));return manifest

def verify(root):
    root=Path(root);manifest=json.loads((root/'manifest.json').read_text())
    for name,expected in manifest['files'].items():
        p=(root/name).resolve()
        if root.resolve() not in p.parents or sha(p.read_bytes())!=expected:raise ValueError('Schema file mismatch')
    return manifest
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('zip');p.add_argument('destination');p.add_argument('--sha256',required=True);a=p.parse_args();print(json.dumps(install(a.zip,a.destination,a.sha256),indent=2))
