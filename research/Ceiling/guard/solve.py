"""C++17 bound computation with non-stochastic cross-checks. All work files are temporary."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
RESEARCH=HERE.parents[1]
MASS=(1<<48)*7776**2

def run(exe, table, workers, depth, tol):
    def job(a):
        command=[str(exe),str(table),str(depth),str(a),str(min(a+21,252)),str(tol)]
        text=subprocess.check_output(command,text=True)
        return [list(map(int,l.split())) for l in text.splitlines()]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows=sum(pool.map(job,range(0,252,21)),[])
    assert [r[0] for r in rows]==list(range(252)) and sum(r[1] for r in rows)==7776
    for r in rows:
        for i in (2,4):
            assert 0<=r[i]<=r[i+1]<=(1<<48)*7776
    totals=[sum(r[k]*r[1] for r in rows) for k in range(2,6)]
    def interval(l,h,denom):
        return dict(lower=str(l),upper=str(h),denominator=str(denom),
                    winRate=[l/denom,h/denom])
    return dict(depth=depth,tolerance=tol,
                first=interval(*totals[:2],MASS),second=interval(*totals[2:],MASS),
                balanced=interval(totals[0]+totals[2],totals[1]+totals[3],2*MASS),
                decisionsVisited=sum(r[-2] for r in rows))

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,default=4,choices=range(1,9))
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        assert __import__('sys').byteorder=='little'
        exe=tmp/'bound'
        exe32=tmp/'bound32'
        for command,den in ((exe,65535),(exe32,2**32)):
            subprocess.run([os.getenv('CXX','c++'),'-std=c++17','-O3',f'-DTABLE_D={den}ULL',str(HERE/'bound.cpp'),'-o',str(command)],check=True)
        for name in ('guard','wolf','browser'):
            subprocess.run(['node',str(HERE/'export.cjs'),str(tmp/name),name],check=True)
        scores={'tableHash':hashlib.sha256((tmp/'guard').read_bytes()).hexdigest()}
        # Verify each seat separately against the integer optimum of a different solver.
        check=run(exe,tmp/'wolf',args.workers,24,0)
        ref=json.loads((HERE.parent/'prob/scores-50.json').read_bytes())
        for seat in ('first','second'):
            v=check[seat]
            numerator=ref[seat]['wins']*int(v['denominator'])
            assert int(v['lower'])*ref[seat]['total']<=numerator<=int(v['upper'])*ref[seat]['total']
        scores['wolfCrossCheck']=check
        print('Wolf independent check passed',check['balanced']['winRate'],flush=True)
        guard=tmp/'guard'
        one=run(exe,guard,args.workers,0,0)
        rates=json.loads((RESEARCH/'Coach-Robust/exact.json').read_bytes())['one_raise_attack']
        for seat in ('first','second'):
            assert abs(one[seat]['winRate'][0]-rates['attack_'+seat])<1e-10
        scores['raiseOnceLowerBound']=one
        print('Restricted lower bound',one['balanced']['winRate'][0],flush=True)
        for tol in (20000000000,20000000):
            result=run(exe,guard,args.workers,24,tol)
            print('Unrestricted',tol,result['balanced']['winRate'],flush=True)
            scores['coarse' if tol>20000000 else 'full']=result
        for seat in ('first','second','balanced'):
            x,y=scores['coarse'][seat]['winRate']
            l,r=scores['full'][seat]['winRate']
            assert x<=r and l<=y and r-l<1e-7
        scores['browserTableHash']=hashlib.sha256((tmp/'browser').read_bytes()).hexdigest()
        scores['browser']=run(exe32,tmp/'browser',args.workers,24,20000000)
        print('Browser', scores['browser']['balanced']['winRate'],flush=True)
        for seat in ('first','second','balanced'):
            l,r=scores['browser'][seat]['winRate']
            assert r-l<1e-7 and abs(scores['full'][seat]['winRate'][0]-l)<1e-6
        path=HERE/'scores.json'
        if args.write:
            path.write_text(json.dumps(scores,indent=2)+'\n')
        else:
            assert json.loads(path.read_bytes())==scores
        print('PASS')
if __name__=='__main__':
    main()
