"""After-training analysis of the opening and the two histories in the UI."""
import json
from pathlib import Path
import numpy as np
import torch
from .bluff import HANDS, PRIOR
from .policy import load_policy, infer_numpy

def examples(root=Path('results')):
    ids=[1118,1219]
    cases={}
    for line in (root/'bluff/full-17/games.jsonl').read_text().splitlines():
        g=json.loads(line)
        if g['game'] in ids:
            cases[g['game']]=g
    histories=[cases[i]['bids'][:3] for i in ids]
    hand=cases[ids[0]]['hands'][1]
    assert histories==[[17,23,24],[18,23,24]]
    assert hand==cases[ids[1]]['hands'][1]==[1,1,1,2,0,0]
    paths={f'{h}-{s}':root/f'{h}-{s}/final.pt' for s in [17,29,43] for h in ['full','two','last']}
    paths.update({f'full-17-s{s}':root/f'full-17/step{s}.pt' for s in [100,400,1200]})
    models={}
    for name,path in paths.items():
        model=load_policy(path)
        p,_=infer_numpy(model,HANDS,[[]]*len(PRIOR),[0]*len(PRIOR))
        mean=(p*PRIOR[:,None]).sum(0)
        assert abs(mean.sum()-1)<1e-6
        a=int(mean.argmax())
        idx=(a-1)%6
        empty=(HANDS[:,idx]==0)&(HANDS[:,0]==0)
        conditional=np.average(p[empty,a],weights=PRIOR[empty])
        assert abs(PRIOR[empty].sum()-((5 if idx==0 else 4)/6)**5)<1e-7
        decision,_=infer_numpy(model,[hand]*2,histories,[1,1])
        if model.config['history']!='full':
            assert np.allclose(decision[0],decision[1],atol=1e-7,rtol=0)
        models[name]=dict(opening=dict(a=a,f=idx+1,mean=float(mean[a]),empty=float(conditional)),
                          decisions=decision.tolist())
    return dict(rule='cancel',action_id='0 = challenge, (quantity - 1) * 6 + face = bid',
                opening='a = most probable first bid, f = its face, mean = P(a), empty = P(a | no f and no 1)',
                source_games=ids,hand_faces=[1,2,3,4,4],histories=histories,
                decisions='row per history, column per action_id; probabilities of actions, not wins',
                models=models)

if __name__=='__main__':
    torch.set_num_threads(1)
    data=examples()
    Path('results/policy_examples.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    for name,row in data['models'].items():
        print(name,row['opening'],[round(p[0],5) for p in row['decisions']])
