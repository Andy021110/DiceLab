"""Rebuild the round-robin matrix. Optionally audit the raw private transcripts."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

root = Path(__file__).resolve().parent
protocol = json.loads((root/'protocol.json').read_bytes())
sha = lambda data: hashlib.sha256(data).hexdigest()
seal = sha(json.dumps(protocol, separators=(',', ':')).encode())
ids = protocol['ids']
seed, series, size, chunk = (protocol[k] for k in ['seed','series','size','chunk'])
pairs = list(itertools.combinations(ids,2))
if not __debug__:
    raise RuntimeError('Audit requires assertions to be enabled.')
assert len(set(ids)) == len(ids) == 16 and (series,size,chunk)==(1000,100,20)
for relative,expected in protocol['sha256'].items():
    assert sha((root/relative).read_bytes()) == expected,relative


def decks(block):
    """Decode random bytes independently of Node. Index counts by active,face."""
    deck=[]
    for r in range(block*chunk,(block+1)*chunk):
        start=hashlib.shake_256(f'{seed}/{r}'.encode()).digest(1)[0]&1
        games=[]
        for g in range(size):
            b=hashlib.shake_256(f'{seed}/{r}/{g}'.encode()).digest(60)
            dice=[v%6 for v in b if v<252][:10]
            assert len(dice)==10
            count=[dice.count(face) for face in range(6)]
            wild=[n+count[0] if i else n for i,n in enumerate(count)]
            games.append(((start+g)&1,count,wild))
        deck.append(games)
    return deck


def verify_transcript(record,folder):
    """Check the public action sequence and terminal outcome of every game."""
    block=record['block']
    raw=(folder/f'{block:02}.bin').read_bytes()
    assert sha(raw)==record['transcript']
    deck=decks(block)
    pos=0
    for i,(a,b) in enumerate(pairs):
        observed=[]
        adaptive_a=a in ('coach-scout','coach-read')
        adaptive_b=b in ('coach-scout','coach-read')
        for games in deck:
            tally=[0,0]
            for g,(seat,count,wild) in enumerate(games):
                ap,bp=raw[pos],raw[pos+1]
                assert ap<30 and bp<30
                assert (adaptive_a or ap==0) and (adaptive_b or bp==0)
                if g==32:
                    fixed_a,fixed_b=ap,bp
                elif g>32:
                    assert (a!='coach-scout' or ap==fixed_a) and (b!='coach-scout' or bp==fixed_b)
                pos+=2
                first=pos
                last=12
                active=wild
                while raw[pos]:
                    action=raw[pos]
                    assert last<action<=60
                    if action%6==1:
                        active=count
                    last=action
                    pos+=1
                assert pos>first
                opener=(pos-first)&1
                bidder_wins=active[(last-1)%6]>=(last+5)//6
                won_a=(opener ^ bidder_wins)==seat
                assert raw[pos+1]==won_a
                tally[seat]+=won_a
                pos+=2
            observed.extend(tally)
        assert observed==record['scores'][i],(block,a,b)
    assert pos==len(raw)


def interval(wins,denom):
    # The same random inputs are shared across the 120 pairings. Average by
    # series index first; different games within an adaptive series are dependent.
    assert len(wins)==series
    avg=sum(wins)/(series*denom)
    half=1.962341461*statistics.stdev(wins)/(denom*math.sqrt(series))
    return tuple(round(100*x,6) for x in (avg,max(0,avg-half),min(1,avg+half)))


def load_scores(audit):
    result=[[] for _ in pairs]
    block_hashes={}
    for block in range(series//chunk):
        record_path=root/'runs'/f'{block:02}.json'
        data=record_path.read_bytes()
        block_hashes[str(record_path.relative_to(root).as_posix())]=sha(data)
        record=json.loads(data)
        assert record['block']==block and record['seal']==seal
        assert len(record['scores'])==len(pairs)
        assert len(bytes.fromhex(record['transcript']))==32
        if audit:
            verify_transcript(record,audit)
            if (block+1)%5==0:
                print('Audited', (block+1)*chunk*size*len(pairs), 'games',flush=True)
        for out,entry in zip(result,record['scores']):
            assert len(entry)==2*chunk and all(type(x) is int and 0<=x<=size//2 for x in entry)
            out.extend(entry)
    return result,block_hashes


def summarize(results):
    baseline={r['id']:r['pct'] for r in json.loads((root.parent/'Levels/scores.json').read_bytes())['rows']}
    assert baseline.keys()==set(ids)
    games=series*size
    head=[]
    totals={id:[0]*series for id in ids}
    for (a,b),parts in zip(pairs,results):
        first,second=parts[::2],parts[1::2]
        wins=[x+y for x,y in zip(first,second)]
        for r,w in enumerate(wins):
            totals[a][r]+=w
            totals[b][r]+=size-w
        pct,lo,hi=interval(wins,size)
        head.append(dict(a=a,b=b,winsA=sum(wins),winsB=games-sum(wins),games=games,
                         firstWinsA=sum(first),secondWinsA=sum(second),pctA=pct,loA=lo,hiA=hi))
    rows=[]
    for id,parts in totals.items():
        pct,lo,hi=interval(parts,size*(len(ids)-1))
        rows.append(dict(id=id,wins=sum(parts),games=games*(len(ids)-1),pct=pct,lo=lo,hi=hi,
                         baselinePct=baseline[id]))
    rows.sort(key=lambda r:-r['wins'])
    assert sum(r['wins'] for r in rows)==len(pairs)*games
    return dict(ids=ids,seed=seed,series=series,size=size,gamesPerPair=games,total=len(pairs)*games,rows=rows,pairs=head)


def write_or_match(rel,data):
    output=root/rel
    body=(json.dumps(data,indent=2)+'\n').encode()
    if output.exists():
        assert body==output.read_bytes(),rel+' differs'
    else:
        output.write_bytes(body)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audit-dir',type=Path,help='Check all games in the Node transcript directory')
    args=parser.parse_args()
    parts,digests=load_scores(args.audit_dir)
    board=summarize(parts)
    write_or_match('scores.json',board)
    for name in ['protocol.json','scores.json','../Levels/scores.json']:
        digests[name]=sha((root/name).read_bytes())
    write_or_match('manifest.json',digests)
    for r in board['rows']:
        print(r['id'],r['wins'],r['pct'],r['lo'],r['hi'])
    print('PASS',len(board['pairs']),'pairs',board['total'],'games')
