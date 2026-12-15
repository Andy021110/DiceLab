"""Exploratory paired self-play: does bidding on one occur often enough to separate the rules?"""
from pathlib import Path
import torch, json, numpy as np
from dicelab.arena import rollout,deal
from dicelab.policy import load_policy
from dicelab.bluff import PRIOR,HANDS,normalized_probs

def self_play(model,hands,u,mode):
    model.config['mode']=mode
    n=len(hands)
    w,t,data=rollout(model,None,hands,torch.zeros(n,dtype=torch.long),mode=mode,collect=True,uniforms=u)
    actions=data[3]
    start=0
    sequences=torch.zeros((n,49),dtype=torch.int8)
    for i in range(int(t.max())):
        alive=t>i
        size=int(alive.sum())
        sequences[alive,i]=actions[start:start+size].to(torch.int8)
        start+=size
    assert start==len(actions)
    return w.numpy(),sequences.numpy()

def run(root=Path('results/gpu'),batch=2048,count=50,seed=8316421):
    torch.set_num_threads(1)
    modes=['cancel','always']
    trials=count*batch
    output={'seed':seed,'trials_per_policy_per_mode':trials,'batch':batch,'count':count,'result':[]}
    paired={}
    for name in ('always-17','full-17','none-17'):
        f=root/name/'final.pt'
        if not f.is_file():
            continue
        m=load_policy(f)
        origin=m.config['mode']
        p=normalized_probs(m,HANDS,[tuple()]*252,np.zeros(252))
        opening=np.einsum("i,ij->j",PRIOR,p)
        assert np.isfinite(opening).all() and np.isclose(opening.sum(),1.)
        row={'trained_mode':origin,'snapshot':name,'opening_1_native':float(opening[1::6].sum()),'most_likely_action_native':int(np.argmax(opening)),'most_likely_prob_native':float(opening.max())}
        gen=torch.Generator().manual_seed(seed)
        pairs=[]
        for k in range(count):
            h=deal(batch,'cpu',gen)
            u=torch.rand((49,batch),generator=gen)
            (wc,sc),(wa,sa)=[self_play(m,h,u,mode) for mode in modes]
            hit=(sc%6==1).any(1)
            changed=(sc!=sa).any(1)
            flip=wc!=wa
            assert np.array_equal(hit,(sa%6==1).any(1))
            assert not ((flip|changed)&~hit).any()
            pairs.append(np.column_stack([hit,changed,flip,wc>0,wa>0]))
        paired[name]=np.concatenate(pairs,axis=0)
        row.update(dict(zip(('triggered','action_changed','winner_changed','cancel_seat0_wins','always_seat0_wins'),paired[name].sum(0).tolist())))
        print(row)
        output['result'].append(row)
    (root/'trigger.json').write_text(json.dumps(output,indent=2))
    np.savez_compressed(root/'trigger.npz',**paired)
if __name__=='__main__':run()
