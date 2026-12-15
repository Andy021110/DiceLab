"""MCP orchestration over the existing single-match ledger. Never run participant code here."""
from contextlib import closing
import json
import sqlite3
import studio

SIZES = (64, 1024, 4096, 16384)
DEFAULT = 4096


def plan(scenario, batch, games):
    studio.demand(isinstance(scenario, str) and scenario in studio.BENCHMARKS, '请选择 A 到 F 组的一位公开专项陪练')
    studio.demand(type(games) is int and games in SIZES, '每版总局数只能是 64、1024、4096 或 16384')
    n = games // 64
    studio.demand(type(batch) is int and 1 <= batch <= 100000-n,
                  f'起始批次须在 1 至 {100000-n} 之间，结束批次不能超过 99999')
    return dict(scenario=scenario, first_batch=batch, last_batch=batch+n-1,
                games=games, series=n, games_per_series=64)


def inspect(study, version, spec):
    """Read one consistent ledger snapshot. The range is inclusive."""
    study.source(version)  # syntax only, do not create any files
    with closing(studio.connect(study.ledger)) as db:
        db.execute('BEGIN')
        item = db.execute('SELECT source,digest FROM versions WHERE v=?', (version,)).fetchone()
        studio.demand(item and studio.sha(item['source']) == item['digest'], f'版本 V{version} 不存在或摘要有误')
        quota = db.execute('SELECT cap,frozen FROM quota WHERE id=1').fetchone()
        available = quota['cap'] - db.execute('SELECT COALESCE(SUM(games),0) FROM jobs').fetchone()[0]
        jobs = {row['batch']:dict(row) for row in db.execute(
            'SELECT * FROM jobs WHERE version=? AND scenario=? AND games=64 AND batch BETWEEN ? AND ? ORDER BY batch',
            (version,spec['scenario'],spec['first_batch'],spec['last_batch']))}
    return jobs, available, bool(quota['frozen']), item['digest']


def preflight(study, version, spec):
    jobs, available, frozen, _ = inspect(study, version, spec)
    failed = [x['experiment'] for x in jobs.values() if x['status']=='failed']
    pending = sum(x['status']=='pending' for x in jobs.values())
    extra = (spec['series']-len(jobs))*64
    reason = None
    if failed:
        reason = f'批次包含失败实验 {failed[0]}，请修正策略或另选一组完整批次'
    elif frozen and (extra or pending):
        reason = '项目已定稿，不能新增实验'
    elif extra > available:
        reason = f'还需要 {extra} 局，当前仅剩 {available} 局'
    return dict(spec, status='preview', version=version, completed=len(jobs)-pending-len(failed),
                pending=pending, failed=failed, additional_games=extra, available=available,
                can_run=reason is None, reason=reason), jobs


def referee(manifest):
    # The version and seed change. Referee code, environment and opponent must match.
    common = {k:v for k,v in manifest.items() if k not in ('actors','config')}
    common['opponents'] = manifest['actors'][1:]
    return studio.sha(studio.encode(common))


def verified(study, version, spec, partial=False):
    """Recompute all summaries and check the deal schedule and referee before pooling."""
    jobs, _, _, digest = inspect(study, version, spec)
    fingerprint = None
    rows = []
    for batch in range(spec['first_batch'], spec['last_batch']+1):
        job = jobs.get(batch)
        if partial and (not job or job['status']!='done'):
            continue
        studio.demand(job and job['status']=='done', f'V{version} 批次 {batch} 尚未成功完成，请先用 run_series 补齐')
        path = study.runfile(job['experiment'])
        studio.demand(path.is_file() and not path.is_symlink(), '缺失实验文件 '+job['experiment'])
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
            db.execute('BEGIN')
            raw, _ = studio.lab.head(db)
            manifest = json.loads(raw)
            cfg = manifest['config']
            seed = int(studio.sha(studio.encode(['research-v1',spec['scenario'],batch]))[:15],16)
            studio.demand(cfg == studio.config(cfg['a'],spec['scenario'],64,seed)
                          and manifest['actors'][0]['sha256']==digest, '发牌计划或参赛版本不一致')
            signature = referee(manifest)
            studio.demand(fingerprint in (None,signature), '裁判环境或陪练版本不一致，不能合并')
            fingerprint = signature
            row = studio.summary(db,job)
            studio.demand(row == json.loads(job['details']), '归档汇总与逐局记录不符 '+job['experiment'])
            rows.append(row)
    return rows, fingerprint


def run_series(study, version, scenario, batch, games=DEFAULT, dry_run=False):
    import series_stats
    studio.demand(type(dry_run) is bool, 'dry_run 只能为布尔值')
    spec = plan(scenario,batch,games)
    quote, jobs = preflight(study, version, spec)
    cert = None
    if quote['completed'] and quote['can_run']:
        _, cert = verified(study,version,spec,partial=True)
    if dry_run:
        return quote
    studio.demand(quote['can_run'], quote['reason'])
    if cert and (quote['additional_games'] or quote['pending']):
        with closing(studio.connect(study.ledger)) as db:
            source = study.materialize(db,version)
        with studio.lab.prepare(studio.config(source,scenario,64,0)) as (_,manifest):
            studio.demand(referee(manifest)==cert,'裁判环境或陪练版本有变化，不能扩充原有批次')
    for i in range(batch,spec['last_batch']+1):
        if jobs.get(i,{}).get('status')=='done':
            continue
        args = dict(version=version,scenario=scenario,batch=i,games=64)
        token = 'mcp_' + studio.sha(studio.encode(['run_experiment',sorted(args.items())]))
        receipt = study.call(token, 'run_experiment', args)
        if receipt['status'] != 'done':
            return dict(spec,status='failed',version=version,completed=i-batch,
                        failed_batch=i,experiment=receipt['experiment'],error=receipt['error'])
    rows, fingerprint = verified(study,version,spec)
    return dict(spec,status='done',version=version,experiments=[r['experiment'] for r in rows],
                referee_sha256=fingerprint,stats=series_stats.summarize(scenario,rows))


def compare_versions(study, baseline, candidate, scenario, batch, games=DEFAULT):
    import series_stats
    spec = plan(scenario,batch,games)
    studio.demand(baseline!=candidate, '请选择两个不同版本')
    old, left = verified(study,baseline,spec)
    new, right = verified(study,candidate,spec)
    studio.demand(left==right, '两版的裁判环境或陪练版本不一致，不能配对')
    return dict(spec,status='done',baseline=baseline,candidate=candidate,referee_sha256=left,
                stats=series_stats.compare(scenario,old,new))

