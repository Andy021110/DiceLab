"""Independent acceptance checks. All new projects and matches use a temporary directory."""
import contextlib
import io
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import league
import entries
import season

ROOT=entries.ROOT
CARD=dict(schema='dicelab.card.1',name='只叫 4 个 1',version=2,
          card=dict(bid=19,threshold=.5,only=True),frozen=True)


class Acceptance(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp=Path(temp.name).resolve()
        self.card=self.tmp/'一张 策略卡.json'
        self.card.write_text(json.dumps(CARD,ensure_ascii=False))
        capture=contextlib.redirect_stdout(io.StringIO())
        capture.__enter__()
        self.addCleanup(capture.__exit__,None,None,None)

    def test_card(self):
        e,src=entries.import_card(self.card,self.tmp)
        self.assertEqual(e['cardVersion'],2)
        self.assertEqual(e['used'],100)
        self.assertEqual(entries.import_card(self.card,self.tmp),(e,src))
        self.assertNotIn(CARD['name'].encode(),src)
        for bad in [dict(CARD,frozen=False),dict(CARD,frozen=1),dict(CARD,code='untrusted text'),
                    dict(CARD,name='\n'),dict(CARD,version=True),
                    *[dict(CARD,card={**CARD['card'],**x}) for x in
                      [dict(bid=1),dict(bid=None),dict(bid=True),dict(threshold=True),
                       dict(threshold=2),dict(threshold=float('nan')),dict(only=0),
                       dict(bid='17'),dict(code='no')]]]:
            self.card.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                entries.import_card(self.card,self.tmp)
        self.card.write_text('{"a":1,"a":1}')
        with self.assertRaises(ValueError):
            entries.parse_card(self.card)

    def test_digest_source_and_job(self):
        s=entries.studio.Study('novice',self.tmp)
        s.call('g1','submit_strategy',dict(code='def decide(o): return 0 if o["history"] else 19',note='试投'))
        with self.assertRaisesRegex(ValueError,'没有定稿'):
            entries.frozen('novice',self.tmp)
        s.call('g2','run_experiment',dict(scenario='probability',games=100,batch=1,version=1))
        s.call('g3','finalize_strategy',dict(experiment='E0001',version=1))
        frozen=entries.frozen('novice',self.tmp)
        s.source(1).write_text('def decide(o):return 0')
        with self.assertRaisesRegex(ValueError,'源码'):
            entries.frozen('novice',self.tmp)
        s.source(1).write_bytes(frozen[1])
        with contextlib.closing(sqlite3.connect(s.runfile('E0001'))) as db,db:
            db.execute("UPDATE games SET body=zeroblob(20) WHERE i=3")
        with self.assertRaises(ValueError):
            entries.frozen('novice',self.tmp)

    def test_restart_and_fail_closed(self):
        p=self.tmp/'r1'
        e=entries.import_card(self.card,self.tmp)
        with self.assertRaises(ValueError):season.make_plan(p,[e,e],100)
        with self.assertRaises(ValueError):season.make_plan(p,[e],101)
        season.make_plan(p,[e],100)
        self.assertIsNone(season.run(p,stop=13))
        self.assertFalse((p/'standings.json').exists())
        with self.assertRaises(ValueError):season.verify(p)
        board=season.run(p)
        self.assertEqual(board,season.verify(p,True))
        self.assertEqual(board,season.run(p))
        with self.assertRaises(ValueError):season.make_plan(p,[e],100)
        sched=(p/'schedule.json').read_bytes()
        (p/'schedule.json').write_text('{}')
        with self.assertRaises((KeyError,ValueError)):season.verify(p)
        (p/'schedule.json').write_bytes(sched)
        (p/'p0.py').write_text('def decide(o): return 0')
        with self.assertRaisesRegex(ValueError,'副本'):season.verify(p)
        (p/'p0.py').write_bytes(e[1])
        forj=p/'match-0-0.sqlite'
        with contextlib.closing(sqlite3.connect(forj)) as db,db:
            row=json.loads(db.execute('SELECT body FROM games WHERE i=0').fetchone()[0])
            row[1]['seat']=row[0]['seat']
            db.execute('UPDATE games SET body=? WHERE i=0',(entries.encode(row),))
        with self.assertRaisesRegex(ValueError,'先后手'):season.verify(p)

    def test_duels(self):
        with patch.object(league,'RUNS',self.tmp):
            with patch('builtins.input',return_value=str(self.card).replace(' ','\\ ')):
                first=league.wizard([],show=False)
            first_result=season.verify(first.parent,True)
            self.assertIsNone(first_result['previous'])
            with patch('builtins.input',return_value='1'),patch.object(league,'available',return_value=[('switch-study',2)]):
                second=league.wizard([],show=False)
            result=season.verify(second.parent,True)
        self.assertEqual(result['previous'],first_result['champion'])
        self.assertEqual(len(result['rows']),2)
        self.assertTrue(second.is_file())
        for r in result['rows']:
            self.assertEqual(len(r['results']),2 if r['project']==result['previous'] else 3)
            self.assertEqual(r['games'],200)
            self.assertEqual(r['wins'],sum(x['wins'] for x in r['results'][:2]))
            self.assertTrue(all(0<=x['firstWins']<=50 and 0<=x['secondWins']<=50 for x in r['results']))
        for j in (0,1):
            seeds=[]
            for i in (0,1):
                with entries.readonly(second.parent/f'match-{i}-{j}.sqlite') as db:
                    raw=entries.lab.head(db)[0]
                    d=json.loads(raw)
                    seeds.append(d['spec']['seed'])
            self.assertEqual(seeds[0],seeds[1])
            self.assertGreaterEqual(seeds[0],2**63)
        result['rows'][0]['wins']+=1
        season.dump(second.parent/'standings.json',result)
        with self.assertRaisesRegex(ValueError,'榜单'):season.verify(second.parent)

    @unittest.skipUnless(shutil.which('node'),'Node.js required only for comparison with browser export')
    def test_browser_translation(self):
        data=[dict(bid=bid,threshold=t,only=only) for bid in (None,13,19,60)
               for only in ([False,True] if bid else [False]) for t in (0,.15,.5,.69,1)]
        cases=json.loads(subprocess.check_output(['node','-e',
            "global.window=global; require('./coach-engine.js'); console.log(JSON.stringify("+
            json.dumps(data)+".map(x=>CoachEngine.python(x))))"],cwd=ROOT.parents[1]/'web'))
        self.assertEqual(cases,[entries.translate(d) for d in data])

    def test_demo(self):
        for key in ('demo-01','demo-02'):
            season.verify(ROOT/'demo'/key,platform.python_version()=='3.9.6')


if __name__=='__main__':
    unittest.main(verbosity=2)

