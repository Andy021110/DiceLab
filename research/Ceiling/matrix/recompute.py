from pathlib import Path
import numpy as np
import itertools,json
here=Path(__file__).resolve().parent
import sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parents[1]/'RoundRobin'
def load(path):return json.loads((root/path).read_text())
d=load('scores.json'); ids=d['ids']; n=len(ids); assert n==16
data=np.concatenate([np.array(load(f'runs/{b:02d}.json')['scores'],int).reshape(120,20,2).sum(axis=2) for b in range(50)],axis=1)
A=np.full((n,n,1000),50)
for k,(i,j) in enumerate(itertools.combinations(range(n),2)):
 A[i,j,:]=data[k]; A[j,i,:]=100-data[k]
M=A.mean(axis=-1)
for i in d['pairs']:
 assert abs(M[ids.index(i['a']),ids.index(i['b'])]-i['pctA'])<1e-9
def describe(a):
 v=a.mean();r=a.std(ddof=1)*1.962341461/np.sqrt(len(a));return [round(float(x),6) for x in (v,v-r,v+r)]
def picks(X):return X.mean(axis=2).argmax(axis=0)
ix=np.arange(n)
s=M.mean(axis=1).argmax();g=M.min(axis=1).argmax()
pure=A[s,:,:].mean(axis=0)
oracle=A[picks(A),ix,:].mean(axis=0)
print('best pure vs 15',ids[s],describe(np.delete(A[s,:,:],s,axis=0).mean(axis=0)))
print('best pure vs 16',ids[s],describe(pure))
print('oracle',describe(oracle))
print('gain',describe(oracle-pure))
print('guard',ids[g],M[g,g],np.delete(M[g],g).min())
print('worst vs scout',ids[M[s].argmin()],M[s].min())
for i,j in enumerate(picks(A)):print(ids[i],ids[j],M[j,i])
print('uniform',A.mean())
for test in (slice(500,None),slice(None,500)):
 train=slice(None,500) if test.start else slice(500,None)
 B=A[:,:,train];C=A[:,:,test];h=B.mean(axis=(1,2)).argmax()
 print('test',test, 'choice',ids[h],describe(C[h].mean(axis=0)), 'oracle',describe(C[picks(B),ix,:].mean(axis=0)),'gain',describe((C[picks(B),ix,:]-C[h]).mean(axis=0)))
print('oracle except guard vs guard', max(np.delete(M[:,g],g)))
# Complementary direct comparison, no mirror or 50% imputation: fix the same 15 opponents as scout faced.
bench=ix[ix!=s]
def choose_no_mirror(Y):
 a=Y.mean(axis=2);np.fill_diagonal(a,-1)
 return a[:,bench].argmax(axis=0)
for train,test in ((slice(None),slice(None)),(slice(None,500),slice(500,None))):
 B=A[:,:,train]; C=A[:,:,test]
 idx=choose_no_mirror(B)
 base=C[s,bench,:].mean(axis=0)
 opt=C[idx,bench,:].mean(axis=0)
 print('15 original',test,'base',describe(base),'oracle',describe(opt),'gain',describe(opt-base))
