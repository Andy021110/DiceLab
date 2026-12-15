"""Rebuild the strategy viewer's supplemental data. No model weights are duplicated.

The offline release already includes web/lens-data.js. Recomputing the trial
uses the bundled paired data in results/strategy_trial (or pass its path).
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
from dicelab.bluff import HANDS, PRIOR, normalized_probs, support
from dicelab.policy import load_policy


def encode(a):
    return base64.b64encode(np.asarray(a, dtype=np.uint8).tobytes()).decode('ascii')


def build(pilot):
    torch.set_num_threads(1)
    raw = (LAB/'web/data.js').read_text().strip()
    models = json.loads(raw.removeprefix('window.LAB=').removesuffix(';'))['models']
    output = {'open': {}}
    # First bids have 48 possible values. Retain fine-grained probabilities
    # conditional on the number of matching dice, not only the marginal.
    for entry in models:
        name, _, step = entry['id'].partition('-s')
        model = load_policy(LAB/'results'/name/('step'+step+'.pt' if step else 'final.pt'))
        assert model.config['mode'] == 'cancel' and model.config['min_bid'] == 3
        p = normalized_probs(model, HANDS, [()] * len(HANDS), np.zeros(len(HANDS)))
        assert np.allclose(p.sum(1), 1) and not p[:, :13].any()
        by_face = []
        group_n = []
        for face in range(6):
            group = HANDS[:, face] + (HANDS[:, 0] if face else 0)
            group_n.append([round(7776*float(PRIOR[group == k].sum())) for k in range(6)])
            vals = [float(np.average(p[group == k, 13+face], weights=PRIOR[group == k]))
                    for k in range(6)]
            assert np.isclose(np.average(vals, weights=group_n[-1]), np.sum(PRIOR * p[:, 13+face]))
            by_face.append(vals)
        output['open'][entry['id']] = dict(p=(PRIOR[:, None] * p).sum(axis=0).tolist(), byFace=by_face)
    output['groupN'] = group_n

    data = json.loads((pilot/'results.json').read_text())
    for filename, digest in data['hashes'].items():
        assert hashlib.sha256((LAB/filename).read_bytes()).hexdigest() == digest
    assert data['chosen'] == {'face': 0, 'at_most': 0}, 'Update the viewer default if the chosen rule changes'
    n = data['games_per_rival']
    output['trial'] = trial = dict(n=n, chosen=data['chosen'], seed=data['seed'], rivals=[],
                                   development=data['development'][0]['n'])

    def faces(a):
        return np.repeat(np.tile(np.arange(1, 7), n), a.ravel()).reshape(n, 5)

    with np.load(pilot/'pairs.npz') as pairs:
        deck = np.column_stack([faces(pairs['first_hand']), faces(pairs['second_hand'])])
        assert deck.shape == (n, 10)
        trial['hands'] = encode(deck)
        for ref in data['tests']:
            name = ref['rival']
            first, old, new, hit = pairs[name].T
            assert np.all((first >= 13) & (first <= 60))
            expected = ((first <= 18) &
                        (support(pairs['second_hand'], True)[np.arange(n), (first-1) % 6] == 0))
            assert np.array_equal(expected, hit)
            total = support(pairs['first_hand'], True) + support(pairs['second_hand'], True)
            actual = total[np.arange(n), (first-1) % 6]
            assert np.array_equal(new, np.where(hit, actual < 3, old))
            assert int(new.sum())-int(old.sum()) == ref['net']
            assert np.isin(old, [0,1]).all()
            trial['rivals'].append(dict(name=name, rows=encode(np.column_stack([first, old]))))
    payload = json.dumps(output, separators=(',', ':'), allow_nan=False)
    (LAB/'web/lens-data.js').write_text('window.LensData='+payload+';\n')
    print('Strategy viewer:', len(models), 'models,', n, 'paired hands,', len(payload), 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, default=LAB/'results/strategy_trial')
    build(parser.parse_args().pilot)

