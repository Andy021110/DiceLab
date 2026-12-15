"""One round of rule selection on post-game logs. No policy retraining or external API."""
import sys, hashlib, json, platform
from pathlib import Path
import numpy as np
import torch
HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0,str(BASE))
from dicelab.policy import load_policy
from dicelab.transfer import finish
from dicelab.bluff import support, normalized_probs, HANDS, PRIOR
from dicelab.evaluate import bounds

N, SEED = 30000, 821763
RIVALS = ['full-17','full-29','full-43']
FILES = [BASE/'results'/r/'final.pt' for r in RIVALS]
LOG = BASE/'results/bluff/full-17/games.jsonl'
def candidates():
    # Every rule only applies to the first response. A face of 0 matches any face.
    return [dict(face=f,at_most=k) for f in (1,2,3,4,5,6,0) for k in (0,1,2)]
def trigger(rule, opening, own):
    # Only visible information is used here. 'own' has six counts per row.
    idx=(opening-1)%6
    matches=support(own,True)[np.arange(len(idx)),idx]
    return ((opening>=13)&(opening<=18)&((rule['face']==0)|(idx+1==rule['face']))
            &(matches<=rule['at_most']))
def adjudicate(opening, hands):
    # Only for the referee, after a challenge.
    quantity=(opening+5)//6
    face=(opening-1)%6
    total=support(hands.sum(1),True)[np.arange(len(face)),face]
    return (total<quantity).astype(np.int8)
def score(rule,opening,hands,baseline):
    swap=trigger(rule,opening,hands[:,1])
    new=np.where(swap,adjudicate(opening,hands),baseline).astype(np.int8)
    delta=new-baseline
    return dict(rule=rule,n=len(delta),hits=int(swap.sum()),regressions=int((delta<0).sum()),
        improvements=int((delta>0).sum()),before=float(baseline.mean()),after=float(new.mean()),
        paired_delta=bounds(delta),net=int(delta.sum())),new
def select():
    games=[json.loads(line) for line in LOG.read_text().splitlines()]
    assert len(games)==5000 and all(g['game']==i for i,g in enumerate(games))
    opening=np.array([g['bids'][0] for g in games])
    hands=np.array([g['hands'] for g in games])
    baseline=np.array([g['winner'] for g in games],np.int8)
    board=[score(r,opening,hands,baseline)[0] for r in candidates()]
    board.sort(key=lambda a:-a['net'])
    assert board[0]['net']>0
    return board
def evaluate(opponent, defender, rule, arrays, name):
    # Use a fresh draw, no reusing old logs. Only the first action changes so
    # branches that don't challenge immediately have an identical continuation.
    ix,jx,u=arrays
    prob=normalized_probs(opponent,HANDS,[()]*len(HANDS),np.zeros(len(HANDS))) 
    cdf=prob.cumsum(1)
    cdf[:,-1]=1
    opening=(cdf[ix]<=u[:,:1]).sum(1)
    assert (opening>=13).all() and (opening<=60).all()
    hands=HANDS[np.column_stack([ix,jx])]
    baseline=[]
    for i in range(0,N,2048):
        sl=slice(i,i+2048)
        first,called=finish(opponent,defender,torch.from_numpy(hands[sl]).float(),
                       torch.from_numpy(opening[sl]).long(),torch.from_numpy(u[sl]))
        win=1-first.numpy().astype(np.int8)
        mask=called.numpy()
        assert np.array_equal(adjudicate(opening[sl],hands[sl])[mask],win[mask])
        baseline.append(win)
    baseline=np.concatenate(baseline)
    row,new=score(rule,opening,hands,baseline)
    row['rival']=name
    return row,np.column_stack((opening,baseline,new,trigger(rule,opening,hands[:,1]))).astype(np.int8)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
    torch.set_num_threads(1)
    board=select()
    chosen=board[0]['rule']
    data=dict(seed=SEED,games_per_rival=N,seat=1,chosen=chosen,development=board,tests=[],
              torch=torch.__version__,numpy=np.__version__,python=platform.python_version(),
              hashes={str(p.relative_to(BASE)):digest(p) for p in [*FILES,LOG]})
    rng=np.random.default_rng(SEED)
    ix,jx=rng.choice(len(HANDS),(2,N),p=PRIOR)
    u=rng.random((N,49),dtype=np.float32)
    raw=dict(first_hand=HANDS[ix],second_hand=HANDS[jx])
    defender=load_policy(FILES[0])
    print('development',board[0])
    for name,path in zip(RIVALS,FILES):
        row,raw[name]=evaluate(load_policy(path),defender,chosen,(ix,jx,u),name)
        data['tests'].append(row)
        print(name,row)
    np.savez_compressed(HERE/'pairs.npz',**raw)
    (HERE/'results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    run()
