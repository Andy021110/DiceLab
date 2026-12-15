"""Exercise all 8 tools via MCP stdio, always in a disposable project."""
import argparse
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from check_mcp import COMMAND, EXPECTED, HERE, require


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')


async def check(root, options):
    config=StdioServerParameters(command='/bin/zsh',
        args=['-f',str(COMMAND),'series-demo','--root',str(root)],
        env={'DICELAB_MCP_PYTHON':sys.executable},cwd='/')
    recorded=[]
    async with stdio_client(config) as streams, ClientSession(*streams) as session:
        hello=await session.initialize()
        tools=(await session.list_tools()).tools
        require(hello.serverInfo.version=='1.1' and {t.name for t in tools}==EXPECTED,'版本或工具清单不符')
        catalog=dict(server=hello.serverInfo.name,version=hello.serverInfo.version,protocol=hello.protocolVersion,
                     tools=[t.model_dump(mode='json',by_alias=True,exclude_none=True) for t in tools])
        print('MCP',catalog['protocol'],len(tools),'tools',flush=True)

        async def use(name, *, bad=False, save=False, **args):
            result=await session.call_tool(name,args)
            raw=result.content[0].text
            require(result.isError==bad, f'{name} {raw[:320]}')
            if result.structuredContent is not None:
                require(json.loads(raw)==result.structuredContent,'双格式回执不一致')
            elif not bad:
                raise AssertionError('缺少结构化回执')
            if save:
                recorded.append(dict(name=name,arguments=args,isError=result.isError,
                                     structuredContent=result.structuredContent))
            return result.structuredContent

        rules=await use('get_rules',save=True)
        require(len(rules['series']['scenarios'])==18 and len(rules['pools'])==28,'场景数有误')
        for v,coef in [(1,'1.2'),(2,'0.2')]:
            code=(HERE/'projects'/'switch-study'/f'v{v}.py').read_text(encoding='utf-8')
            out=await use('submit_strategy',code=code,note='探索系数 '+coef,save=True)
            require(out['version']==v and out['mode']=='adaptive','版本错误')
        scenario='e-wolf'
        base=dict(scenario=scenario,batch=1)
        one=dict(**base,version=1)
        pair=dict(**base,baseline=1,candidate=2)
        for more in (dict(games=256),dict(games=100),dict(scenario='ppo'),dict(batch=0),
                     dict(batch=99999),dict(extra=1),dict(version=True),dict(version=3)):
            await use('run_series',bad=True,**dict(one,**more))
        await use('compare_versions',bad=True,**dict(pair,candidate=1))
        await use('compare_versions',bad=True,save=True,**pair)
        quote=await use('run_series',dry_run=True,save=True,**one)
        require(quote['additional_games']==4096 and quote['can_run'],'预估错误')
        require((await use('get_budget'))['used']==0,'预检或错误调用不应计费')
        single=await use('run_experiment',**one,games=64,save=True)
        await use('get_results',experiment=single['experiment'],game=21,save=True)
        small=await use('run_series',**one,games=64)
        require(small['stats']['focus']['ci95_pct'] is None,'单场给出了区间')
        require(small['experiments']==[single['experiment']],'已有实验未复用')
        targets=[1024]+([4096] if options.standard or options.deep else [])+([16384] if options.deep else [])
        for n in targets:
            sizes={} if n==4096 else {'games':n}
            capture=n==targets[-1]
            for v in (1,2):
                quote=await use('run_series',version=v,dry_run=True,**base,**sizes)
                start=time.monotonic()
                out=await use('run_series',version=v,save=capture,**base,**sizes)
                print('games',n,'version',v,'new',quote['additional_games'],'seconds',round(time.monotonic()-start,2),
                      'wins',out['stats']['overall']['wins'],flush=True)
                require(len(out['experiments'])==n//64 and out['stats']['focus']['rounds']==[21,40],'窗口或场数错误')
                require((await use('run_series',version=v,dry_run=True,**base,**sizes))['additional_games']==0,
                        '重复预估错误')
            comp=await use('compare_versions',save=capture,**pair,**sizes)
            print('focus',comp['stats']['focus'],'overall',comp['stats']['overall'],flush=True)
            require(comp['stats']['focus']['games_per_version']==20*n//64,'主窗口分母有误')
            require(comp['stats']['overall']['games_per_version']==n,'全程分母有误')
            require(not any(k in json.dumps(comp) for k in ('"seed"','"dice"','"memory"','"tags"','"policy"')),'反馈越界')
            if n==1024:
                require((await use('run_series',version=2,**base,**sizes))==out,'重试不一致')
                await use('compare_versions',bad=True,**dict(pair,batch=2),**sizes)
            b=await use('get_budget',offset=0,limit=3,save=capture)
            require(b['used']==2*n and b['reserved']==0 and b['page']==dict(offset=0,limit=3,total=n//32,next_offset=3),
                    '预算或分页有误')
        # A frozen version here is a reproducibility test, not a promotion decision.
        final=await use('finalize_strategy',version=1,experiment=single['experiment'],save=True)
        require(final['replayed'],'未完成复核')
        require((await use('compare_versions',**pair,**sizes))==comp,'定稿后比较结果有误')
        await use('run_series',bad=True,**dict(one,batch=300),games=64)
        if options.report:
            options.report.write_bytes((root/'series-demo'/'report.json').read_bytes())
        if options.catalog:
            options.catalog.mkdir(parents=True,exist_ok=True)
            require({r['name'] for r in recorded}==EXPECTED,'示例不完整')
            dump(options.catalog/'tools.json',catalog)
            dump(options.catalog/'examples.json',dict(project='series-demo',server_version='1.1',
                description='临时项目的选录。仅列部分调用，省略了预热、重试和错误校验。定稿仅用于验证，不代表优胜。',
                calls=recorded))
        print('PASS',b['used'],'verified games in disposable project',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--standard',action='store_true',help='每版扩展至 4096 局')
    parser.add_argument('--deep',action='store_true',help='每版扩展至 16384 局，含标准档')
    parser.add_argument('--report',type=Path,help='保存可导入网页的临时报告')
    parser.add_argument('--catalog',type=Path,help='保存工具发现清单和客户端调用选录')
    opt=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='DiceLab 系列复核 ') as tmp:
        asyncio.run(check(Path(tmp).resolve(),opt))

