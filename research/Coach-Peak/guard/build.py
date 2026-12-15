"""Compile a standalone browser response and replay it against the original Guard."""
import argparse
import base64
import hashlib
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
GUARD = HERE.parents[1] / 'Ceiling' / 'guard'
CHUNKS = range(0,252,42)
def build_graph(tmp, workers):
    body = (GUARD/'bound.cpp').read_text().split('int main(')[0]
    (tmp/'solver.hpp').write_text(body)
    subprocess.run([os.getenv('CXX','c++'),'-O3','-std=c++17','-I',str(tmp),
                    str(HERE/'export.cpp'),'-o',str(tmp/'export')],check=True)
    def chunk(i):
        with (tmp/f'chunk{i}').open('w') as out:
            subprocess.run([str(tmp/'export'),str(tmp/'browser'),str(i),str(i+42),'20000000'],
                           stdout=out,check=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(chunk,CHUNKS))

def pack(tmp):
    ids, roots = {}, []
    visits=0
    for i in CHUNKS:
        local, chunk = [], []
        for line in (tmp/f'chunk{i}').read_text().splitlines():
            if line.startswith('r '):
                idx,a,b,count=map(int,line.split()[1:5])
                assert idx*2==len(roots)+len(chunk)
                chunk.extend([a,b])
            else:
                assert line.startswith('d ')
                a,*pairs=map(int,line.split()[1:])
                shape=(max(0,a),*pairs[::2])
                kids=tuple(local[k] for k in pairs[1::2])
                local.append(ids.setdefault((shape,kids),len(ids)))
        roots.extend(local[k] for k in chunk)
        visits+=count
    assert len(roots)==504
    shapes=Counter(s for s,_ in ids)
    references=Counter(roots)
    for _,kids in ids:
        references.update(kids)
    nodes=[k for k,_ in references.most_common()]
    assert len(nodes)==len(ids)
    node_idx={k:i for i,k in enumerate(nodes)}
    shape_idx={s:i for i,(s,_) in enumerate(shapes.most_common())}
    edges=sum(len(kids) for _,kids in ids)
    raw=bytearray()
    def add(k):
        assert k>=0
        while k>=128:
            raw.append(128|k&127)
            k>>=7
        raw.append(k)
    for x in [len(ids),len(shapes),edges]:
        add(x)
    for k in roots:
        add(node_idx[k])
    for shape in shape_idx:
        add(len(shape))
        for x in shape:
            add(x)
    keys=list(ids)
    for k in nodes:
        shape,kids=keys[k]
        add(shape_idx[shape])
        for child in kids:
            add(node_idx[child])
    source=(HERE/'runtime.js.in').read_text().replace('@@TABLE@@',base64.b64encode(raw).decode())
    (tmp/'peak-guard.js').write_text(source)
    return dict(roots=len(roots),nodes=len(nodes),edges=edges,shapes=len(shapes),visits=visits,
                bytes=len(source.encode()),sha256=hashlib.sha256(source.encode()).hexdigest())

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,default=4,choices=range(1,7))
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        subprocess.run(['node',str(GUARD/'export.cjs'),str(tmp/'browser'),'browser'],check=True)
        ref=json.loads((GUARD/'scores.json').read_text())
        assert hashlib.sha256((tmp/'browser').read_bytes()).hexdigest()==ref['browserTableHash']
        build_graph(tmp,args.workers)
        report=pack(tmp)
        print(report,flush=True)
        report['replay']=json.loads(subprocess.check_output(['node',str(HERE/'replay.cjs'),str(tmp)]))
        (tmp/'scores.json').write_text(json.dumps(report,indent=2)+'\n')
        for name in ['scores.json','peak-guard.js']:
            if args.write:
                (HERE/name).write_bytes((tmp/name).read_bytes())
            else:
                assert (HERE/name).read_bytes()==(tmp/name).read_bytes()
        print(report['replay']['balanced'])
if __name__=='__main__':
    main()
