"""Build standalone, offline MCP documentation. Authoring only: mistune==3.2.1."""
from pathlib import Path
import json
import re
from urllib.parse import unquote
import mistune

HERE=Path(__file__).resolve().parent
DEST=HERE.parents[1]/'MCP.html'
api=json.loads((HERE/'api/tools.json').read_bytes())
examples=json.loads((HERE/'api/examples.json').read_bytes())
names=['get_rules','get_budget','submit_strategy','run_experiment','run_series',
       'compare_versions','get_results','finalize_strategy']
assert set(names)=={t['name'] for t in api['tools']}=={r['name'] for r in examples['calls']}
md=mistune.create_markdown(escape=False,plugins=['table'])
links={'开发者手册.md':'#intro', 'MCP接入.md':'#setup','多场实验.md':'#series',
       '../../自主研究.html':'DiceLab.html#research','../Benchmark/README.md':'DiceLab.html#benchmark'}


def local(m):
    url,title=unquote(m[1]),m[2]
    if url in ['api/tools.json','api/examples.json','api/series-demo.json']:
        return '<button class="asset" data-save="'+Path(url).stem+'">'+title+' ↓</button>'
    if url in links or url.startswith('#'):
        return '<a href="'+links.get(url,url)+'">'+title+'</a>'
    return '<span title="完整包中的文件">'+title+'</span>'


def render(file, key):
    src=(HERE/file).read_text(encoding='utf-8')
    # These two tracked manuals are the only HTML inputs. No user projects.
    body=md(src)
    body=re.sub(r'<a href="([^"]+)">(.*?)</a>',local,body)
    body=re.sub(r'<p><a id="([\w-]+)"></a></p>\s*<h([23])>',r'<h\2 id="\1">', body)
    body=body.replace('<h1>','<h1 id="'+key+'">')
    body=body.replace('<table>','<div class="table"><table>').replace('</table>','</table></div>')
    return body


main=render('开发者手册.md','intro')
extra=render('多场实验.md','series').replace('<h2>统计方法与证据边界','<h2 id="method">统计方法与证据边界').replace(
    '<h2>真实客户端验收记录','<h2 id="evidence">真实客户端验收记录')
sections=[('开发指南',[('intro','概览'),('setup','运行第一个客户端')]),
          ('工具参考',[(k,k) for k in names]),
          ('参赛程序',[('scenarios','28 个公开场景'),('abi','策略编程接口'),('recovery','错误与恢复'),('verification','复算与验收')]),
          ('多场实验',[('series','批次与配对'),('method','统计方法'),('evidence','真实验收记录')])]
nav=''
for label,children in sections:
    nav+='<h4>'+label+'</h4>'
    for slug,title in children:
        assert f'id="{slug}"' in main+extra,slug
        nav+=f'<a href="#{slug}">{title}</a>'
payload=json.dumps({'tools':api,'examples':examples,'series-demo':json.loads((HERE/'api/series-demo.json').read_bytes())},ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
html=(HERE/'manual.html.in').read_text(encoding='utf-8')
html=html.replace('{{NAV}}',nav).replace('{{BODY}}',main+extra).replace('{{DATA}}',payload)
assert not set(re.findall(r'href="#([^"]+)"',html))-set(re.findall(r'\bid="([^"]+)"',html))
DEST.write_text(html,encoding='utf-8')

