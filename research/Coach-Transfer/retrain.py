"""Rebuild and compare in a temporary directory. Never writes into the frozen deployment."""
import hashlib,json,sys,subprocess,shutil,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
expect=json.loads((D/'freeze.json').read_text())['hashes']
for f,h in expect.items():
    if sha(D/f)!=h:raise ValueError('Frozen source changed: '+f)
with tempfile.TemporaryDirectory(dir=D) as scratch:
    root=Path(scratch);work=root/'research'/'Coach-Transfer';work.mkdir(parents=True)
    for name in ['web','dicelab','results','research/Coaches','research/Coach-Blind']:
        (root/name).symlink_to(D.parents[1]/name,target_is_directory=True)
    for f in ['fit.py','gate.py','runtime.js.in','run.cjs','styles.cjs','audit.cjs']:
        shutil.copyfile(D/f,work/f)
    for cmd in [['node','run.cjs','--open'],['node','run.cjs','--base'],[sys.executable,'-B','fit.py'],[sys.executable,'-B','gate.py'],['node','audit.cjs']]:
        subprocess.run(cmd,cwd=work,check=True)
    for f in ['transfer.js','examples.json','opening.json','selector.json','grid.json','development.json']:
        if sha(work/f)!=sha(D/f):raise ValueError('Rebuild differed: '+f)
        print('verified',f,sha(work/f))
