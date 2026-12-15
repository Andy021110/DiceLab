"""End-to-end MCP tests using independent temporary projects and the official SDK."""
import argparse
import asyncio
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from check_mcp import COMMAND, EXPECTED, require
import studio
import benchmark_bridge as bridge
import coach_bridge

JOB = dict(version=1, batch=1, games=64)
SAMPLE = dict(code='def decide(o): return 19 if 19 in o["legal_actions"] else 0', note='四个 1')


async def exercise(root):
    ids = list(studio.BENCHMARKS)
    actual = json.loads(subprocess.check_output([coach_bridge.node_binary(), str(bridge.WORKER), '--list']))
    require(len(actual)==18 and actual==studio.BENCHMARKS, '开发陪练目录与网页程序不一致')
    config = StdioServerParameters(command='/bin/zsh',
        args=['-f', str(COMMAND), 'bots-test', '--root', str(root)],
        env={'DICELAB_MCP_PYTHON':sys.executable, 'TMPDIR':str(root)}, cwd='/')
    async with stdio_client(config) as channels, ClientSession(*channels) as session:
        hello = await session.initialize()
        tools = (await session.list_tools()).tools
        require(len(tools)==len(EXPECTED) and {t.name for t in tools}==EXPECTED, '工具发现不完整')
        print('MCP', hello.protocolVersion, '发现八个工具')
        run = next(t for t in tools if t.name=='run_experiment')
        choices = run.inputSchema['properties']['scenario']['enum']
        require(len(choices)==28 and set(ids)<=set(choices), '开发场景缺失')

        async def use(tool, bad=False, **args):
            result = await session.call_tool(tool, args)
            require(result.isError==bad, result.content[0].text[:200])
            if bad:
                return
            require(result.structuredContent==json.loads(result.content[0].text), '返回不一致')
            return result.structuredContent
        rules = await use('get_rules')
        require(set(choices)==set(rules['pools']), '公开场景不一致')
        await use('submit_strategy', **rules['example'])
        for scene, games in [('ppo',64),('coach-peak',64),('a-wolf',100),('d-pace',66),('f-listen',0)]:
            await use('run_experiment', bad=True, **dict(JOB,scenario=scene,games=games))
        zero = await use('get_budget')
        require(zero['available']==studio.LIMIT and not zero['experiments'], '非法请求不应预扣额度')
        for key in ids:
            trial = await use('run_experiment', scenario=key, **JOB)
            require(trial['status']=='done' and trial['games']==64, '试赛未完成')
            again = await use('run_experiment', scenario=key, **JOB)
            require(again==trial, '重试不幂等')
            report = await use('get_results', experiment=trial['experiment'], game=33)
            require(report['sample']['game']==33 and report['opponent_openings']['total']==32,'局号或座位异常')
            require(report['data']['verified'] and report['data']['scenario']==key, '试赛核验有误')
            require([x[0] for x in report['data']['blocks']]==[4]*16, '分段异常')
            require(all(k not in json.dumps(report) for k in ('dice','memory','tags','policy','seed')), '反馈越界')
            print(key,trial['wins'],'/ 64',flush=True)
        budget = await use('get_budget')
        require(budget['used']==1152 and not budget['reserved'], '扣费不正确')
        final = await use('finalize_strategy',version=1,experiment='E0018')
        require(final['replayed'], '定稿复核失败')
    study = studio.Study('bots-test',root)
    exported = study.export()
    require(exported==json.loads((study.path/'report.json').read_bytes()),'报告不一致')
    for job in exported['experiments']:
        with closing(studio.connect(study.runfile(job['experiment']))) as db:
            receipt=studio.lab.verify(db,True)
            require(receipt['replayed'] and receipt['hash']==job['hash'], '逐局复核失败')
            tags=[json.loads(r[0])['tags'][1] for r in db.execute('SELECT body FROM games ORDER BY i')]
            require(tags==list(range(64)), '对手跨局计数不连续')
    print('共 1,152 局，复核计数、末局记忆与定稿均通过。')
    return exported


def resume(root, opponent):
    study = studio.Study('resume-'+opponent, root)
    study.call('s','submit_strategy',SAMPLE)
    args = dict(JOB,scenario=opponent)
    with patch('coach_bridge.shutil.which',return_value=None):
        reply = studio.invoke(study,dict(id='missing',name='run_experiment',arguments=args))
        require(not reply['ok'] and 'Node.js' in reply['error'], '环境缺失未提示')
        require(study.call('q','get_budget',{})['available']==studio.LIMIT, '环境缺失预扣额度')
    original = study.simulate
    def pause(db,job):
        original(db,job,until=32)
        raise InterruptedError('pause')
    with patch.object(study,'simulate',pause):
        reply = studio.invoke(study,dict(id='p',name='run_experiment',arguments=args))
        require(not reply['ok'] and study.call('q','get_budget',{})['reserved']==64, '暂停或额度保留失败')
    trial = study.call('p','run_experiment',args)
    with closing(studio.connect(study.runfile(trial['experiment']))) as db:
        require(studio.lab.verify(db,True)['replayed'], '中断后无法复算')
    require(study.call('q','get_budget',{})['used']==64, '重复扣费')
    print(opponent,'切换前中断后继续打，复核通过。')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--export',type=Path,help='另存临时项目的公开报告')
    args=cli.parse_args()
    with tempfile.TemporaryDirectory(dir=studio.HERE,prefix='temporary-benchmark-') as tmp:
        root=Path(tmp).resolve()
        data=asyncio.run(exercise(root))
        for opponent in ('d-steady','f-bandit'):
            resume(root,opponent)
        if args.export:
            args.export.write_bytes(studio.encode(data))
