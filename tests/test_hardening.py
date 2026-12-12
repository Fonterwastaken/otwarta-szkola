import sys, tempfile, unittest, time, importlib.util, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, DomainError, find, projection
from oidc import OIDC, OIDCError
from domain import day_of

class Hardening(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=str(self.root/'test.sqlite');self.store=Store(self.db)
    def tearDown(self):self.tmp.cleanup()
    def test_persistent_session_mode_revocation(self):
        self.store.session_create('hash','demo','student',int(time.time())+600,mode='password')
        reopened=Store(self.db);self.assertEqual(reopened.session_get('hash','password'),('demo','student'));self.assertIsNone(reopened.session_get('hash','demo'))
        reopened.change('admin','set_account_active',{'id':'student','active':False});reopened.change('admin','set_account_active',{'id':'student','active':True});self.assertIsNone(reopened.session_get('hash','password'))
    def test_persistent_rate_limit(self):
        for _ in range(10):self.assertTrue(self.store.login_allowed('bucket'))
        self.assertFalse(Store(self.db).login_allowed('bucket'))
    def test_generation_is_readonly(self):
        rev=self.store.get()['revision'];self.store.change('director','generate_schedule',{});self.assertEqual(self.store.get()['revision'],rev)
    def test_archive_prevents_schedule_policy_mutation(self):
        self.store.change('director','archive_year',{})
        with self.assertRaises(DomainError):self.store.change('director','set_policy',{'profile':'liceum','max_assessments_per_day':2})
    def test_locked_lesson_cannot_move(self):
        s=self.store.get();used={x['plan_id'] for x in s['lessons']};p=next(x for x in s['schedule'] if x['id'] not in used);self.store.change('director','lock_lesson',{'id':p['id']})
        with self.assertRaisesRegex(DomainError,'odblokuj'):self.store.change('director','move_lesson',{'id':p['id'],'revision':self.store.get()['revision'],'day':p['day'],'slot':p['slot'],'room_id':p['room_id']})
    def adapter(self):return OIDC('https://id.example','skedio','secret','https://school.example/auth/callback','https://id.example/authorize','https://id.example/token','https://id.example/jwks',['mfa'])
    def test_oidc_flow_binding_and_replay(self):
        from urllib.parse import urlparse,parse_qs
        a=self.adapter();url,browser=a.start(self.store,'demo');q=parse_qs(urlparse(url).query);state=q['state'][0];self.assertEqual(q['code_challenge_method'],['S256'])
        with self.assertRaises(OIDCError):a.consume(self.store,state,'wrong')
        tenant,nonce,verifier=a.consume(self.store,state,browser);self.assertEqual(tenant,'demo');self.assertEqual(nonce,q['nonce'][0]);self.assertTrue(verifier)
        with self.assertRaises(OIDCError):a.consume(self.store,state,browser)
    def test_oidc_explicit_identity_and_mfa(self):
        a=self.adapter()
        with self.store.connect() as c:
            s=self.store.read(c,'demo');u=find(s['users'],'teacher');u.update(oidc_issuer=a.issuer,oidc_sub='verified');self.store.write(c,'demo',s)
        with self.assertRaises(OIDCError):a.resolve(self.store,'demo',{'sub':'verified'})
        self.assertEqual(a.resolve(self.store,'demo',{'sub':'verified','acr':'mfa','role':'admin'})['role'],'teacher')
        self.assertNotIn('oidc_sub',projection(self.store.get(),a.resolve(self.store,'demo',{'sub':'verified','acr':'mfa'}))['me'])
        with self.assertRaises(OIDCError):a.resolve(self.store,'demo',{'sub':'unknown','acr':'mfa'})
    @unittest.skipUnless(importlib.util.find_spec('jwt') and importlib.util.find_spec('cryptography'),'Install optional OIDC dependencies')
    def test_signed_oidc_claims(self):
        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa
        private=rsa.generate_private_key(public_exponent=65537,key_size=2048);a=self.adapter();now=int(time.time());claims={'sub':'verified','iss':a.issuer,'aud':a.client_id,'exp':now+60,'iat':now,'nonce':'n'}
        encode=lambda c:jwt.encode(c,private,algorithm='RS256');self.assertEqual(a.validate_token(encode(claims),'n',private.public_key())['sub'],'verified')
        for overrides in ({'aud':'wrong'},{'iss':'https://wrong.example'},{'exp':now-120},{'nonce':'wrong'}):
            with self.assertRaises((jwt.PyJWTError,OIDCError)):a.validate_token(encode({**claims,**overrides}),'n',private.public_key())
    @unittest.skipUnless(importlib.util.find_spec('cryptography'),'Install optional crypto dependency')
    def test_encrypted_restore_and_tamper(self):
        from ops import private_write,encrypt_backup,restore
        from cryptography.exceptions import InvalidTag
        import os
        k=self.root/'key';private_write(k,os.urandom(32));enc=self.root/'backup.enc';restored=self.root/'restored.sqlite';self.store.session_create('hash','demo','student',int(time.time())+600);encrypt_backup(self.db,enc,k);restore(enc,restored,k);self.assertEqual(Store(str(restored)).get()['grades'],self.store.get()['grades']);self.assertIsNone(Store(str(restored)).session_get('hash'));raw=enc.read_bytes();enc.write_bytes(raw[:-1]+bytes([raw[-1]^1]));target=self.root/'bad.sqlite'
        with self.assertRaises(InvalidTag):restore(enc,target,k)
        self.assertFalse(target.exists())

    def test_men_bundle_integrity_and_traversal(self):
        from men_bundle import install,verify,sha
        import zipfile
        z=self.root/'test.zip';target=self.root/'bundle'
        with zipfile.ZipFile(z,'w') as f:f.writestr('schema/test.xsd','<xsd/>')
        manifest=install(z,target,sha(z.read_bytes()));self.assertFalse(manifest['mapping_verified']);verify(target)
        (target/'schema/test.xsd').write_text('tampered')
        with self.assertRaises(ValueError):verify(target)
        with zipfile.ZipFile(z,'w') as f:f.writestr('../outside.xsd','bad')
        with self.assertRaises(ValueError):install(z,self.root/'bad',sha(z.read_bytes()))
        self.assertFalse((self.root/'outside.xsd').exists())

    def test_classification_stale_draft_rejected(self):
        d={'student_id':'s1','subject_id':'math','term':'annual','value':5,'published':False}
        self.store.change('teacher','classification',d)
        self.store.change('teacher','classification',{**d,'value':4,'version':1})
        with self.assertRaises(DomainError):self.store.change('teacher','classification',{**d,'published':True,'version':1})
        self.assertEqual(self.store.get()['classifications'][0]['value'],4)
