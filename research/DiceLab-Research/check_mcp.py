"""End-to-end MCP checks with the official SDK. All simulated games use temporary files."""
import argparse
import asyncio
import html
import json
import os
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
COMMAND = HERE / "dicelab-mcp.command"
EXPECTED = {"get_rules", "get_budget", "submit_strategy", "run_experiment", "get_results", "finalize_strategy", "run_series", "compare_versions"}
PROMPT = ("我没玩过吹牛骰。请先调用 DiceLab 的 get_rules 和 get_budget，带我用一手具体的骰子理解怎么叫、"
          "什么时候开。把我的想法写成一张策略卡，列明实际叫法。等我确认，再提交并请 17 号陪练打 100 局。"
          "告诉我赢了多少，挑一局按顺序讲清每一步，给我一个可改的地方。换陪练或增加局数先问我，暂不定稿。")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


async def check(root, extended):
    # Use an actual child process via the user's launcher. No direct server imports.
    config = StdioServerParameters(command="/bin/zsh", args=["-f", str(COMMAND), "qa", "--root", str(root)],
                                   env={"DICELAB_MCP_PYTHON": sys.executable}, cwd="/")
    async with stdio_client(config) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            init = await session.initialize()
            tools = (await session.list_tools()).tools
            require(len(tools) == len(EXPECTED) and {t.name for t in tools} == EXPECTED, "八个工具发现不完整")
            print(f"  {init.serverInfo.name} · MCP {init.protocolVersion} · {len(tools)} 个工具")
            async def use(name, bad=False, **args):
                result = await session.call_tool(name, args)
                body = result.content[0].text
                require(result.isError == bad, f"{name} 结果异常，{body[:240]}")
                if bad:
                    return body
                require(json.loads(body) == result.structuredContent, f"{name} 双格式回执不一致")
                return result.structuredContent

            rules = await use("get_rules")
            b = await use("get_budget")
            require(b["available"] == 1_000_000 and not b["versions"], "自检项目不为空")
            if extended:
                for invalid in ("import os", "def decide(o): return 999", "def decide(o): return 0"):
                    await use("submit_strategy", bad=True, code=invalid, note="错误投稿")
                require(not (await use("get_budget"))["versions"], "无效投稿不应建版")
            v = await use("submit_strategy", **rules["example"])
            job = {"scenario": "ppo", "games": 100, "version": v["version"], "batch": 1}
            result = await use("run_experiment", **job)
            require(result["status"] == "done", "未完成 100 局")
            info = await use("get_results", experiment=result["experiment"])
            require(info["opponent_openings"]["total"] == 50, "先手座次不平衡")
            require(info["sample"]["actions"][-1]["move"] == "开骰", "开骰动作缺失")
            require("dice" not in json.dumps(info), "超出公开反馈范围")
            require((await use("get_budget"))["used"] == 100, "实验计数不符")
            print(f"  临时 V1 对 17 号陪练，100 局 {result['wins']} 胜。读取了第 {info['sample']['game']} 局。")
            if not extended:
                return
            await use("get_results", bad=True, experiment="E0001", game=101)
            await use("submit_strategy", bad=True, code="def decide(o): return 19", note="非法出招")
            await use("run_experiment", bad=True, **dict(job, games=101))
            await use("run_experiment", bad=True, **dict(job, secret="unknown"))
            await use("run_experiment", bad=True, **dict(job, scenario="hidden"))
            await use("run_experiment", **job)
            require((await use("get_budget"))["used"] == 100, "重复扣费")
            second = await use("run_experiment", **dict(job,scenario="probability"))
            v2 = await use("submit_strategy", code='def decide(o): return 17 if 17 in o["legal_actions"] else 0',
                           note="将 4 个 1 改成 3 个 5")
            trial = await use("run_experiment", **dict(job, version=v2["version"]))
            await use("finalize_strategy", bad=True, experiment=trial["experiment"], version=1)
            final = await use("finalize_strategy", experiment=trial["experiment"], version=2)
            require(final["replayed"] and final["digest"] == v2["digest"], "定稿重放失败")
            await use("run_experiment", bad=True, **dict(job, batch=2))
            await use("submit_strategy", bad=True, code='def decide(o): return o["legal_actions"][-1]', note="定稿后")
            summary = await use("get_budget")
            require(summary["used"] == 300 and summary["available"] == 999700 and not summary["reserved"],
                    "项目额度有误")
            r = await use("get_results", experiment=trial["experiment"], game=7)
            require(r["sample"]["game"] == 7, "指定局号未生效")
            print(f"  V1 对概率型 100 局 {second['wins']} 胜，V2 对 17 号 100 局 {trial['wins']} 胜。")
            print(f"  定稿 {final['experiment']} 通过重放，项目额度剩余 {summary['available']} 局。")
    # Compare the browser report to the original full verification routine.
    import studio
    s = studio.Study("qa", root)
    require(s.export() == json.loads((s.path / "report.json").read_bytes()), "导出数据不一致")


def guide(path):
    command = {"command":"/bin/zsh", "args":["-f",str(COMMAND),"beginner"]}
    generic = json.dumps({"mcpServers":{"dicelab":command}}, indent=2, ensure_ascii=False)
    toml = '[mcp_servers.dicelab]\ncommand = "/bin/zsh"\nargs = ' + json.dumps(command["args"], ensure_ascii=False)
    page = (HERE / "mcp-guide.html.in").read_text(encoding="utf-8")
    for key, content in dict(GENERIC=generic, TOML=toml, PROMPT=PROMPT,
                             MANUAL=(HERE.parent.parent / "MCP.html").as_uri(),
                             PLAY=(HERE.parent.parent / "DiceLab.html").as_uri(),
                             REVIEW=(HERE.parent.parent / "自主研究.html").as_uri(),
                             LOCATION=str(HERE / "projects" / "beginner" / "report.json")).items():
        page = page.replace("{{"+key+"}}",html.escape(content))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="使用临时项目自检，不消耗实际项目额度")
    parser.add_argument("--full", action="store_true", help="测试退回、换陪练、改版和冻结")
    parser.add_argument("--guide", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="DiceLab 临时项目 ") as tmp:
        asyncio.run(check(Path(tmp).resolve(), args.full))
    if args.guide:
        guide(args.guide)


if __name__ == "__main__":
    main()

