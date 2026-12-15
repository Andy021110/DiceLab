"""Standard MCP over local stdio. The host selects one project at startup."""
import argparse
import asyncio
import copy
import fcntl
import json
import os
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

import studio
import series_runner as series
from tracks import tracks
import arena
from players import get_view

DESCRIPTION = {
    "run_series": "多场专项试赛。games 是一版的总局数，默认 4096，batch 是第一场批次号。每 64 局换批、重置双方。先用 dry_run=true 查询新增额度，重试相同批次会复用或续跑。",
    "compare_versions": "只读复核两个不同版本的已完成专项试赛。按相同场景和连续批次配对，返回候选减基线的百分点差与整场区间。缺场请先补齐。",
    "get_rules": "读取双人五骰规则、合法动作、编程限制、示例和公开陪练。先读这里。",
    "get_budget": "查看项目额度、版本、定稿与实验进度。中断后用原参数重新申请可继续。",
    "submit_strategy": "提交完整的受限 Python 程序和简短说明。先在公开局面试出招，再保存版本。失败可修正重交。",
    "run_experiment": "使用指定版本与公开陪练本机试赛。公开开发陪练 A 至 F 组每场固定 64 局。原场景可选 100 至 5000 偶数局。相同版本、场景、批次号、局数只计一次。运行失败的场次仍计额度。",
    "get_results": "读取已完成的研究实验、对手首叫习惯和一局公开动作。game 从 1 起，省略时优先展示一场失利。",
    "finalize_strategy": "按实验编号和对应版本逐局复核，永久锁定本项目。仅在主人明确同意定稿后调用。不会自动参赛。",
}
READ = {"get_rules", "get_results", "get_budget", "compare_versions"}
SAMPLE = 'def decide(o):\n    return 19 if 19 in o["legal_actions"] else 0'
POOLS = {
    "ppo": "可看本局全部叫骰的 17 号模型", "probability": "概率型，低于 50% 就开骰",
    "switch": "前半程为 17 号模型，后半程换成概率型",
    "unseen29": "可看本局全部叫骰的 29 号模型，公开陪练", "mirror": "会学习的陪练",
    **studio.COACHES,
}
GUIDE = ("100 局或专项 64 局只用于试跑。专项对比先用 run_series 的 dry_run 查成本，再按授权分版本跑相同批次，最后 compare_versions。样本不足时保留不确定性，讲清具体叫法、何时开骰和预算。在用户同意后试赛并读结果，"
         "用一局证据提出改法。对比版本时保持场景、批次和局数相同。未获明确授权不要定稿。"
         "公开陪练都属于开发数据。不要索取密钥、对手手牌或正式赛资料。")
TIPS = {
    "run_series": "先用 dry_run=true 核对范围、额度和失败记录。中断后用原参数续跑，失败的版本需修正。",
    "compare_versions": "用 run_series 补齐同一陪练、起始批次和总局数。不要删除、替换或跳过失败记录。",
    "submit_strategy": "用 get_rules 查模板。不能 import。每步返回 legal_actions 中的一个整数，首叫不能开骰。",
    "run_experiment": "用 get_budget 查版本、额度和待完成的实验。待完成时按原参数重试，已失败的版本要改代码再提交。",
    "get_results": "用 get_budget 查本项目实验编号和局数，game 从 1 起。",
    "finalize_strategy": "用 get_budget 确认项目未定稿、无待完成实验，且编号与成功实验的版本完全一致。已定稿时改用新项目。",
}


def definitions():
    for tool in studio.TOOLS:
        src = tool["function"]
        name = src["name"]
        schema = copy.deepcopy(src["parameters"])
        props = schema["properties"]
        fields={"code":"完整 Python 源码，UTF-8 编码后不超过 65536 字节。",
                "note":"版本说明，去除空白后须非空，原文最多 140 个字符。",
                "version":"本项目已登记的整数版本号。",
                "experiment":"单场实验编号，例如 E0001。",
                "batch":"同一陪练相同批次复用发牌与座次。换批次重新发牌。",
                "games":"专项陪练固定 64，其余场景用 100 至 5000 偶数局。",
                "scenario":"从 get_rules.pools 选择公开陪练 ID。"}
        for key, prop in props.items():
            prop["description"]=fields[key]
        if name == "get_budget":
            props.update(offset={"type":"integer","minimum":0,"description":"从第几条实验开始，按创建顺序，从 0 起。"},
                         limit={"type":"integer","minimum":1,"maximum":256,"description":"只分页 experiments。省略两个分页参数时返回全部。"})
        if "version" in props:
            props["version"].update(minimum=1, maximum=999999)
        if "experiment" in props:
            props["experiment"].update(pattern=r"^E[0-9]{4,6}$")
        if name == "run_experiment":
            props["batch"].update(minimum=1, maximum=99999)
            props["games"].update(minimum=64, maximum=5000, multipleOf=2)
            schema["if"] = {"properties": {"scenario": {"enum": list(studio.BENCHMARKS)}}}
            schema["then"] = {"properties": {"games": {"const": 64}}}
            schema["else"] = {"properties": {"games": {"minimum": 100}}}
        if name == "submit_strategy":
            props["code"].update(minLength=1, maxLength=65536)
            props["note"].update(minLength=1, maxLength=140)
        if name == "get_results":
            props["game"] = {"type": "integer", "minimum": 1, "maximum": 5000, "description":"场内局号，从 1 开始，不能超过本场局数。省略时优先展示失利。"}
        yield types.Tool(name=name, description=DESCRIPTION[name], inputSchema=schema,
                         annotations=types.ToolAnnotations(readOnlyHint=name in READ,
                            destructiveHint=name == "finalize_strategy",
                            idempotentHint=True, openWorldHint=False))


    for name in ("run_series","compare_versions"):
        versions = ["version"] if name=="run_series" else ["baseline","candidate"]
        props = {k:{"type":"integer","minimum":1,"maximum":999999,
                    "description":{"version":"已提交的版本号","baseline":"原版编号","candidate":"待评估的新版编号"}[k]}
                 for k in versions}
        props.update(scenario={"type":"string","enum":list(studio.BENCHMARKS),"description":"公开专项陪练 ID"},
                     batch={"type":"integer","minimum":1,"maximum":99999,"description":"首个批次号，末批不能超过 99999"},
                     games={"type":"integer","enum":list(series.SIZES),"default":series.DEFAULT,
                            "description":"每版总局数，分别为 1、16、64 或 256 场"})
        if name=="run_series":
            props["dry_run"]={"type":"boolean","default":False,"description":"仅估算额度，不运行对局"}
        schema={"type":"object","properties":props,"required":versions+["scenario","batch"],"additionalProperties":False}
        yield types.Tool(name=name,description=DESCRIPTION[name],inputSchema=schema,
                         annotations=types.ToolAnnotations(readOnlyHint=name in READ, destructiveHint=False,
                                                           idempotentHint=True, openWorldHint=False))


def move(a):
    return f"叫 {(a-1)//6+1} 个 {(a-1)%6+1}" if a else "开骰"


def probe(code):
    """Only example hands. Use the same isolated runner as the judge."""
    studio.demand(0 < len(code.encode()) <= 65536, "源码限 64 KiB")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "candidate.py"
        path.write_text(code, encoding="utf-8")
        with closing(studio.Participant(str(path))) as player:
            for prefix in ([], [17], [19], [17, 23, 24], [60]):
                g = arena.Game(arena.RULES, hands=[[1, 2, 3, 4, 4], [2, 3, 4, 5, 6]])
                for a in prefix:
                    g.step(a)
                mem = player.initial()
                plan = player.begin(mem, {"player_id": g.seat, "random_unit": 0.55})
                player.decide(get_view(g, 0.45), mem, plan)


def evidence(study, data, game):
    """No opponent dice, memory, private plan or seed is returned."""
    n = data["games"]
    studio.demand(game is None or type(game) is int and 1 <= game <= n, f"局号须在 1 到 {n} 之间")
    first = Counter()
    records = []
    path = study.runfile(data["experiment"])
    studio.demand(path.is_file() and not path.is_symlink(), "实验记录缺失")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        receipt = studio.lab.verify(db)
        studio.demand(receipt["hash"] == data["hash"] and receipt["games"] == n, "实验指纹或局数不符")
        for (body,) in db.execute("SELECT body FROM games ORDER BY i"):
            row = json.loads(body)
            records.append(row)
            if row["seat"] == 1:
                first[row["actions"][0]] += 1
    if game is None:
        game = next((i for i,r in enumerate(records,1) if r["winner"] != 0), 1)
    r = records[game - 1]
    steps = [{"player": "我方" if i % 2 == r["seat"] else "陪练", "action": a, "move": move(a)}
             for i,a in enumerate(r["actions"])]
    reason = "最后一次叫骰成立，叫骰者赢。" if r["winner"] != (r["seat"] ^ ((len(steps)-1) % 2)) else "最后一次叫骰不成立，开骰者赢。"
    won_first, total_first = data["first"]
    return dict(
        sample={"game": game, "actions": steps, "won": r["winner"] == 0, "reason": reason},
        opponent_openings={"total": sum(first.values()), "counts":
                           [{"move": move(a), "times": count} for a,count in first.most_common()]},
        first={"wins": won_first, "games": total_first},
        second={"wins": data["wins"]-won_first, "games": n-total_first},
        caveat="首叫频率只统计陪练先手的对局。小样本波动大，单局不能证明策略优劣。跨局学习时同一场内的输赢可能相关。")


def snapshot(study):
    """Export already settled ledger data for the browser, without replaying a million games."""
    with (study.path / "report.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with closing(studio.connect(study.ledger)) as db:
            db.execute("BEGIN")
            report = {"schema": "dicelab.research.1", "project": study.name, **study.budget(db)}
            for v in report["versions"]:
                source = db.execute("SELECT source FROM versions WHERE v=?", (v["v"],)).fetchone()[0]
                studio.demand(studio.sha(source) == v["digest"], "版本指纹不符")
                v["source"] = source.decode()
            for e in report["experiments"]:
                if e["status"] == "done":
                    detail = db.execute("SELECT details FROM jobs WHERE experiment=?", (e["experiment"],)).fetchone()[0]
                    e.update(json.loads(detail))
        target = study.path / "report.json"
        raw = studio.encode(report)
        with tempfile.NamedTemporaryFile(dir=study.path, delete=False) as f:
            f.write(raw)
        os.replace(f.name, target)
        return {"file": f"projects/{study.name}/report.json", "fits_browser": len(raw) <= 8*1024**2}


def invoke(study, name, args):
    if name in READ or (name=="run_series" and args.get("dry_run") is True):
        return dispatch(study, name, args)
    # Serialize MCP writes across sessions of the same project, including finalization.
    # Do not hold a database transaction while a simulation runs.
    with (study.path/"mcp-write.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        return dispatch(study,name,args)


def dispatch(study, name, args):
    opts = dict(args)
    page = None
    if name=="get_budget" and ("offset" in opts or "limit" in opts):
        offset, limit = opts.pop("offset",0), opts.pop("limit",64)
        studio.demand(type(offset) is int and offset>=0 and type(limit) is int and 1<=limit<=256, "分页范围无效")
        page = (offset,limit)
    game = opts.pop("game", None) if name == "get_results" else None
    if name == "submit_strategy":
        probe(opts["code"])
    token = "mcp_" + studio.sha(studio.encode([name, sorted(opts.items())]))
    if name=="run_series":
        result = series.run_series(study,**opts)
        if result["status"]=="preview":
            return result
    elif name=="compare_versions":
        return series.compare_versions(study,**opts)
    else:
        result = study.call(token, name, opts)
    if name == "get_rules":
        result["series"] = dict(games=list(series.SIZES),default_games=series.DEFAULT,scenarios=list(studio.BENCHMARKS),
                                games_per_series=64,tools=["run_series","compare_versions"],
                                guide="batch 是首场批次。每场换骰、重置记忆。单场无法估计波动。连续学习可用原 10 个场景的 run_experiment 打 100 至 5000 偶数局。")
        result.update(pools=POOLS,tracks=tracks(),guide=GUIDE,example={"code": SAMPLE, "note": "能叫 4 个 1 就叫，否则开骰。"},
                      costs="本机模拟每局消耗 1 个研究名额。此工具不调用语言模型。外部助手的费用另算。")
    elif name == "get_budget":
        result.update(project=study.name)
        if page is not None:
            offset,limit=page
            total=len(result["experiments"])
            result["experiments"]=result["experiments"][offset:offset+limit]
            result["page"]=dict(offset=offset,limit=limit,total=total,next_offset=offset+limit if offset+limit<total else None)
        for job in result["experiments"]:
            if job["status"] == "pending":
                path = study.runfile(job["experiment"])
                if path.is_file():
                    try:
                        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
                            job["completed"] = studio.lab.progress(db)["games"]
                    except (sqlite3.Error, TypeError):
                        job["completed"] = None
    elif name == "get_results":
        if result["status"] == "done":
            result.update(evidence(study, result["data"], game))
        else:
            result["next"] = TIPS.get(name,TIPS["run_experiment"])
    if name not in READ:
        try:
            result["report"] = snapshot(study)
        except (OSError, sqlite3.Error, ValueError) as e:
            result["report_warning"] = f"已记账。报告快照未更新，检查存储和记录后重试同一请求。{str(e)[:120]}"
    return result


async def serve(study):
    server = Server("dicelab", version="1.1", instructions=GUIDE)

    @server.list_tools()
    async def tools():
        return list(definitions())

    @server.call_tool()
    async def call(name, arguments):
        try:
            result = await asyncio.to_thread(invoke, study, name, arguments)
            failed = result.get("status") == "failed"
            if failed:
                result["next"] = TIPS.get(name,TIPS["run_experiment"])
        except (ValueError, TypeError, KeyError, OverflowError, studio.Fault, OSError, sqlite3.Error) as e:
            failed = True
            result = {"error": str(e)[:240], "next": TIPS.get(name, "请重新检查工具列表和参数。")}
        msg = json.dumps(result, ensure_ascii=False, allow_nan=False)
        return types.CallToolResult(content=[types.TextContent(type="text", text=msg)],
                                    structuredContent=result, isError=failed)

    async with stdio_server() as (inp, out):
        await server.run(inp, out, server.create_initialization_options())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("project", nargs="?", default="beginner")
    cli.add_argument("--root", type=Path, default=studio.HERE / "projects", help="由本地主机指定，仅用于隔离测试")
    options = cli.parse_args()
    if options.project.lower() == "switch-study":
        cli.error("这是内置研究档案，请使用新的项目名。")
    asyncio.run(serve(studio.Study(options.project, options.root.resolve())))

