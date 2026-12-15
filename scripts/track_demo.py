"""Exercise all four starter prompts using real stdio MCP sessions in temporary projects.

Use the environment created by 检查 AI 接入.command. No cloud account or model is involved.
By default compare with the distributed record. Use --write to regenerate the demo.
"""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]
STUDIO=ROOT/'research'/'DiceLab-Research'
sys.path.insert(0, str(STUDIO))
import tracks

# The fixed variants differ only in the opening. Adaptive variants change the memory window.
def source(mode, version):
    if mode=='adaptive':
        code=(ROOT/'research/DiceLab-Adaptive-v1/examples/learner.py').read_text()
        return code if version==1 else code.replace('> 80:', '> 20:')
    return """def decide(o):
    legal = o["legal_actions"]
    # A first bid is mandatory, so the first legal action is always a bid.
    if not o["history"]:
        return OPENING
    if 19 in legal:
        return 19
    return 0
""".replace('OPENING', '19' if version==1 else '17')


async def run(t, folder):
    server=StdioServerParameters(command=sys.executable,
        args=['-EsB',str(STUDIO/'mcp_service.py'),t['id'],'--root',str(folder)], cwd=str(ROOT))
    async with stdio_client(server) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            async def call(name, **kwargs):
                answer=await client.call_tool(name,kwargs)
                if answer.isError:
                    raise ValueError(answer.content[0].text)
                return answer.structuredContent
            assert (await call('get_rules'))['tracks']==tracks.tracks()
            assert (await call('get_budget'))['used']==0
            rows=[]
            for v in range(1,t['versions']+1):
                desc=(['先手叫 4 个 1','先手改叫 3 个 5'] if t['mode']=='static'
                      else ['最多记 80 局','改为最多记 20 局'])[v-1]
                item=await call('submit_strategy',code=source(t['mode'],v),note=desc)
                assert item['mode']==t['mode'] and item['version']==v
                args={k:t[k] for k in ('scenario','batch','games')}
                run=await call('run_experiment',version=v,**args)
                info=await call('get_results',experiment=run['experiment'])
                data=info['data']
                assert data['games']==100 and data['verified']
                assert sum(x[1] for x in data['blocks'])==run['wins']
                assert len(data['blocks'])==10 and info['sample']['actions'][-1]['action']==0
                first=sum(x[1] for x in data['blocks'][:5])
                rows.append(dict(**args,version=v,mode=item['mode'],description=desc,
                              wins=run['wins'],firstHalf=first,secondHalf=run['wins']-first,
                              digest=item['digest'],sample=info['sample']))
            budget=await call('get_budget')
            assert budget['used']==100*t['versions'] and budget['final'] is None
            return rows


async def main(write):
    demos={}
    with tempfile.TemporaryDirectory(prefix='dicelab-tracks-') as folder:
        for t in tracks.tracks():
            rows=await run(t,Path(folder).resolve())
            demos[t['id']]=rows
            print(t['title'],[(r['description'],r['wins']) for r in rows])
    if write:
        tracks.EXAMPLES.write_text(json.dumps(demos,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        tracks.render()
    else:
        assert demos==json.loads(tracks.EXAMPLES.read_bytes())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    asyncio.run(main(parser.parse_args().write))
