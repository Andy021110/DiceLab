"""Local, single-track research seasons for frozen Studio/MCP submissions."""
import argparse
from contextlib import closing
import sys

import entries
import league
import season
from entries import name, require


MODES = {'research-fixed': 'static', 'research-adaptive': 'adaptive'}
LABELS = {'research-fixed': '固定打法', 'research-adaptive': '边打边学'}
PROJECTS = entries.STUDIO / 'projects'


def location(track, key):
    require(track in MODES, '只接受两条研究赛道。')
    folder = league.RUNS / 'tracks' / track / name(key)
    # The normal league wizard only sees runs/<season>/commitment.json.
    for p in (league.RUNS, league.RUNS / 'tracks', folder.parent, folder):
        require(not p.is_symlink(), '赛季目录不能使用符号链接。')
    return folder


def check_source(path, entry, track):
    # Use the same isolated loader as the match, never import a submission.
    with closing(entries.Participant(str(path))) as actor:
        require(actor.fingerprint == entry['digest'], '参赛版本与定稿指纹不符。')
        require(actor.kind == MODES[track],
                f"{entry['project']} 的定稿为 {actor.kind}，{track} 只接收 {MODES[track]}。")


def qualify(key, track):
    entry, source = entries.frozen(key, PROJECTS)
    folder = PROJECTS / key
    check_source(folder / f"v{entry['version']}.py", entry, track)
    with entries.readonly(folder / 'study.sqlite') as db:
        record = db.execute('SELECT mode FROM versions WHERE v=? AND digest=?',
                            (entry['version'], entry['digest'])).fetchone()
        require(record and record['mode'] == MODES[track], '定稿登记类型与实际程序不符。')
    return dict(entry, track=track, mode=MODES[track]), source


def checked_plan(folder, track):
    plan = season.schedule(folder)
    rows = plan['entries']
    require(plan['demo'] is False and plan['previous'] is None and
            len(set(plan['hidden'])) == len(plan['hidden']) == 2 and
            len(set(e['project'] for e in rows)) == len(set(e['digest'] for e in rows)) == len(rows),
            '仅接受两位独立盲测对手、无卫冕者的同组赛程。')
    for i, entry in enumerate(rows):
        require(entry.get('track') == track and entry.get('mode') == MODES[track],
                '赛前未锁定该赛道。通用联赛或其他赛道的成绩不能转入。')
        check_source(folder / f'p{i}.py', entry, track)
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description='研究赛分组盲测，双人五骰，先定稿再选同组项目。')
    commands = parser.add_subparsers(dest='task', required=True)
    play = commands.add_parser('play', help='封存同组定稿并开赛')
    resume = commands.add_parser('resume', help='按原赛程开赛或继续')
    verify = commands.add_parser('verify', help='核对赛道、记录和成绩')
    for cmd in (play, resume, verify):
        cmd.add_argument('track', choices=MODES)
        cmd.add_argument('season', help='本机赛季名')
    play.add_argument('project', nargs='+', help='已定稿的研究项目编号')
    play.add_argument('--games', type=int, default=100, help='每位盲测对手的局数，默认 100')
    play.add_argument('--seal-only', action='store_true', help='仅封存名单和赛程')
    verify.add_argument('--replay', action='store_true', help='另用原环境逐局重放')
    args = parser.parse_args(argv)
    track = args.track
    folder = location(track, args.season)
    print(f'研究赛 · {LABELS[track]}　{track}　{args.season}')
    if args.task == 'play':
        require(not folder.exists(), '同名赛季已存在，请换名或用 resume 继续。')
        require(1 <= len(args.project) <= 32, '请选择 1 至 32 个项目。')
        # Same planner as league.start, with track and actual mode in the
        # commitment before opponents are drawn, not added to the final table.
        qualified = [qualify(key, track) for key in args.project]
        receipt = season.make_plan(folder, qualified, args.games)
        print('赛前已锁定', receipt['commitment'], flush=True)
        if args.seal_only:
            print('已封存。运行 resume 继续。')
            return
    checked_plan(folder, track)
    if args.task == 'verify':
        result = season.verify(folder, args.replay)
        print('逐局重放和计分通过。' if args.replay else '赛道、逐局记录和计分复核通过。')
        return result
    return league.finish(folder)


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit('已停止。使用相同赛道和赛季名运行 resume 可继续已封存的比赛。')
    except league.ERRORS as exc:
        sys.exit(f'研究赛未完成。{exc}')
