"""Local season commands. Studio/mcp participants never receive a league tool."""
import argparse
import datetime
import json
import platform
import shlex
import sqlite3
import subprocess
import sys
from pathlib import Path

import board
import season
from entries import ROOT, STUDIO, Fault, frozen, import_card, name, require, readonly

RUNS=ROOT/'runs'
ERRORS=(ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError,RecursionError,
        sqlite3.Error,OSError,ImportError,Fault,subprocess.SubprocessError)


def start(folder, ids, paths, games, previous, projects=STUDIO/'projects', confirm=None):
    name(folder.name)
    require(not folder.exists(),'同名赛季已存在，请选择新名称或恢复该赛季。')
    require(type(games) is int and 100<=games<=200000 and games%2==0,
            '每个对手需为 100 至 200,000 的偶数局。')
    require(ids or paths,'请选择已定稿项目或从浏览器下载的定稿卡。')
    entries=[frozen(key,projects) for key in ids]
    for p in paths:
        print('正在检查定稿卡。首次导入会先用 100 局对战验证，重复导入复用原回执。',flush=True)
        entries.append(import_card(p,folder.parent))
    receipt=season.make_plan(folder,entries,games,previous)
    print('赛前已锁定',receipt['commitment'],flush=True)
    if confirm and not confirm():
        return
    return finish(folder)


def finish(folder):
    summary=season.run(folder)
    path=board.render(folder,summary)
    for row in summary['rows']:
        print(row['rank'],board.label(row),f"{row['wins']} / {row['games']}　{row['wins']/row['games']:.2%}")
    print('计分复核通过。成绩文件',path)
    print('回到 DiceLab 可导入',folder/'standings.json')
    return path


def choose_file():
    applescript='POSIX path of (choose file with prompt "选择从 DiceLab 下载的定稿卡" of type {"public.json"})'
    result=subprocess.run(['/usr/bin/osascript','-e',applescript],capture_output=True,text=True)
    require(result.returncode==0,'没有选择卡片，可重新打开联赛或直接拖入 JSON 文件。')
    return Path(result.stdout.strip())


def available():
    ready=[]
    for path in sorted((STUDIO/'projects').glob('*/study.sqlite')):
        try:
            if path.parent.is_symlink(): continue
            with readonly(path) as db:
                f=json.loads(db.execute('SELECT frozen FROM quota WHERE id=1').fetchone()[0] or 'null')
            if f:
                ready.append((name(path.parent.name),f['version']))
        except ERRORS:
            continue
    ready.sort(key=lambda x:(x[0]!='beginner',x[0]=='switch-study',x[0]))
    return ready


def wizard(files, show=True):
    print('\nDiceLab  ·  本机联赛\n双人五骰。本机运行，无需密钥，不调用付费模型。')
    require(sys.platform=='darwin','当前离线执行器需要 macOS。')
    # Only live seasons in this namespace can be predecessors. Ignore demonstration data.
    known=sorted((p for p in RUNS.glob('*/commitment.json') if not p.parent.is_symlink()),
                 key=lambda p:p.stat().st_mtime_ns,reverse=True)
    pending=next((p.parent for p in known if not (p.parent/'standings.json').is_file()),None)
    prior=next((p.parent for p in known if (p.parent/'standings.json').is_file()),None)
    previous=None
    champion=None
    if prior:
        old=season.verify(prior)
        previous=prior.name
        champion=old['champion']
        print('上届冠军自动加入',board.label(old['rows'][0]))
    else:
        print('首季会建立榜首基线，下一季才能挑战上届冠军。')
    if pending:print('输入 r 恢复未完成的赛季',pending.name)
    ready=[(k,v) for k,v in available() if k!=champion]
    print('每个对手打 100 局。盲测 A 和 B 合计 200 局，挑战上届冠军另计。')
    if ready:
        for i,(key,version) in enumerate(ready,1):
            print(f'  {i}　{key}  V{version}'+('  内置示例' if key=='switch-study' else ''))
    print('输入 c 选择定稿卡，或把下载的 JSON 拖到这里。也可输入项目序号，多项用空格分开。')
    if ready:print('直接回车选择第 1 项。')
    print('输入 d 查看两季演练的已核验榜单，输入 q 退出。')
    ids=[]
    answer='' if files else input('请选择  ').strip()
    if not files and answer=='q':return
    if not files and answer=='d':
        folder=ROOT/'demo/demo-02'
        path=folder/'index.html'
        season.verify(folder)
    elif not files and pending and answer=='r':
        path=finish(pending)
    else:
        if not files:
            if answer=='c' or not (answer or ready):
                files=[choose_file()]
            else:
                for item in shlex.split(answer or '1'):
                    if item.isdigit():
                        k=int(item)
                        require(1<=k<=len(ready),'没有这个序号，请选择列表中的项目。')
                        ids.append(ready[k-1][0])
                    elif item in {k for k,v in ready}:ids.append(item)
                    else:files.append(Path(item).expanduser())
        key=datetime.datetime.now().strftime('local-%Y%m%d-%H%M%S-%f')
        path=start(RUNS/key,ids,files,100,previous)
    if show and path:
        subprocess.run(['/usr/bin/open',str(path)],check=False)
    return path


def main():
    parser=argparse.ArgumentParser(description='双人五骰本机联赛 • 先定稿再参赛')
    tasks=parser.add_subparsers(dest='task',required=True)
    ui=tasks.add_parser('wizard',help='交互向导')
    ui.add_argument('file',nargs='*',type=Path)
    ui.add_argument('--no-open',action='store_true')
    play=tasks.add_parser('play',help='新开一季')
    play.add_argument('season')
    play.add_argument('project',nargs='*')
    play.add_argument('--card',type=Path,action='append',default=[])
    play.add_argument('--games',type=int,default=100)
    play.add_argument('--previous')
    play.add_argument('--seal-only',action='store_true',help='只生成赛前承诺，之后用 resume 开赛')
    restore=tasks.add_parser('resume',help='按原赛程继续')
    restore.add_argument('season')
    verify=tasks.add_parser('verify',help='按原始日志重新计分')
    verify.add_argument('season')
    verify.add_argument('--demo',action='store_true')
    verify.add_argument('--replay',action='store_true',help='用隔离执行器逐步重放所有动作')
    args=parser.parse_args()
    if args.task=='wizard':
        return wizard(args.file,not args.no_open)
    target=RUNS/name(args.season)
    if args.task=='play':
        return start(target,args.project,args.card,args.games,args.previous,
                     confirm=(lambda:False) if args.seal_only else None)
    if args.task=='resume':return finish(target)
    folder=ROOT/'demo'/name(args.season) if args.demo else target
    if args.replay:
        with readonly(folder/'match-0-0.sqlite') as db:
            build=json.loads(db.execute('SELECT manifest FROM slot').fetchone()[0])['runtime']['python']
        if build!=platform.python_version():
            print(f'本赛季由 Python {build} 运行。当前版本 {platform.python_version()} 的浮点结果可能改变选招。若逐局重放失败，请回原环境。去掉 --replay 可以独立复核分数。',flush=True)
    season.verify(folder,args.replay)
    print('逐局重放和计分通过。' if args.replay else '记录指纹、动作合法性和计分复核通过。')


if __name__=='__main__':
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        sys.exit('已停止。已封存且尚未结束的赛季可以继续。')
    except ERRORS as e:
        sys.exit(f'联赛未完成。{e}\n请检查卡片或定稿状态。若赛季中断，可在原环境中恢复，不能中途换策略。')

