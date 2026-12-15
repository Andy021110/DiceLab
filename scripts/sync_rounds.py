"""Build the offline dashboard only from complete tournament results."""
from pathlib import Path
import json
import itertools

root = Path(__file__).resolve().parents[1]
d = json.loads((root/'research/RoundRobin/scores.json').read_bytes())
rows = {r['id']:r for r in d['rows']}
assert len(rows)==16 and set(rows)==set(d['ids'])
assert len(d['pairs'])==120 and d['total']==12_000_000
assert {frozenset((p['a'],p['b'])) for p in d['pairs']}=={frozenset(p) for p in itertools.combinations(rows,2)}
for p in d['pairs']:
    assert p['winsA']+p['winsB']==p['games']==100_000
    assert p['firstWinsA']+p['secondWinsA']==p['winsA']
for row in rows.values():
    assert row['games']==1_500_000
    assert sum(p['winsA'] if p['a']==row['id'] else p['winsB'] for p in d['pairs']
               if row['id'] in (p['a'],p['b']))==row['wins']
(root/'web/round-scores.js').write_text('window.RoundScores='+json.dumps(d,separators=(',',':'))+';\n')
