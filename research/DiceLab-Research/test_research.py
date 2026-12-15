import concurrent.futures as cf
import json
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch
from studio import EntryError, HERE, Study, connect, invoke
from adapter import loop

SIMPLE='def decide(o): return o["legal_actions"][0]'
OTHER='def decide(o): return 19 if 19 in o["legal_actions"] else 0'
LEARN=(HERE.parent/'DiceLab-Adaptive-v1/examples/learner.py').read_text()

class TestResearch(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=HERE/'qa')
        self.addCleanup(tmp.cleanup)
        self.s=Study('demo',HERE/'qa'/tmp.name,limit=300)
        self.code={'code': SIMPLE,'note':'对照'}
        self.job=dict(version=1,games=100,scenario='switch',batch=1)
        self.s.call('first','submit_strategy',self.code)
    def budget(self):
        return self.s.call('stat','get_budget',{})
    def test_dedupe(self):
        a=self.s.call('a','run_experiment',self.job)
        self.assertEqual(a,self.s.call('a','run_experiment',self.job))
        self.assertEqual(a,self.s.call('b','run_experiment',self.job))
        self.assertEqual(self.budget()['used'],100)
        with self.assertRaises(ValueError):
            self.s.call('a','run_experiment',dict(self.job,batch=2))
        self.assertEqual(self.s.call('duplicate','submit_strategy',self.code)['version'],1)
    def test_concurrent_reservation(self):
        def run(i):
            return invoke(self.s,dict(id='batch'+str(i),name='run_experiment',
                       arguments=dict(self.job,games=200,batch=i)))
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(run,[2,3]))
        self.assertEqual(sum(r['ok'] for r in replies),1)
        self.assertEqual(self.budget()['available'],100)
    def test_resume(self):
        play=self.s.simulate
        def partial(db,job):
            play(db,job,until=36)
            raise InterruptedError()
        with patch.object(self.s,'simulate',partial),self.assertRaises(InterruptedError):
            self.s.call('i','run_experiment',self.job)
        self.assertEqual(self.budget()['reserved'],100)
        with self.assertRaises(ValueError):
            self.s.call('no','run_experiment',dict(self.job,batch=2,games=300))
        self.s.call('i','run_experiment',self.job)
        self.assertEqual(self.budget()['reserved'],0)
        self.assertEqual(self.budget()['used'],100)
        self.assertEqual(self.s.export()['experiments'][0]['games'],100)
    def test_rejected_and_failed(self):
        with self.assertRaises(EntryError):
            self.s.call('broken','submit_strategy',dict(self.code,code='import os'))
        v=self.s.call('bad','submit_strategy',dict(self.code,code='def decide(o): return 999'))
        task=self.s.call('bad-run','run_experiment',dict(self.job,version=v['version']))
        self.assertEqual(task['status'],'failed')
        self.assertEqual(self.budget()['used'],100)
        with self.assertRaises(ValueError):
            self.s.call('bad-final','finalize_strategy',dict(version=2,experiment=task['experiment']))
    def test_late_invalid_tag(self):
        code=LEARN.replace('    seen = memory["seen"]','    if memory["recent"]:\n        return {"tag": -1}\n    seen = memory["seen"]')
        v=self.s.call('tag','submit_strategy',dict(self.code,code=code))
        task=self.s.call('bad-tag','run_experiment',dict(self.job,version=v['version']))
        self.assertEqual(task['status'],'failed')
        self.assertEqual(self.budget()['reserved'],0)

    def test_freeze(self):
        e=self.s.call('x','run_experiment',self.job)
        args=dict(version=1,experiment=e['experiment'])
        with self.assertRaises(ValueError):
            self.s.call('w','finalize_strategy',dict(args,version=2))
        done=self.s.call('y','finalize_strategy',args)
        self.assertTrue(done['replayed'])
        self.assertEqual(done,self.s.call('y','finalize_strategy',args))
        with self.assertRaises(ValueError):
            self.s.call('z','submit_strategy',dict(self.code,code=OTHER))
        self.assertEqual(self.budget()['final'],done)
    def test_mutation(self):
        self.s.call('job','run_experiment',self.job)
        with closing(connect(self.s.runfile('E0001'))) as db,db:
            db.execute('DELETE FROM games WHERE i=2')
        with self.assertRaises(ValueError):
            self.s.export()
    def test_call_loop(self):
        # Simulated transport only. The callbacks run real games and choose a version from feedback.
        def choose(messages,tools):
            prior=[json.loads(m['content']) for m in messages if m['role']=='tool']
            k=len(prior)
            if k==0:name,args='submit_strategy',dict(self.code,code='import os')
            elif k==1:
                self.assertFalse(prior[0]['ok'])
                name,args='run_experiment',self.job
            elif k==2:name,args='get_results',dict(experiment=prior[-1]['value']['experiment'])
            elif k==3:name,args='submit_strategy',dict(code=LEARN,note='改为学习')
            elif k==4:name,args='run_experiment',dict(self.job,version=prior[-1]['value']['version'])
            else:
                best=max([prior[1]['value'],prior[4]['value']],key=lambda row:row['wins'])
                name,args='finalize_strategy',dict(version=best['version'],experiment=best['experiment'])
            return {'tool_calls':[{'type':'function','id':'t'+str(k),'function':dict(name=name,arguments=json.dumps(args))}]}
        self.assertTrue(loop(self.s,choose)['final']['replayed'])
        self.assertEqual(self.budget()['used'],200)
    def test_unknown_fields(self):
        for bad in [dict(self.job,games=101),dict(self.job,version=True),dict(self.job,seed=1),dict(self.job,scenario='../no')]:
            self.assertFalse(invoke(self.s,dict(id='v',name='run_experiment',arguments=bad))['ok'])
        self.assertEqual(self.budget()['available'],300)

if __name__=='__main__':
    unittest.main(verbosity=2)
