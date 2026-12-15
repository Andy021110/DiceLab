"""Small multiplayer rules check. These seats use fixed heuristics, not learned policies."""
from .game import Game, Rules, heuristic
from pathlib import Path
import numpy as np
import json, random, gzip

def run(path='results/multiplayer',seed=8309,tables=300):
    root=Path(path)
    root.mkdir(exist_ok=True,parents=True)
    rng=random.Random(seed)
    results=[]
    with gzip.open(root/'tables.jsonl.gz','wt') as log:
        for players in (3,4,5,6):
            r=Rules(players=players,min_bid=players+1)
            thresholds=[.23,.5,.69]+[.5]*(players-3)
            scores=[]
            for k in range(tables):
                hands=Game(r,rng=rng).hands
                runs=[]
                for shift in range(players):
                    g=Game(r,hands)
                    while g.rewards is None:
                        g.step(heuristic(g.observe(),r,thresholds[(g.seat+shift)%players]))
                    ret=np.roll(g.rewards,shift).tolist()
                    assert sum(ret)==0 and sum(abs(i) for i in ret)==2
                    runs.append(ret)
                    print(json.dumps([players,k,shift,hands,g.history,ret]),file=log)
                scores.append(runs)
            v=np.array(scores)
            results.append(dict(players=players,min_bid=r.min_bid,thresholds=thresholds,games=tables*players,
                net=v.mean((0,1)).tolist(),involved=(v!=0).mean((0,1)).tolist()))
    (root/'summary.json').write_text(json.dumps(dict(seed=seed,base_tables=tables,rows=results),indent=2))
if __name__=='__main__':run()
