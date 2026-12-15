"""Independently rerun every completed comparison and check the exported report."""
import json
import argparse
from contextlib import closing
from studio import Study, connect, lab, demand, sha

def verify(name):
    study=Study(name)
    exported=json.loads((study.path / 'report.json').read_text())
    demand(study.export()==exported,'研究账本与导出记录不一致')
    final=exported.get('final')
    total=0
    for entry in exported['experiments']:
        if entry['status']!='done':continue
        path=study.runfile(entry['experiment'])
        demand(path.is_file(),'缺少比赛记录')
        with closing(connect(path)) as db:
            out=lab.verify(db,True)
            stored=json.loads(lab.head(db)[0])
            src=study.source(entry['version']).read_bytes()
            demand(sha(src)==stored['actors'][0]['sha256'],'归档版本和记录不符')
            demand(out['hash']==entry['hash'] and out['games']==entry['games'],'研究数据不一致')
            if final and final['experiment']==entry['experiment']:
                demand(final['version']==entry['version'] and final['digest']==sha(src),'定稿不符')
        print(entry['experiment'],'V'+str(entry['version']),out['games'],out['wins_A'],'OK',flush=True)
        total+=out['games']
    print('逐局复核通过',total)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('name',nargs='?',default='switch-study')
    verify(cli.parse_args().name)
