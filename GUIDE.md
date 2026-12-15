# DiceLab 使用与复现实验指南

[项目首页](README.md) · [四条赛道指令](PROMPTS.md) · [全员循环赛](research/RoundRobin/README.md)

**第一次玩，点 [AI 教我玩一局](教我玩一局.html)**。看到下方五颗骰子就可以开始。选错可以重来，示范局不计分。无需登录、下载模型或输入密钥。也可以[看新手图解](新手图解.html)。

**想直接玩，打开[对战桌](DiceLab.html#play)**。双人桌点「选对手」或对手名字，按「入门 → 简单 → 普通 → 困难 → 大师」选一档，摇骰就能开始。第一次默认「普通」，以后会记住手动选的难度。也可以点「指定教练」选一位陪你练。[分档依据](research/Levels/README.md)和[教练训练成绩](教练训练成绩.html)可单独查看。

**想挑战最强档**，选择「大师」即可对战应变。你即使中途换招，它也会继续判断。浏览器保留之前的观察。想从零开始，在「指定教练」里点「清除应变的记忆」。上一版研判仍可单独挑战。[新大师成绩与限制](research/Coach-Peak/README.md)单独记录。

**想看看大师会不会上当**，点「实验室 → 实验结果 → [大师体检](大师体检.html) → 看这局怎么输的」。左右对照两版大师的叫法。点「换骰再测 64 局」重新打，已发布的成绩不变。也能从双人桌「选对手 → 指定教练 → 专项陪练」进入。选名字后点「和它打一局」对应的按钮，即可上桌。每位专项陪练在当前网页各自记住练习进度，满 64 局或刷新后重新开始。想从头练，可以在指定教练里清除当前陪练的记忆。

**想用 AI 挑战陪练**，选定对手后点「用我的 AI 挑战…」。把指令粘贴给[已连接 DiceLab 的助手](research/DiceLab-Research/MCP接入.md)。每场固定 64 局，可以选试跑、探索、标准或深度，单版最多 16,384 局。每场重新观察，分开计分。想接入自己的程序，打开 [MCP 开发者手册](MCP.html)。导出研究记录后，在「实验室 → 自主研究」里点「导入记录」查看。详见[首期成绩与限制](research/Benchmark/README.md)。

**想自己练到最优**，点「选对手 → 指定教练 → 跟着最优解打灰狼」，也可以在[教练训练成绩](教练训练成绩.html)换另外两位固定对手。每次轮到你，按钮会标出建议的动作。点建议能比较赢面。只有自己确认才出招。你改了叫法，下一步按实际局面重新计算。跟练的对手规则已知，实战大师要自己观察。

学完点「帮我想个打法」，按蓝色按钮就能让电脑试 100 局。先换灰狼，再试「看骰子再叫」。点一局看双方叫了什么，或者点「用这招和赤狐玩一局」，自己按提示出招。双人桌只给建议，最后一步由你确认。

已有成绩可以在[我的打法](我的打法.html)回看。浏览器保存最近 50 场试赛，清理网站数据、移动单文件或换浏览器可能使记录不可见。想留住打法，点「保存打法」再点「定稿并下载」。试赛使用双人简版。自然语言输入由本地模板处理，可以试「只叫四个一」「开局先叫 3 个 6」「稳一点」。遇到没听懂的指令可以改选例子。

## 实验与进阶玩法

主导航始终有四项，依次是「对战桌」「我的打法」「逐步回放」「实验室」。进入「实验室」后，在下方选择「实验结果」「策略观察台」「训练曲线」或「自主研究」。牌桌默认赤狐使用 full-17，练习场赤狐使用 full-29，灰狼按 50% 门槛判断。想挑战特定版本，进入「实验结果」，选好模型后点「挑战它」。从实验室临时挑战不会改掉保存的难度。带着自己的打法回桌时，两种赤狐和五位教练都会沿用对应角色，教练从牌桌记录继续观察。其他陪练会换成当前双人桌的赤狐。自己打的这一局不会更新训练权重。

- [练习复测](docs/log.md)记录了两种打法对两位固定对手的成绩，附[复算结果](docs/beginner-study.json)。
- [接入自己的 AI](接入其他AI.html)需要支持本机 MCP 的客户端。Mac 解压后双击「检查 AI 接入.command」，按[接入指南](research/DiceLab-Research/MCP接入.md)操作。是否调用外部服务由用户决定。研究局数和外部模型费用分别管理。
- [赛季榜](赛季榜.html)展示本机演练。想带自己的定稿参加，在 Mac 双击「参加本机联赛.command」，按 [联赛说明](research/League/README.md)选择文件。比赛在可信本机进行，适合离线试跑。使用与原比赛相同的 Python 版本复核动作。
- 直接玩和练习只需 DiceLab.html，其他 HTML 快捷入口需要留在同一目录。下面的命令只供开发者复现。

[打开 2～6 人对战桌](DiceLab.html)　[看摇骰演示](多人摇骰演示.mp4)　[二期规则草案](docs/phase2.md)　[阅读图文研究报告](研究报告.html)　[实验日志](docs/log.md)　[研究背景](docs/references.md)　[Colab 训练笔记本](DiceLab-Colab.ipynb)

双击 HTML 文件即可离线使用，无账号、无后端。若聊天软件只显示代码，在 Chrome 或 Safari 中打开文件。研究报告与对战桌分别嵌有自己的数据。保留相对目录可通过报告访问代码、协议和原始记录。

## 这一步怎么走

[看 26 秒操作演示](下一步演示.mp4)　[打开策略观察台](策略观察台.html)　[从第 1,118 局第 4 步看起](DiceLab.html#replay)

- **自己玩**　轮到你时看灯泡旁的具体建议。点「填入叫法」或「选中开骰」只会预选，最后仍由你按桌上的按钮确认。点建议可以逐招比较，也可以收起。小屏上点建议展开操作。
- **看实验**　回放标出实际选择。训练曲线和实验结果提供「看下一步」入口，带所选模型比较两局样例。在观察台可以改手牌、叫法或模型。点击「对比 37 招」可按列排序、导出全部合法动作，招数随局面变化。
- **看逐局记录**　在「实验结果 → 自己做一组实验」完成后，点「逐局看具体动作」，切换牌局对和先后手。点蓝色的观察模型动作，查看这一刻可以怎么走。对手与观察模型不同时，右侧的胜率是另设双方使用同一模型的对照估计。自主研究页的内置实验则直接读取归档动作。

双人桌先显示**模型常选**，即原策略选择概率最高的一步。逐招计算完成后显示**本手建议**，按预计胜率排序。假设第 1,118 局第 4 步由你决定，全历史 17 号最常选「叫 5 个 6」（选择概率 76.95%，预计胜率 31.49%），而「开骰」的预计胜率为 68.48%。这个差别也是观察台默认样例的看点。

估算只用行动方的手牌和当时的公开叫法。用所选模型推断对方可能的手牌，指定当前动作，再按双方都使用该模型的方式计算最终胜率。无法区分最高两招时会标记范围重叠。上下界反映尚未展开的分支，不衡量对手行为与假设的偏差。3～6 人桌只给固定 50% 门槛的概率打法建议。


## 怎么玩

[夜场桌美术和声音](docs/room.md) · [看一局带音乐的六人实战](多人摇骰演示.mp4)

在「对战桌」底部选择 2～6 人，浏览器会记住人数。结算后点「换桌」可重新选择。你坐在下方，其余座位由电脑控制，目前仅限本机单人游玩。

轻点「直接开玩」，或按住下方红色皮革骰盅左右晃动。全桌一起摇盅，先看自己的五颗。有人开骰时所有人一起亮骰，金边标出计入最后一口的骰子。长按最多连摇四轮，每局只生成一次全桌点数，力度不改变概率。右上角音符可以打开爵士乐，喇叭控制全部声音。支持全屏的浏览器可点四角图标进入全屏。选点数时，手里能算上的骰子会抬起。数字键 1～6 可选点，上下方向键可调数量。开启系统的减少动态效果选项可略过大部分动画。

**双人桌** 随机先手。默认的「本局全部叫骰 · 17」已训练 307.2 万局，17 是训练随机种子。每次轮到它，神经网络会根据自己的牌和可见历史为各个合法动作分配概率。它看不到你的牌，对局时也不会更新模型。在「实验室 → 实验结果」选好模型后点「出招示例」，切换「3 个 5」和「3 个 6」，观察开骰概率如何随第一口变化。点击「策略说明」可看当前对手最常用的开局。打完点「复盘」直接定位到本局最后一次 AI 决策。

**3～6 人桌** 首局你先叫，之后顺时针轮换先手。每个电脑只用自己的手牌和公开历史，计算上家叫法成立的概率。低于自己的门槛就开，否则优先叫最可能成立的一口。点击「本桌玩家」查看各座位的门槛。电脑依次由赤狐、绯羽、灰狼、夜豹、金枭代表。这是固定概率策略，多人 PPO 尚未训练。各人数的本次积分分开记录。

**简版规则** 每人五颗，起叫数量至少是人数加一。下家可以增加数量，或保持数量并提高点数。1 起初万能，叫过 1 后本局取消万能。有人开骰时，全桌合计达到最后叫的数量，上家赢，否则开骰者赢。多人桌只给这两人分别加减 1 分，旁观席得 0 分。[斋飞和豹子](docs/phase2.md)是二期独立进阶桌的草案，当前简版保留原有计数。

- **双人对手**有九个终点模型、三份早期快照和五位教练。每档都有固定对手，同一页面内每个对手独立计分。具体版本可以在实验室或指定教练时选择。只将 AI 自己的手牌与公开信息传给推理函数。浏览器承担裁判工作，本地竞技无法防范主动检查页面内存。

## 从牌桌到实验

[直接打开实验结果](实验结果.html)　[打开自主研究](自主研究.html)　[观看从回放到实验的操作录像](从回放到实验.mp4)

1. **逐步回放**。打完点「复盘」，可跟随行动方、固定某位玩家的视角或看全桌明牌。最近 50 局保存在本机浏览器中，存储受浏览器设置限制。两局自战样例独立于本地记录。选择 #1118 和 #1219，比较第 4 步。后手骰子相同，最近 2 次叫骰相同。全历史 17 号在两局中选开骰的概率分别为 16.90% 和 99.22%。先手实际骰面不同，模型看不到这些骰子。
2. **读懂概率**。蓝色标出实际动作。模型按分布抽取行动，真人回合显示同一局面的模型参照。净得分预测范围是 −1 到 +1。直接开骰的胜率另按 252 种对手手牌计算。已知对手策略时，用叫骰历史更新手牌权重。对手是真人时，「此时开骰的胜率」只显示骰面估计。逐招对比会另标明双方使用同一模型的假设。
3. **分叉模拟**。在有其他合法动作的双人决策点，固定本局双方骰面，选择另一招。每个分支在首个动作之后，都让同一冻结模型接管两方，包括真人。每对模拟共享随机序列，连续做 512 对。胜率差和模拟标准误只描述这手牌与该续打策略。分叉结果使用事后信息，不能当作事前胜率或真人打法的预测。可导出每对轨迹。
4. **策略观察台**。点击「带这一步去策略观察台」，预填当前模型、行动方骰子和此前叫法。可以换一颗骰子、改变某口叫法或切换模型。开局偏好按全部 7,776 种等可能投法加权。规则试验使用[同一批配对数据](results/strategy_trial/实验记录.md)，可检验 21 条首轮开骰规则、检查输赢反转的具体牌局，导入或导出规则 JSON。更改规则只影响试验视图。
5. **训练曲线**。[打开曲线](训练曲线.html)。三组模型分别能看到本局全部叫骰、最近 2 次叫骰和最近 1 次叫骰。双方的每次叫骰都计入，下一局重新开始。可切换五项指标、随机种子或单次训练。曲线可按步查看，阴影标记三个种子的最小值到最大值。开发集用于跟踪训练。最终比较使用第 3,000 步终点，未挑最高胜率。
6. **实验结果**。选一格查看先后手、区间和完整对手表。矩阵展示九个终点模型共同参加的 63 组评测。右侧模型菜单还包括三个中间检查点，归档合计 93 组。选择「挑战它」可在双人桌使用该模型，有未结束的对局时会保留原局。叫骰记录对比并列展示独立训练比较与固定模型的输入干预。规则迁移、多人数试跑、针对性回应各有独立数据和解释。
7. **本机实验**。可选择模型、门槛策略或专门研究过某个终点模型的受限对手。每副牌互换座位各打一盘，可导出全部骰面、叫法与赢家。针对性回应上表按对手视角计算，本机对战显示观察模型胜率。浏览器独立采样，重现本机实验需保持文件版本、种子和选项一致。临时结果不会写入正式归档。
8. **自主研究**。从「实验室 → 自主研究」进入。对照三个策略版本在四组开发实验中的表现，切换累计胜率、分段胜率和「四个 1」计划占比。点选表格看对应版本的源码和实验编号。页面可导入、导出研究记录，原有对战模型保持不变。新实验和逐局复核使用[本机研究工具](research/DiceLab-Research/README.md)，完整包内含 36,000 局研究记录和陪练模型。

[训练与评测方法](docs/methods.md)　[按时间查看实验记录](docs/log.md)


## 证据导航

| 内容 | 可复查文件 |
|---|---|
| 首轮事先规定的口径 | [协议](docs/protocol.md)、[预算](docs/budget.md)、[协议指纹](results/protocol.sha256) |
| 规则与环境 | [独立裁判](dicelab/game.py)、[双人并行环境](dicelab/arena.py)、[网络与特征](dicelab/policy.py)、[PPO](dicelab/train.py) |
| 例示训练 | [配置](results/full-17/config.json)、[逐轮日志](results/full-17/trace.jsonl)、[终点权重](results/full-17/final.pt)、[续训点](results/full-17/resume.pt) |
| 历史主比较 | [配对胜率表](results/eval/matches.csv)、[差值](results/eval/summary.json)、[阈值修订原因](docs/adjustment.md)、[补测](results/distinct/summary.json)、[冻结后遮挡历史](results/history_probe/summary.json) |
| 为什么会空手喊三个 5 | [分析协议](docs/bluff.md)、[条件分组](results/bluff/full-17/findings.md)、[逐口数据](results/bluff/full-17/bids.csv)、[逐盘数据](results/bluff/full-17/games.jsonl)、[跨对手复验](results/transfer/summary.json) |
| 开局偏好与两段叫骰历史 | [12 个可玩版本的动作概率](results/policy_examples.json)、[复算脚本](dicelab/examples.py) |
| 针对性回应 | [推导与限制](docs/methods.md)、[求解器](dicelab/response.py)、[例示结果](results/response/full-17.json) |
| T4 规则实验 | [转移矩阵](results/gpu/rule-eval.json)、[配对规则触发](results/gpu/trigger.json) |
| 微型博弈 | [CFR、线性规划与分数证书](docs/micro.md)、[完整结果](results/micro/summary.json) |
| 多人扩展 | [3 至 6 人固定策略试跑](results/multiplayer/summary.json)，多人神经网络尚未训练 |

## 复现

从项目目录运行。初次需要 Python、PyTorch、NumPy、SciPy，版本以各训练的 config.json 及微型实验记录为准。测试另需 pytest，跨语言推理校验使用 Node。浏览器 UI 测试可选，在安装了 Google Chrome 和 Playwright 的环境执行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest -q tests
python3 scripts/verify.py
python3 -m pip install playwright
python3 scripts/check_table.py
python3 scripts/ui_check.py DiceLab.html
python3 scripts/navigation_check.py
python3 scripts/table_ui_check.py
python3 scripts/room_ui_check.py
python3 scripts/replay_check.py
python3 scripts/research_check.py
python3 scripts/study_ui_check.py
python3 scripts/next_move_ui_check.py
python3 scripts/coach_ui_check.py
python3 scripts/check_beginner_study.py
# 以下两项还使用 macOS 本机策略执行器
python3 -B scripts/coach_engine_check.py
python3 -B scripts/entry_ui_check.py
python3 scripts/check_values.py
python3 scripts/check_values.py --recompute
```

裁判交叉检查需要 Node.js。浏览器检查使用已安装的 Chrome。最后一行用项目内权重独立复算逐招胜率，需要 PyTorch。

用新的目录做一次小实验。训练输出目录独占，遇到同名配置会停止，避免覆盖原始训练。每次更新从 1,024 盘完整回报构造训练样本。主实验用 CPU 单个进程单线程，三个条件并行，GPU 用 Colab 串行。

```bash
python3 -m dicelab.train --out scratch/demo --history full --steps 100 --every 50
python3 -m dicelab.train --out scratch/demo --history full --steps 200 --every 50 --resume
python3 -m dicelab.bench --root scratch/bench
```

完整复现建议从无数据副本开始。训练用的三个源文件由 SHA-256 保护。跨设备或不同 PyTorch 版本可能产生浮点与采样差异。第 17 号种子从第 400 步恢复，其余连续运行。

```bash
mkdir -p scratch/repro
cp -R dicelab docs run_grid.sh scratch/repro/
cd scratch/repro
PARALLEL=1 bash run_grid.sh
python3 -m dicelab.evaluate
python3 -m dicelab.distinct
python3 -m dicelab.history_probe
python3 -m dicelab.response full-17 last-17 two-17 full-29 last-29 two-29 full-43 last-43 two-43
for s in 17 29 43; do
  python3 -m dicelab.bluff --model "results/full-$s/final.pt" --out "results/bluff/full-$s"
done
python3 -m dicelab.bluff --model results/full-17/step400.pt --out results/bluff/pilot-full-17-step400 --seed 7138101
python3 -m dicelab.transfer
python3 -m dicelab.examples
python3 -m dicelab.multiplayer
python3 -m dicelab.micro
```

在带 CUDA 的环境或 Colab 上复现三组规则。对应命令在训练源码的根目录执行。笔记本可直接使用内嵌源码，默认提供主实验九组任务，改为下方三个标签即可重做规则对照。实际运行使用临时 T4，未挂载 Drive。笔记本提供可选持久化，需在网页里同意挂载。

```bash
python3 -m dicelab.cloud bench always-17 none-17 full-17 --root results/gpu
python3 -m dicelab.gpu_eval
python3 -m dicelab.trigger
```

先用 `python3 -B research/DiceLab-Research/tracks.py` 同步参赛指令，用 `python3 -B scripts/sync_rounds.py` 同步循环赛矩阵。独立版内置策略试验数据。重建时先确认 web/data.js 与模型清单一致，再执行 `python3 scripts/build_lens.py` 复算策略试验数据。使用 `python3 scripts/build_study_actions.py` 可从 12 份 SQLite 对局档案重建自主研究动作记录。用 `python3 scripts/build_league.py` 同步两季演练成绩。网页由 `python3 -m dicelab.export` 与 `python3 -m dicelab.report` 生成，读项目下的 results 和 web 目录。打包笔记本使用 `python3 make_notebook.py`。原始训练及评测文件的 SHA-256 清单采用相对路径，可在项目根目录运行 `shasum -a 256 -c SHA256SUMS`。大体积 .pt 文件及 .npz 配对样本都在完整工程内。

## 研究范围

本轮集中在双人五骰 PPO、历史对照、低概率叫法、针对性回应与微型 CFR。多人规则裁判和固定策略已有试验数据，尚无多人自我对弈、真人样本、跨局性格建模或完整五骰纳什均衡证明。原讨论中的 DQN、NashPG 与隐藏层探测留作后续独立对照。
