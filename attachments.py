"""Bounded attachment handling. Binary support is fail-closed and opt-in.
A clean ClamAV result is required; this is not a production quarantine/object store.
"""
import base64,binascii,hashlib,io,os,shutil,subprocess,tempfile,zipfile
from pathlib import PurePosixPath
MAX_BYTES=64*1024
MAX_BINARY=200*1024
TYPES={'.pdf':'application/pdf','.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}

def binary_enabled():return os.environ.get('SKEDIO_SCAN_BINARY')=='1' and bool(shutil.which('clamscan'))

def scan(blob):
    from server import require
    require(binary_enabled(),'Załączniki binarne wymagają aktywnego skanera')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=os.path.join(tmp,'upload');open(path,'wb').write(blob)
            result=subprocess.run(['clamscan','--no-summary','--stdout',path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,check=False)
        require(result.returncode==0,'Skaner odrzucił plik lub jest niedostępny')
    except (OSError,subprocess.TimeoutExpired):require(False,'Skaner niedostępny')

def validate_binary(ext,blob):
    from server import require
    if ext=='.pdf':require(blob.startswith(b'%PDF-') and b'%%EOF' in blob[-1024:],'Nieprawidłowy PDF');return
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            infos=z.infolist();names={x.filename for x in infos};require(len(infos)==len(names) and len(infos)<=200 and sum(x.file_size for x in infos)<=4*1024*1024,'Niedozwolony rozmiar archiwum');require('[Content_Types].xml' in names and ('word/document.xml' if ext=='.docx' else 'xl/workbook.xml') in names,'Niezgodny typ dokumentu')
            for i in infos:
                n=i.filename.lower();p=PurePosixPath(n);require(not p.is_absolute() and '..' not in p.parts and '\\' not in n and not i.flag_bits&1 and not any(x in n for x in ('vbaproject','/embeddings/','/activex/')) and not n.endswith(('.exe','.dll','.js','.bin','.vbs')),'Niedozwolona zawartość dokumentu')
            require(z.testzip() is None,'Uszkodzone archiwum')
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError):require(False,'Nieprawidłowy dokument Office')

def add_attachments(s,message,rows):
    from server import require,uid
    require(isinstance(rows,list) and len(rows)<=3 and all(isinstance(x,dict) for x in rows),'Maksymalnie 3 załączniki')
    require(len(s['message_attachments'])+len(rows)<=300,'Limit załączników demonstracji')
    for item in rows:
        name=item.get('name');raw=item.get('data')
        require(isinstance(name,str) and 0<len(name)<=100 and '/' not in name and '\\' not in name and all(ord(x)>=32 and ord(x)!=127 for x in name),'Nieprawidłowa nazwa pliku')
        ext=os.path.splitext(name)[1].lower();require(ext=='.txt' or ext in TYPES,'Wybierz plik TXT, PDF, DOCX lub XLSX');limit=MAX_BYTES if ext=='.txt' else MAX_BINARY
        require(isinstance(raw,str) and len(raw)<=((limit+2)//3)*4,'Załącznik za duży')
        try:blob=base64.b64decode(raw,validate=True)
        except (ValueError,binascii.Error):require(False,'Nieprawidłowy załącznik')
        require(0<len(blob)<=limit,'Nieprawidłowy rozmiar pliku')
        if ext=='.txt':
            try:text=blob.decode('utf-8')
            except UnicodeError:require(False,'Załącznik musi być tekstem UTF-8')
            require(all(ord(x)>=32 or x in '\n\r\t' for x in text),'Nieprawidłowy plik tekstowy');mime='text/plain';scanned=False
        else:validate_binary(ext,blob);scan(blob);mime=TYPES[ext];scanned=True
        require(sum(x['size'] for x in s['message_attachments'])+len(blob)<=1024*1024,'Limit pamięci załączników demonstracji')
        s['message_attachments'].append({'id':uid(),'message_id':message['id'],'name':name,'size':len(blob),'sha256':hashlib.sha256(blob).hexdigest(),'data':base64.b64encode(blob).decode('ascii'),'mime':mime,'scanned':scanned})

def project_attachments(s,messages):
    ids={m['id'] for m in messages}
    return [{k:v for k,v in x.items() if k!='data'} for x in s['message_attachments'] if x['message_id'] in ids]

def download_attachment(s,u,id):
    from server import require,find
    x=find(s['message_attachments'],id);m=find(s['messages'],x['message_id']);require(u['id']==m['from'] or u['id'] in m['to']);blob=base64.b64decode(x['data']);require(hashlib.sha256(blob).hexdigest()==x['sha256'],'Uszkodzony załącznik');result={'name':x['name'],'sha256':x['sha256']}
    if x.get('mime','text/plain')=='text/plain':return {**result,'text':blob.decode('utf-8')}
    require(x.get('scanned') is True,'Plik nie został sprawdzony');return {**result,'data':x['data'],'mime':'application/octet-stream'}
