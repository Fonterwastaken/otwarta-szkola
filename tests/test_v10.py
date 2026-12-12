"""Independent solver and release/continuity regression tests."""
import importlib.util, unittest, tempfile, subprocess, shutil, os, json
from pathlib import Path
from seed import seed
from domain import validate_schedule
from benchmark import check
from server import Store, DomainError
ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(importlib.util.find_spec('scipy'),'SciPy alternative solver not installed')
class Milp(unittest.TestCase):
    def test_exact_constraints_and_lock(self):
        from solver_milp import solve_milp
        s=seed();t={x['id']:x for x in s['teachers']};r={x['id']:x for x in s['rooms']};lock=s['schedule'][0];blocked=[(lock['teacher_id'],(lock['day']+1)%5,lock['slot'])]
        res=solve_milp(s['requirements'],t,r,blocked,[lock],time_limit=15);self.assertEqual(res['status'],'feasible',res.get('reason'));self.assertEqual(check(res['lessons'],s['requirements'],t,r),[]);self.assertEqual(validate_schedule(res['lessons'],t,r,blocked),[]);self.assertTrue(any(all(x[k]==lock[k] for k in ('group_id','subject_id','teacher_id','day','slot','room_id')) for x in res['lessons']))
    def test_invalid_lock_and_unavailable(self):
        from solver_milp import solve_milp
        s=seed();t={x['id']:x for x in s['teachers']};r={x['id']:x for x in s['rooms']};lock=s['schedule'][0]
        self.assertEqual(solve_milp(s['requirements'],t,r,[(lock['teacher_id'],lock['day'],lock['slot'])],[lock])['status'],'infeasible')
        self.assertEqual(solve_milp(s['requirements'],t,r,locks=[lock,lock])['status'],'infeasible')

class Vault(unittest.TestCase):
    def test_encrypted_roundtrip_wrong_scope_password_and_tamper(self):
        result=subprocess.run(['node',str(ROOT/'tests/vault_smoke.js')],cwd=ROOT,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

class QuietHours(unittest.TestCase):
    def test_quiet_hours_preferences(self):
        with tempfile.TemporaryDirectory() as p:
            store=Store(str(Path(p)/'data.sqlite'));store.change('student','preferences',{'theme':'light','quiet_start':'22:00','quiet_end':'07:00'});pref=store.get()['preferences']['student'];self.assertEqual((pref['quiet_start'],pref['quiet_end']),('22:00','07:00'))
            with self.assertRaises(DomainError):store.change('student','preferences',{'quiet_start':'25:00','quiet_end':'07:00'})
            with self.assertRaises(DomainError):store.change('student','preferences',{'quiet_start':'22:00','quiet_end':''})

@unittest.skipUnless(shutil.which('nginx') and shutil.which('openssl'),'Nginx/OpenSSL required for actual TLS smoke')
class TLS(unittest.TestCase):
    def test_https_reverse_proxy_and_security_headers(self):
        from tls_smoke import run
        result=run();self.assertTrue(result['certificate_verified']);self.assertTrue(result['logout_revokes_session']);self.assertFalse(result['public_hosting'])
