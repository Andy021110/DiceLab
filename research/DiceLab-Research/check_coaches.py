"""Public coach integration check on isolated projects using an official MCP client."""
import asyncio
import json
from contextlib import closing
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from check_mcp import EXPECTED, COMMAND, require
import studio
import coach_bridge as legacy

IDS = ['coach-read','coach-scout','coach-guard','coach-net','coach-peak']
JOB = dict(version=1,batch=1,games=100)
SAMPLE = dict(code='def decide(o): return 19 if 19 in o["legal_actions"] else 0',note='四个 1')


async def exercise(root):
    config = StdioServerParameters(command='/bin/zsh',
        args=['-f',str(COMMAND),'coach-test','--root',str(root)],
        env={'DICELAB_MCP_PYTHON':sys.executable,'TMPDIR':str(root)},cwd='/')
    async with stdio_client(config) as channels, ClientSession(*channels) as session:
        hello = await session.initialize()
        tools = (await session.list_tools()).tools
        require(len(tools)==len(EXPECTED) and {t.name for t in tools}==EXPECTED,'工具发现不完整')
        print('MCP',hello.protocolVersion,'发现八个工具')
        run = next(t for t in tools if t.name=='run_experiment')
        choices = run.inputSchema['properties']['scenario']['enum']
        require(len(choices)==28 and set(IDS)<=set(choices) and set(studio.BENCHMARKS)<=set(choices),'教练场景缺失')
        async def use(tool,**args):
            result = await session.call_tool(tool,args)
            require(not result.isError, result.content[0].text[:200])
            require(result.structuredContent==json.loads(result.content[0].text),'返回不一致')
            return result.structuredContent
        rules = await use('get_rules')
        require(set(choices)==set(rules['pools']),'公开场景不一致')
        await use('submit_strategy',**rules['example'])
        for key in IDS:
            trial = await use('run_experiment',scenario=key,**JOB)
            require(trial['status']=='done' and trial['games']==100,'试赛未完成')
            again = await use('run_experiment',scenario=key,**JOB)
            require(trial==again, '重试不幂等')
            report = await use('get_results',experiment=trial['experiment'])
            require(report['opponent_openings']['total']==50,'先手不平衡')
            require(report['data']['verified'] and report['data']['scenario']==key,'试赛核验有误')
            require(all(k not in json.dumps(report) for k in ('dice','memory','tags','policy')),'反馈越界')
            print(key,trial['wins'],'/ 100')
        budget = await use('get_budget')
        require(budget['used']==500 and not budget['reserved'],'重复计费')
        final = await use('finalize_strategy',version=1,experiment='E0005')
        require(final['replayed'],'定稿未逐局复核')
    study = studio.Study('coach-test',root)
    exported = study.export()
    require(exported==json.loads((study.path/'report.json').read_bytes()),'报告不一致')
    for e in exported['experiments']:
        with closing(studio.connect(study.runfile(e['experiment']))) as db:
            replay = studio.lab.verify(db,True)
            require(replay['hash']==e['hash'] and replay['replayed'],'复算不一致')
            if e['scenario']!='coach-peak':
                require(legacy.lab.verify(db,True)==replay,'旧版教练复核不一致')
            if e['scenario']=='coach-scout':
                tags = [json.loads(r[0])['tags'][1] for r in db.execute('SELECT body FROM games ORDER BY i')]
                require(len(set(tags[32:]))==1,'研判锁定失败')
    print('五个实验逐局重算、研判锁定、定稿和报告核对通过')


def regression(root, opponent):
    study=studio.Study('resume-'+opponent,root)
    study.call('v','submit_strategy',SAMPLE)
    args=dict(JOB,scenario=opponent)
    with patch('coach_bridge.shutil.which',return_value=None):
        missing=studio.invoke(study,dict(id='n',name='run_experiment',arguments=args))
        require(not missing['ok'] and 'Node.js' in missing['error'],'未报告环境错误')
        require(study.call('b','get_budget',{})['available']==studio.LIMIT,'缺少环境时不应占额度')
        old=study.call('old','run_experiment',dict(JOB,scenario='probability'))
        with closing(studio.connect(study.runfile(old['experiment']))) as db:
            import lab as original
            require(studio.lab is not original,'共享模块遭修改')
            require(original.verify(db,True)==studio.lab.verify(db,True),'旧成绩变化')
    run=study.simulate
    def pause(db,job):
        run(db,job,until=21)
        raise InterruptedError('pause')
    with patch.object(study,'simulate',pause):
        result=studio.invoke(study,dict(id='p',name='run_experiment',arguments=args))
        require(not result['ok'],'中断模拟失败')
    require(study.call('b','get_budget',{})['reserved']==100,'中断未保留额度')
    result=study.call('p','run_experiment',args)
    with closing(studio.connect(study.runfile(result['experiment']))) as db:
        require(studio.lab.verify(db,True)['replayed'],'断点后无法复算')
    require(result['status']=='done' and study.call('b','get_budget',{})['used']==200,'恢复计费错误')
    print(opponent,'缺少 Node、旧场景原版复核、第 21 局后续跑通过')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=studio.HERE,prefix='temporary-coaches-') as tmp:
        root=Path(tmp).resolve()
        asyncio.run(exercise(root))
        for opponent in ('coach-scout','coach-peak'):
            regression(root,opponent)
