"""Local password authentication for synthetic test deployments only."""
import hashlib,hmac,secrets

def password_record(password):
    if not isinstance(password,str) or not 12<=len(password)<=256:raise ValueError('Hasło: 12–256 znaków')
    salt=secrets.token_hex(16);return {'password_salt':salt,'password_hash':hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()}

def check_password(user,password):
    if not isinstance(password,str) or not 1<=len(password)<=256:return False
    salt=user.get('password_salt','00'*16);expected=user.get('password_hash','00'*64);actual=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
    return 'password_hash' in user and hmac.compare_digest(actual,expected)
