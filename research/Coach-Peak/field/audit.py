"""Independent check on score intervals, dice, legal moves and final outcomes."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import statistics

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('transcripts', type=Path, nargs='?', help='Optional DICE_FIELD_AUDIT directory')
parser.add_argument('--trial', action='store_true', help='Check a non-scoring smoke or pilot run')
parser.add_argument('--group', choices=['history','fresh'], default='')
args = parser.parse_args()
if not __debug__:
    raise RuntimeError('Run with assertions enabled')
if args.trial and args.transcripts is None:
    parser.error('--trial needs transcripts')
folder = args.transcripts if args.trial else root / args.group
records = (folder/'records.json').read_bytes()
scores = json.loads((folder/'scores.json').read_bytes())
assert scores['recordsSHA256'] == hashlib.sha256(records).hexdigest()
rec = json.loads(records)
protocol = rec['protocol']
ids, count = protocol['ids'], protocol['decks']
assert len(set(ids)) == {'':16,'fresh':3,'history':5}[args.group]
assert protocol['size'] == 100 and protocol['orientations'] == 2
if not args.trial:
    assert count == 128 and protocol['seed'] == 'DiceLab/field-1/'+(args.group or 'evaluation')
    assert (protocol['oldId'],protocol['newId']) == ('coach-scout','coach-peak')
for name, expect in protocol['sha256'].items():
    assert expect == hashlib.sha256((root/name).read_bytes()).hexdigest(), name

def deal(i):
    salt = (protocol['seed']+'/'+str(i)).encode()
    start = hashlib.shake_256(salt).digest(1)[0] % 2
    for g in range(100):
        data = hashlib.shake_256(salt + b'/' + str(g).encode()).digest(60)
        dice = [1 + b % 6 for b in data if b < 252][:10]
        assert len(dice) == 10
        yield start ^ (g%2), [dice.count(n) for n in range(7)]

def verify(match, data, decks):
    """Recompute each result using all ten dice and public bid history."""
    assert match['traceSHA256'] == hashlib.sha256(data).hexdigest()
    i = 0
    for d, games in enumerate(decks):
        for flip in range(2):
            wins = [0,0,0,0]
            for g, (base, freq) in enumerate(games):
                begin = i
                while data[i]:
                    i += 1
                bids = data[begin:i]
                assert bids and 13 <= bids[0] and bids[-1] <= 60
                assert all(a < b for a,b in zip(bids,bids[1:]))
                qty, f = divmod(bids[-1]-1,6)
                available = freq[f+1]
                if not any(a%6 == 1 for a in bids):
                    available += freq[1]
                last_bidder = (len(bids)-1)%2
                winner = last_bidder if available >= qty+1 else 1-last_bidder
                seat = base ^ flip
                assert data[i+1] == int(winner==seat)
                wins[seat + 2*int(g>=32)] += int(winner==seat)
                i += 2
            assert wins == match['results'][d][flip]
    assert i == len(data) == match['actions']+count*200

if args.transcripts:
    decks = [list(deal(i)) for i in range(count)]
    for a, version in [(protocol['oldId'],'before'),(protocol['newId'],'after')]:
        for b in ids:
            verify(rec['matches'][b][version], (args.transcripts/f'{a}_{b}.bin').read_bytes(), decks)

def check(stored,subset,mask=(0,1,2,3)):
    n = len(subset)*2*sum([16,16,34,34][j] for j in mask)
    assert stored['gamesPerPlayer'] == n*count
    def rates(version):
        return [sum(row[j] for id_ in subset
                    for row in rec['matches'][id_][version]['results'][d]
                    for j in mask)
                for d in range(count)]
    before, after = rates('before'), rates('after')
    for field, sample in [('before',before), ('after',after), ('gain',[b-a for a,b in zip(before,after)])]:
        if field != 'gain':
            assert stored[field]['wins'] == sum(sample)
        avg = statistics.mean(sample)*100/n
        t = {4:3.182447,12:2.200985,128:1.97882}[count]
        half = t*statistics.stdev(sample)*100/(n*math.sqrt(count))
        for key,value in [('lo',avg-half),('pct',avg),('hi',avg+half)]:
            assert abs(value-stored[field][key]) < 0.000000501

check(scores['all'],ids)
if not args.group:
    check(scores['withoutScout'],[p for p in ids if p!='coach-scout'])
for phase, mask in [('first32',(0,1)),('last68',(2,3)),('opening',(0,2)),('replying',(1,3))]:
    check(scores[phase],ids,mask)
for p,row in zip(ids,scores['byOpponent']):
    assert p == row['opponent']
    check(row,[p])
    check(row['first32'],[p],(0,1))
    check(row['last68'],[p],(2,3))
assert scores['totalGames'] == count*200*2*len(ids)
print('PASS Python score intervals, source hashes, ' +
      ('dice, legal bids & outcomes' if args.transcripts else 'no transcript audit') +
      f' ({scores["totalGames"]} games)')
