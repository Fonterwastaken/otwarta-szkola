import json,shutil,subprocess,tempfile,unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from seed import seed
from storage import upgrade
from server import projection

class Rendering(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Node not installed')
    def test_render_role_routes_and_empty_state(self):
        s=upgrade(seed());states=[projection(s,u) for u in s['users']]
        # Also render the empty new-year state. No real data is involved.
        for k in ('schedule','schedule_history','requirements','grades','lessons','assessments','groups','classifications'):s[k]=[]
        states.extend(projection(s,u) for u in s['users'])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'states.json';p.write_text(json.dumps(states,ensure_ascii=False),encoding='utf-8');r=subprocess.run(['node',str(ROOT/'tests/render_smoke.js'),str(p)],capture_output=True,text=True,timeout=30);self.assertEqual(r.returncode,0,r.stderr);print(r.stdout.strip())
