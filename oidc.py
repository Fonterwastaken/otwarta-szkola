"""Optional OIDC authorization-code + PKCE adapter for a configured trusted IdP.
Only pre-provisioned identities are accepted. No claim-derived roles or JIT accounts.
All deployments remain synthetic until separately approved.
"""
import base64, hashlib, hmac, json, os, secrets, time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

class OIDCError(ValueError): pass

def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def token(): return secrets.token_urlsafe(32)
def https(value):
    p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.fragment:raise OIDCError('HTTPS required')
    return value

class OIDC:
    def __init__(self,issuer,client_id,secret,redirect_uri,authorization_endpoint,token_endpoint,jwks_uri,staff_acr=()):
        self.issuer=https(issuer);self.client_id=client_id;self.secret=secret;self.redirect_uri=https(redirect_uri);self.authorization_endpoint=https(authorization_endpoint);self.token_endpoint=https(token_endpoint);self.jwks_uri=https(jwks_uri);self.staff_acr=set(staff_acr)
        if not client_id or not secret or not self.staff_acr:raise OIDCError('Configure client and staff MFA ACR')
    @classmethod
    def from_env(cls):
        return cls(*(os.environ['SKEDIO_OIDC_'+k] for k in ('ISSUER','CLIENT_ID','CLIENT_SECRET','REDIRECT_URI','AUTHORIZATION_ENDPOINT','TOKEN_ENDPOINT','JWKS_URI')),staff_acr=os.environ['SKEDIO_OIDC_STAFF_ACR'].split(','))
    def start(self,store,tenant):
        state,nonce,verifier,browser=token(),token(),token(),token()
        with store.connect() as c:
            store.sql(c,'DELETE FROM oidc_flows WHERE expires<=?',(int(time.time()),))
            store.sql(c,'INSERT INTO oidc_flows VALUES (?,?,?,?,?,?)',(digest(state),digest(browser),tenant,nonce,verifier,int(time.time())+300))
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        q=urlencode({'response_type':'code','client_id':self.client_id,'redirect_uri':self.redirect_uri,'scope':'openid','state':state,'nonce':nonce,'code_challenge':challenge,'code_challenge_method':'S256','acr_values':' '.join(sorted(self.staff_acr))})
        return self.authorization_endpoint+('&' if '?' in self.authorization_endpoint else '?')+q,browser
    def consume(self,store,state,browser):
        if not state or not browser:raise OIDCError('Missing flow')
        with store.connect() as c:
            row=store.sql(c,'DELETE FROM oidc_flows WHERE state_hash=? AND browser_hash=? AND expires>? RETURNING tenant,nonce,verifier',(digest(state),digest(browser),int(time.time()))).fetchone()
        if not row:raise OIDCError('Expired or mismatched flow')
        return row
    def exchange(self,code,verifier):
        if not code:raise OIDCError('Missing authorization code')
        body=urlencode({'grant_type':'authorization_code','code':code,'redirect_uri':self.redirect_uri,'code_verifier':verifier,'client_id':self.client_id}).encode()
        credentials=base64.b64encode((self.client_id+':'+self.secret).encode()).decode()
        with urlopen(Request(self.token_endpoint,data=body,headers={'Content-Type':'application/x-www-form-urlencoded','Authorization':'Basic '+credentials}),timeout=10) as r:
            result=json.loads(r.read(1024*1024))
        return result['id_token']
    def validate_token(self,encoded,nonce,key=None):
        import jwt
        if key is None:key=jwt.PyJWKClient(self.jwks_uri,timeout=10).get_signing_key_from_jwt(encoded).key
        claims=jwt.decode(encoded,key,algorithms=['RS256','ES256'],audience=self.client_id,issuer=self.issuer,options={'require':['exp','iat','iss','aud','sub','nonce']},leeway=15)
        if not isinstance(claims['sub'],str) or not claims['sub'] or not isinstance(claims['nonce'],str) or not hmac.compare_digest(claims['nonce'],nonce):raise OIDCError('Invalid subject or nonce')
        aud=claims['aud'];azp=claims.get('azp')
        if (isinstance(aud,list) and len(aud)>1 and azp!=self.client_id) or (azp is not None and azp!=self.client_id):raise OIDCError('Invalid authorized party')
        return claims
    def resolve(self,store,tenant,claims):
        state=store.get(tenant);matches=[u for u in state['users'] if u.get('oidc_issuer')==self.issuer and u.get('oidc_sub')==claims['sub'] and u.get('active',True)]
        if len(matches)!=1:raise OIDCError('Identity not provisioned')
        user=matches[0]
        if user['role'] not in ('student','parent') and claims.get('acr') not in self.staff_acr:raise OIDCError('Staff MFA required')
        return user
