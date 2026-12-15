"""Verify all frozen training artifacts, raw score tables and report accounting."""
import json,hashlib
from pathlib import Path
import numpy as np
import torch
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    return json.loads(p.read_text())
r=Path('results')
assert digest(Path('docs/protocol.md'))==(r/'protocol.sha256').read_text().split()[0]
runs=sorted(r.glob('*-*/config.json'))+sorted(r.glob('gpu/*-*/config.json'))
assert len(runs)==12, runs
total=0
for p in runs:
    d=p.parent
    cfg=read(p)
    for key,sha in cfg['sources'].items():
        assert digest(Path('dicelab')/key)==sha,key
    trace=[json.loads(x) for x in (d/'trace.jsonl').read_text().splitlines()]
    assert [t['step'] for t in trace]==list(range(1,3001))
    assert all(np.isfinite(t[key]) for t in trace for key in ('seconds','sps','policy_loss','value_loss','entropy','score'))
    assert trace[-1]['episodes']==3072000
    total+=trace[-1]['episodes']
    states=[torch.load(d/name,weights_only=True,map_location='cpu') for name in ['step3000.pt','final.pt','resume.pt']]
    assert states[2]['step']==3000
    for k,t in states[1]['model'].items():
        assert torch.equal(t,states[0]['model'][k]) and torch.equal(t,states[2]['model'][k])
    print(d,trace[-1]['episodes'],round(trace[-1]['seconds'],2),cfg['hardware'])
report=read(r/'report.json')
assert total==report['trainGames']==36864000
assert len(report['gpu'])==3 and len(report['responses'])==9
assert len(report['bluff'])==3 and len(report['transfers'])==6
for section in ['eval','distinct']:
    data=read(r/section/'summary.json')
    arc=np.load(r/section/'paired.npz')
    for row in data['matches']:
        a=row['model']+'__'+row['opponent']
        win=arc[a]
        assert np.isclose(win.mean(),row['win']) and win.size==row['games']
        assert np.allclose(win.mean(0),[row['first'],row['second']])
        if row['opponent']=='prob':
            assert np.array_equal(win,arc[row['model']+'__trust'])
for section in ['full-17','full-29','full-43','pilot-full-17-step400']:
    info=read(r/'bluff'/section/'summary.json')
    assert digest(Path(info['args']['model']))==info['model_sha256']
    assert digest(Path('dicelab/bluff.py'))==info['source_sha256']
    assert digest(Path('docs/bluff.md'))==info['protocol_sha256']
assert digest(Path('dicelab/micro.py'))==read(r/'micro/summary.json')['sha256']
g=np.load(r/'gpu/rule-pairs.npz')
for row in read(r/'gpu/rule-eval.json')['rows']:
    key='__'.join(row[k] for k in ['train','mode','rival'])
    assert np.isclose(g[key].mean(),row['win'][0])
for row in read(r/'gpu/trigger.json')['result']:
    a=np.load(r/'gpu/trigger.npz')[row['snapshot']]
    assert np.array_equal(a.sum(0)[:3],[row[k] for k in ['triggered','action_changed','winner_changed']])
for p in [Path('研究报告.html'),Path('DiceLab.html')]:
    assert '__REPORT_DATA__' not in p.read_text() and '<script src=' not in p.read_text()
print('PASS',len(runs),'runs',total,'completed hands')
