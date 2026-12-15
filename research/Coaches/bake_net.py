"""Publish the designated final GPU endpoint after a Python / browser parity check."""
import base64, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
from dicelab.policy import load_policy, infer_numpy

run=root/'research/Coach-T4/gpu'
cfg=json.loads((run/'config.json').read_text())
end=json.loads((run/'trace.jsonl').read_text().splitlines()[-1])
where=run/'final.pt'
assert end['step']==cfg['options']['steps'] and end['episodes']==end['step']*cfg['options']['batch']
gpu=cfg['launches'][-1]
assert gpu['device']=='cuda' and 'T4' in gpu['hw']
model=load_policy(where)
assert model.config==dict(history='full',mode='cancel',hidden=128,min_bid=3)
weights={k:base64.b64encode(t.numpy().astype('<f4').tobytes()).decode() for k,t in model.state_dict().items()}
rng=np.random.default_rng(64123)
hands=rng.integers(1,7,(240,5))
counts=np.array([np.bincount(hand,minlength=7)[1:] for hand in hands])
hist=[sorted(rng.choice(np.arange(13,61),i%7,replace=False).tolist()) for i in range(len(hands))]
seats=np.array([len(h)%2 for h in hist])
p,v=infer_numpy(model,counts,hist,seats)
script="""
global.window=global;
const [weights,hands,hist]=JSON.parse(require('fs').readFileSync(0,'utf-8'));
window.CoachNetWeights=weights;
require('./web/engine.js');
console.log(JSON.stringify(hands.map((hand,i)=>Dice.infer('coach-net',hand,hist[i],hist[i].length%2))));
"""
ys=json.loads(subprocess.check_output(['node','-e',script],cwd=root,
    input=json.dumps([weights,hands.tolist(),hist]).encode()))
p_err=float(np.max(abs(p-np.array([o['probs'] for o in ys]))))
v_err=float(np.max(abs(v-np.array([o['value'] for o in ys]))))
assert max(p_err,v_err)<3e-5, (p_err,v_err)
run_info=dict(hw=gpu['hw'],steps=end['step'],episodes=end['episodes'],elapsed=end['elapsed'],
              sha256=hashlib.sha256(where.read_bytes()).hexdigest(),positions=len(hands),
              max_prob_error=p_err,max_value_error=v_err)
print(run_info)
(root/'web/net-coach.js').write_text('window.CoachNetWeights='+json.dumps(weights)+';\nwindow.CoachRun='+json.dumps(run_info)+';\n')

