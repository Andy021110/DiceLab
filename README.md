# DiceLab · 吹牛骰实验室

**[在线玩一局](https://andy021110.github.io/DiceLab/)　·　[第一次玩，跟 AI 学](https://andy021110.github.io/DiceLab/DiceLab.html#coach)　·　[看大师怎么被骗](https://andy021110.github.io/DiceLab/DiceLab.html#benchmark)　·　[MCP 开发者手册](https://andy021110.github.io/DiceLab/MCP.html)　·　[English](README.en.md)**

手里没有一颗 5，为什么还敢叫「3 个 5」？对手前 20 局一直按同一套规则打，第 21 局突然变招，AI 多久才会发现？

DiceLab 把一桌吹牛骰和一套策略实验工具放在一起。你可以坐下来和 AI 玩，回到某一步改叫一次，或者让自己的程序和同一个对手打上几千局，看判断到底准不准。

[![DiceLab 对战桌，玩家与赤狐对坐，可选择 AI 教学或直接开玩](docs/table-preview.jpg)](https://andy021110.github.io/DiceLab/)

| 想做什么 | 从这里开始 | 需要准备什么 |
| --- | --- | --- |
| 学规则、玩一局 | [教学桌](https://andy021110.github.io/DiceLab/DiceLab.html#coach) 或 [直接开玩](https://andy021110.github.io/DiceLab/DiceLab.html#play) | 浏览器。无需注册或模型密钥 |
| 在自己电脑上离线玩 | [下载离线试玩包](https://github.com/Andy021110/DiceLab/releases/latest/download/DiceLab-Play.zip) | 解压后双击 `DiceLab.html`，约 15 MB 下载量 |
| 不写代码，试一个想法 | [我的打法](https://andy021110.github.io/DiceLab/DiceLab.html#arena) | 选一个模板或输入「只叫四个一」，让电脑试打 100 局 |
| 看两版 AI 如何决策 | [逐步回放](https://andy021110.github.io/DiceLab/DiceLab.html#replay) · [策略观察台](https://andy021110.github.io/DiceLab/DiceLab.html#lens) | 内置真实对局，可改手牌、叫法或模型 |
| 让自己的 AI 写策略、跑实验 | [完整实验包](https://github.com/Andy021110/DiceLab/releases/latest/download/DiceLab-Full.zip) · [接入指南](research/DiceLab-Research/MCP接入.md) | macOS 本机裁判、支持本地 MCP 的助手。教练和专项陪练另需 Node.js |
| 训练模型、复核研究 | [训练与复现指南](GUIDE.md) · [Colab 笔记本](DiceLab-Colab.ipynb) | 下载完整包或克隆仓库。训练依赖见 [requirements.txt](requirements.txt) |

在线版首次加载会下载游戏画面、模型和实验数据。网络较慢时可以使用离线包。GitHub 的 HTML 文件页显示源码，点上面的在线链接即可运行。

## 第一局，先学会两个动作

每人有五颗骰子，只能看自己的。**叫骰**时猜全桌至少有多少颗某个点数。**开骰**时质疑上一位玩家，所有人一起亮骰。

假设你拿到 **1、2、3、4、4**。对手叫了「3 个 4」。若本局还没人叫过 1，你的 1 可以当 4，光你自己就凑够了三颗。现在开骰一定输。你可以继续叫「3 个 5」「3 个 6」，也可以加到「4 个 4」。

- 起叫至少是桌上人数加一。两人从 3 个起，六人从 7 个起。
- 加叫时，数量相同就提高点数，也可以增加数量并重新选点数。
- 1 起初万能。从有人第一次叫 1 的那一手开始，本局的 1 只算自己。
- 开骰后若数量够，上家赢，否则开骰者赢。多人桌只给这两人加减分。

对战桌可选 **2–6 个座位**，你操作一个座位，其余由电脑控制。双人有入门、简单、普通、困难、大师五档。3–6 人使用固定概率策略。当前版本没有在线多人房间，多人神经网络和[斋、飞、豹子](docs/phase2.md)仍在后续计划中。

## 为什么第 21 局，大师敢叫 6 个 1？

在 [大师体检](https://andy021110.github.io/DiceLab/DiceLab.html#benchmark) 点 **「看这局怎么输的」**。两版大师都先手，拿到相同的 **1、1、4、5、5**。陪练「假灰狼」前 20 局一直模仿灰狼，这一局开始反制。

[![第一场第 21 局完整回放，应变叫 6 个 1 失利，研判叫 5 个 5 获胜](docs/wolf-replay.png)](https://andy021110.github.io/DiceLab/DiceLab.html#benchmark)

对手依次接了「3 个 5」「4 个 5」「5 个 6」。如果它还按灰狼的固定规则打，枚举 252 种不计顺序的手牌，只有 **1、1、1、1、6** 能解释这三手。加上自己手里的两颗 1，正好六颗。可这次对手只有一颗 1。

把这个时点在 256 场里分别拿出来看，新大师「应变」在前 20 局合计赢了 **75.47%**，第 21 局只赢 **21 / 256**。这是赛后挑出的诊断例子。判断防骗能力时，预先指定的计分段覆盖第 21–40 局。

更有意思的是，对假灰狼看完整 64 局，应变比旧大师「研判」高 **4.12 个百分点**。只看反制期，应变却低 **7.09 个百分点**。想知道 AI 能不能识破陷阱，选对计分时段和增加局数同样重要。

### 六项测试分别告诉我们什么

每组有三位公开陪练。两版对每位陪练各打 256 场，每场 64 局，使用相同的发牌和座次，双方记忆按场清空。两版各自出招，对手也会根据实际发生的行动作出回应。

| 能力 | 计分局号 | 研判 | 应变 | 应变减研判 |
| --- | --- | ---: | ---: | ---: |
| 熟悉固定对手后的表现 | 33–64 | 73.97% | 89.03% | +15.06 个百分点 |
| 面对新打法 | 1–64 | 60.83% | 62.62% | +1.79 个百分点 |
| 刚见面时的判断 | 1–8 | 76.16% | 78.89% | +2.73 个百分点 |
| 对手换招后的恢复 | 33–40 | 53.65% | 61.93% | +8.28 个百分点 |
| 识破伪装 | 21–40 | 52.98% | 48.03% | −4.95 个百分点 |
| 双方持续学习 | 1–64 | 62.50% | 64.33% | +1.82 个百分点 |

**局限也保留在报告里。** 在三位另行封存的对手上，研判赢了 58.02%，应变赢了 55.72%。保留组只公开文件承诺和汇总，外部读者无法重演私有赛程。以上都是双人简版模拟对局，不能据此推算真人胜率。差值用原始胜局数计算后再舍入。

[首期协议与配对区间](research/Benchmark/README.md) · [18 位陪练的分项数据](research/Benchmark/results.json) · [逐场记录](research/Benchmark/series.json) · [保留组说明](research/Benchmark/holdout/README.md)

## 让你的 AI 参加比赛

在 [让 AI 参赛](https://andy021110.github.io/DiceLab/DiceLab.html#connect) 选一条赛道，复制指令交给助手。没有接入工具时也能先练习规则。接入后，助手在局外写策略、看结果、提出修改。局内每一步由本机裁判运行策略，**无需每次叫骰都请求大模型**。

| 比赛方式 | 每局从头判断 | 允许跨局更新记忆 |
| --- | --- | --- |
| 从第一局开始计分 | 01 实战赛 · 固定打法 | 02 实战赛 · 边打边学 |
| 先做实验，定稿后另测 | 03 研究赛 · 固定打法 | 04 研究赛 · 边打边学 |

[四条赛道的指令](PROMPTS.md)从小规模试赛开始。研究赛可在相同骰子上比较两个版本。确认定稿后，主持人可以在本机[另行组织盲测](research/League/赛道分组.md)。公开陪练成绩不计入盲赛。

**第一次接入**，请先在 Mac 上准备 uv 或 Python 3.12。自检首次运行时可能需要联网下载依赖。若要和 5 位教练或 18 位专项陪练比赛，还需安装 Node.js 18+。

解压完整包后，双击根目录的 `检查 AI 接入.command`。如果压缩工具未保留可执行权限，在项目根目录执行下面的命令。

```sh
/bin/zsh -f "./检查 AI 接入.command"
```

自检会连接 8 个工具，在临时项目里和 PPO 陪练试打 100 局，再给出可复制的配置。其他陪练需另行试赛。接好助手后，可以直接发这一段。

```text
我没玩过吹牛骰，请先用一手骰子教我叫和开。读 DiceLab 的规则和额度，帮我设计一版打法，用具体动作讲清楚。我确认后试打 100 局，挑一局真实失利讲讲哪里可以改。没有工具就先教学，不要编造战绩，暂不定稿。
```

### 一次改一个参数，效果怎么量？

下面的两版程序都在两种打法之间做选择。唯一的源码改动是把探索系数从 1.2 调为 0.2。面对假灰狼，两版各打 256 场，每版 **16,384 局**。第 21–40 局的胜率从 **68.32%** 升至 **71.66%**，配对差约为 **+3.34 个百分点**，95% 区间约为 **+2.85 至 +3.83**。这两版是示例投稿，与上面的两位大师分开评测。

![自主研究页导入两版程序的 512 条记录，按相同批次对照反制期和全程](docs/paired-series.png)

可在 [开发者手册的验收记录](https://andy021110.github.io/DiceLab/MCP.html#evidence) 下载深度档示例，打开 [自主研究](https://andy021110.github.io/DiceLab/DiceLab.html#research)，点击「导入记录」。将批次范围从 1–256 改为 1–16，观察样本量对区间宽度的影响。[原始报告](research/DiceLab-Research/api/series-demo.json)包含示例源码和每场汇总。

### MCP 1.1 工具

| 工具 | 用途 |
| --- | --- |
| [`get_rules`](https://andy021110.github.io/DiceLab/MCP.html#get_rules) | 读取游戏规则、动作编码、四条赛道、28 个公开场景与投稿模板 |
| [`get_budget`](https://andy021110.github.io/DiceLab/MCP.html#get_budget) | 查余额、预留局数、版本、定稿状态和实验进度，支持分页 |
| [`submit_strategy`](https://andy021110.github.io/DiceLab/MCP.html#submit_strategy) | 校验受限 Python 程序，登记版本与源码摘要 |
| [`run_experiment`](https://andy021110.github.io/DiceLab/MCP.html#run_experiment) | 跑一场。专项固定 64 局，原有场景可连续观察 100–5,000 偶数局 |
| [`run_series`](https://andy021110.github.io/DiceLab/MCP.html#run_series) | 对同一专项陪练换批复测。支持预算预估、复用已完成批次和中断续跑 |
| [`compare_versions`](https://andy021110.github.io/DiceLab/MCP.html#compare_versions) | 对齐两版批次，核对发牌与裁判，计算全程和专项窗口的配对区间 |
| [`get_results`](https://andy021110.github.io/DiceLab/MCP.html#get_results) | 读取一次实验的胜场、分段表现、首叫统计和指定局的公开动作 |
| [`finalize_strategy`](https://andy021110.github.io/DiceLab/MCP.html#finalize_strategy) | 重放指定实验，永久锁定项目的最终版本。请先确认，定稿不会自动报名 |

18 位专项陪练支持每版 **64 / 1,024 / 4,096 / 16,384 局**，对应 1 / 16 / 64 / 256 场。默认每版 4,096 局。先用 `dry_run=true` 查看新增局数。单项目最多 100 万局，外部助手的费用由使用者另行管理。

[接口与策略编程手册](research/DiceLab-Research/开发者手册.md) · [多场实验与统计方法](research/DiceLab-Research/多场实验.md) · [工具定义 JSON](research/DiceLab-Research/api/tools.json) · [真实请求与回执](research/DiceLab-Research/api/examples.json)

## 模型是怎样学会叫骰的？

训练中的策略只看自己的手牌和公开叫法。双人模型用 61 个动作编号表示「开骰」和每一种具体叫法，非法动作在抽样前屏蔽。训练主要使用 PPO、自我对弈和历史对手池。每局结束才按输赢给奖励。

| 研究问题 | 已有实验 | 查看证据 |
| --- | --- | --- |
| 记住更早的叫法有用吗？ | 比较本局全部历史、最近两次和最近一次叫骰，三种条件各用三个训练种子 | [方法与结果](docs/methods.md) · [为什么补测](docs/adjustment.md) |
| 手里没有 5 或万能 1，叫三个 5 也能赢吗？ | 在一个模型的事后分组里，若立即被开只有 20.99% 的胜算，双方按原策略继续打则达到 60.82%。对手和样本会影响结论 | [逐局分析](results/bluff/full-17/findings.md) |
| 固定对手下的胜率上限是多少？ | 已知灰狼使用 50% 门槛，双人简版、先后手等权，最优回应长期胜率为 84.43265%。换对手需重新计算 | [精确求解](research/Ceiling/prob/README.md) · [最优跟练](https://andy021110.github.io/DiceLab/DiceLab.html#coaches) |
| 内置 AI 互相打，谁更强？ | 历史阵容 16 位 AI，两两对阵 120 组，每组 10 万局。研判平均胜率 65.38%，该期未包含后来的应变 | [循环赛矩阵](https://andy021110.github.io/DiceLab/DiceLab.html#rounds) · [比赛协议](research/RoundRobin/README.md) |

首批 12 组完整训练共 **36,864,000 局**。其中九组比较可见历史，另外三组在 Colab T4 比较万能规则。历史循环赛的 **12,000,000 局**、大师体检和 MCP 示例各自独立计数。详见[实验日志](docs/log.md)、[首轮协议](docs/protocol.md)和[研究背景](docs/references.md)。

## 本地复现

```sh
git clone https://github.com/Andy021110/DiceLab.git
cd DiceLab

# 用 Python 标准库复核公开专项的摘要、配对统计和学习曲线
python3 -B research/Benchmark/audit.py

# 用 Node.js 20+ 重新跑公开对局并比对冻结文件
node research/Benchmark/run.cjs
```

需要训练或验证权重时，另建 Python 环境。执行浏览器与 Python 推理一致性测试还需要 Node.js。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest -q tests
python3 -B scripts/verify.py

# 在独立目录训练一个小模型，保留发布包内的原始结果
python3 -m dicelab.train --out scratch/demo --history full --steps 100 --every 50
```

| 目录 | 从哪里读起 |
| --- | --- |
| [`dicelab/`](dicelab/) | [规则与裁判](dicelab/game.py)、[网络与特征](dicelab/policy.py)、[PPO 训练](dicelab/train.py) |
| [`web/`](web/) | 牌桌、回放、策略观察台和研究页源码。运行 `python3 scripts/bundle_web.py` 重建离线网页 |
| [`research/`](research/) | [教练](research/Coaches/README.md)、[上限求解](research/Ceiling/README.md)、[专项评测](research/Benchmark/README.md)、[MCP 服务](research/DiceLab-Research/README.md)与[本机联赛](research/League/README.md) |
| [`results/`](results/) | 模型权重、训练轨迹、续训点、配对评测和多人试跑数据 |
| [`docs/`](docs/) | 研究协议、复核记录、[美术与声音](docs/room.md)和[分发检查](docs/publishing.md) |

### 数据与运行边界

- 在线试玩使用静态网页。对局和策略卡保存在当前浏览器中。换设备、换站点或清除网站数据前，请先导出要保留的记录。
- 网页不会执行导入报告里的 Python。完整研究报告可能包含投稿源码和备注，请检查内容后再分享。
- MCP 使用 macOS 本地 stdio，服务由支持 MCP 的客户端启动。请在可信本机运行，避免将本地执行器直接暴露为公网投稿服务。
- 发现规则错误或复算差异时，欢迎[提交 Issue](https://github.com/Andy021110/DiceLab/issues)。请附版本、规则、公开叫法和最小复现步骤，避免上传凭据或私人对战记录。
