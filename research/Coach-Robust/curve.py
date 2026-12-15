"""Summarize the selected run's pre-quantization checkpoints on a common paired batch."""
import csv,sys
from pathlib import Path
from audit import prepare,simulate,raw
from response import solve
if __name__=='__main__':
    prefix=Path(sys.argv[1])
    deals=prepare(5000,8234601)
    with prefix.with_suffix('.csv').open() as src:
        rows=list(csv.DictReader(src))
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['step','seconds','local_gap','attack','trust','normal','skeptic','fours'])
    for row in rows:
        data=raw(prefix.parent/(prefix.name+'-'+row['step']+'.raw'))
        wins=[simulate(data,rival,deals).mean() for rival in ['trust','normal','skeptic','fours']]
        writer.writerow([*row.values(),solve(data)['attack'],*wins])
