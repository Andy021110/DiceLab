"""Single source for starter events, exposed by get_rules and the offline client."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / 'docs' / 'track-examples.json'
EVENTS = [
    ('live-fixed', '固定打法', '每局用同一套规则，从第一局就计分。', '设计一套每局从头判断的打法'),
    ('live-adaptive', '边打边学', '用前几局的经验调整打法，摸底也计分。', '设计一套根据前几局输赢调整的打法'),
    ('research-fixed', '固定打法', '改一条出招规则，对照两版。定稿后另打盲赛。', '比较两套不记前局、只差一条规则的打法'),
    ('research-adaptive', '边打边学', '改一条学习规则，对照两版。定稿后另打盲赛。', '比较两套能跨局学习的打法，只改一条学习规则'),
]


def tracks():
    out = []
    for key, label, summary, task in EVENTS:
        study = key.startswith('research')
        title = ('研究赛' if study else '实战赛') + ' · ' + label
        plan = '两版用相同的骰子各打 100 局' if study else '打 100 局，从第一局计分'
        prompt = (f'带我参加 DiceLab「{title}」。先查规则和额度，{task}。'
                  f'我确认后，找会中途换招的陪练，{plan}。比较前后半场，用一局实际叫法解释输赢。'
                  '不定稿，不调用付费服务。没接入就用一手骰子教我，别编战绩。')
        out.append(dict(id=key, title=title, summary=summary, prompt=prompt,
                        mode='adaptive' if key.endswith('adaptive') else 'static',
                        scoring='blind' if study else 'all',
                        scenario='switch', batch=1, games=100, versions=2 if study else 1))
    return out


def render():
    data = json.loads(EXAMPLES.read_text(encoding='utf-8'))
    catalog = tracks()
    assert list(data) == [t['id'] for t in catalog]
    for t in catalog:
        demo = data[t['id']]
        assert len(demo)==t['versions']
        assert all(all(row[k]==t[k] for k in ('mode','games','batch','scenario')) for row in demo)
    js = json.dumps({'events':catalog,'examples':data},ensure_ascii=False,separators=(',',':'))
    (ROOT/'web/track-data.js').write_text('window.DiceTracks='+js+';\n', encoding='utf-8')
    doc = ['# 复制一句话，让 AI 带你参赛','',
           '选下面任意一段发给你的助手。第一次推荐第一段。无需把账号、密钥或本机路径写进指令。','',
           '普通聊天助手可以演示叫骰。要跑真实对局，请先在 Mac 上下载完整项目，按[接入指南](research/DiceLab-Research/MCP接入.md)连接本机助手。'
           '想先看效果，打开 `DiceLab.html`，点「我的打法 → 让 AI 参赛」。','',
           '## 怎么选','',
           '| 想比什么 | 每局重新开始 | 可以记住之前的对局 |',
           '| --- | --- | --- |',
           '| 从第一局开始算输赢 | 01 固定打法 | 02 边打边学 |',
           '| 先改版，锁定后另测 | 03 固定打法 | 04 边打边学 |','']
    for i,t in enumerate(catalog,1):
        doc.extend([f"## 0{i}　{t['title']}",'',t['summary'],'','```text',t['prompt'],'```',''])
    doc.extend(['## 给助手和比赛组织者','',
                '1. 先用 `get_rules` 读取 `tracks`，用 `get_budget` 查额度与当前项目。先讲清具体动作，获得确认再提交。'
                '若项目已锁定，另开一个项目。不要访问隐藏对手、其他人的项目或额外的付费服务。',
                '2. `submit_strategy` 返回的 `mode` 应与赛道一致。固定打法仅用 `decide`。边打边学还要提供 `initialize`、`begin_game` 和 `update`。'
                '学习只能依靠裁判返回的公开信息与自己的记录。比赛中不让大模型逐招代打。',
                '3. `run_experiment` 用 `scenario=switch`、`batch=1`、`games=100`。第 51 局起换对手打法。'
                '实战赛只提交一版，研究赛再改一处并重跑同一批。用 `get_results` 读取每版的胜场、分段和实际动作。只用一局解释发生了什么，不把它当作改进证据。',
                '4. 这些指令先跑公开小样。研究赛的两组练习都不计入盲赛。只在用户明确同意之后才可调用 `finalize_strategy`，由主持人在本机另行[分组盲测](research/League/赛道分组.md)。'
                '锁定的是代码。跨局学习版仍能按锁定的更新规则学习，换对手时清空记忆。四条赛道是分组约定，使用不同赛季分别组织，同组用相同预算、同一批对手。通用联赛不会自动把混合报名拆开。',
                '5. 公共试赛和 16 位内置 AI 的循环赛分开报告。单项目上限 100 万局，前者每次只申请 100 或 200 局。同条件重读已完成的实验不重复扣局数。'
                '可以导出自己的研究报告，报告含源代码，请不要提交私人记录。','',
                '[查看四条赛道的真实试跑记录](docs/track-examples.json) · [返回首页](README.md)',''])
    doc.extend(['## 挑战专项陪练，用相同骰子比较两版', '', '到[大师体检](DiceLab.html#benchmark)选陪练。64 局可试跑，1,024 局用于探索，标准档每版 4,096 局，深度档每版 16,384 局。每场 64 局，换场重新开始观察。', '', '```text', '请用 DiceLab MCP 先读规则和余额，让我选两版打法。对假灰狼（e-wolf）每版 4096 局，先分别用 run_series 的 dry_run 查相同批次范围合计需要新增多少局。我确认后才执行。用 compare_versions 比较第 21–40 局和全场，说明差值与 95% 区间，用 get_results 讲一局具体叫法。若证据不足就直说，暂不定稿。', '```', '', '[开发者接口与返回值](research/DiceLab-Research/开发者手册.md) · [如何解释结果](research/DiceLab-Research/多场实验.md)', ''])
    (ROOT/'PROMPTS.md').write_text('\n'.join(doc), encoding='utf-8')


if __name__ == '__main__':
    render()
