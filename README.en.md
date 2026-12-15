# DiceLab · A playable Liar’s Dice lab

**[Play in your browser](https://andy021110.github.io/DiceLab/) · [Guided first hand](https://andy021110.github.io/DiceLab/DiceLab.html#coach) · [Watch a strategy fail](https://andy021110.github.io/DiceLab/DiceLab.html#benchmark) · [中文介绍](README.md)**

What makes a player bid “three fives” without holding a single five? How long does a bot need to notice that its opponent has changed tactics? DiceLab lets you play a hand, inspect a decision, then compare two strategies on the same deals.

[![The DiceLab table with the fox opponent, dice cups and a guided first hand](docs/table-preview.jpg)](https://andy021110.github.io/DiceLab/)

The game, interface and detailed research notes are in Chinese. The table runs in a browser without an account, API key or external model. In the table controls, **摇骰** means roll, **叫骰** means bid and **开骰** means challenge.

| Goal | Start here |
| --- | --- |
| Play offline | [Download DiceLab-Play.zip](https://github.com/Andy021110/DiceLab/releases/latest/download/DiceLab-Play.zip), extract it and open `DiceLab.html`. |
| Explore a decision | [Step through a hand](https://andy021110.github.io/DiceLab/DiceLab.html#replay) or [change the dice and inspect the policy](https://andy021110.github.io/DiceLab/DiceLab.html#lens). |
| Try a strategy | [Pick a preset](https://andy021110.github.io/DiceLab/DiceLab.html#arena) and simulate 100 games. Treat this as a quick check. |
| Build your own agent | [Download the full research bundle](https://github.com/Andy021110/DiceLab/releases/latest/download/DiceLab-Full.zip) or clone this repository. The [MCP reference](https://andy021110.github.io/DiceLab/MCP.html) includes example requests and responses. |

## Play a hand

Each seat rolls five private dice. A bid claims there are **at least** that many dice of a given face across the table. Open at the number of players plus one or higher. Raise the face at the same count, raise the count and choose any face, or challenge the last bid. Ones count as wild until the first bid on ones. From then on, a one counts only as itself.

Suppose you hold **1, 2, 3, 4, 4** and your opponent bids three fours while ones are wild. You already have three matching dice. Challenging loses for certain. You can bid three fives, three sixes or four fours, among other choices.

The browser table seats one human and up to five bots. Heads-up play offers five difficulty levels. Tables with three to six seats use fixed probability policies. There is no online multiplayer lobby. The trained policies and results below are for heads-up play.

## Hand 21 of the imitation test

[Open the benchmark](https://andy021110.github.io/DiceLab/DiceLab.html#benchmark) and click **看这局怎么输的**. The opponent mimics a familiar bot for 20 hands, switches to a counterstrategy for hands 21–40 and returns to its original behavior on hand 41.

![Two policies replay hand 21 from the same dice. The bid of six ones loses.](docs/wolf-replay.png)

The newer bot holds **1, 1, 4, 5, 5**. Under the familiar opponent’s policy, only one of 252 possible unordered hands could have produced the three observed replies. That hand is **1, 1, 1, 1, 6**. The bot bids six ones. The impersonator actually holds **1, 3, 4, 6, 6**.

Over 256 matched series against this opponent, the newer bot beat its predecessor by **4.12 percentage points** over all 64 hands but trailed by **7.09 points** during the predefined counterstrategy window. We picked hand 21 for illustration after reviewing the results.

The [public benchmark](research/Benchmark/README.md) covers six skills and 18 opponents. Each version plays 256 series of 64 hands per opponent. Memory resets between series. Each pair shares dice and seating, and each policy develops its own history. The separate [held-out evaluation](research/Benchmark/holdout/README.md) reports aggregate results only. The newer bot scored 55.72% against those three opponents, compared with 58.02% for its predecessor. None of these numbers predicts performance against arbitrary human players.

## Run a paired experiment

The [four tracks](PROMPTS.md) combine two choices. Score from the start or develop a strategy before a separate evaluation. Reset memory every hand or let the program learn across hands. An assistant writes and revises code between experiments. A local referee executes each move, so a game needs no per-move language model calls.

On macOS, install uv or Python 3.12, open the complete project and run the setup check. The first run may download dependencies. It uses a temporary project for a 100-game test. Follow the setup guide to connect a local stdio MCP client. The five coaches and 18 specialist opponents also need Node.js 18+.

```sh
/bin/zsh -f "./检查 AI 接入.command"
```

1. Read `get_rules` and `get_budget`. Register a restricted Python policy with `submit_strategy`.
2. Try `run_experiment` and inspect a hand with `get_results`. For larger trials, preview `run_series` with `dry_run=true`.
3. Compare two versions on matching batches with `compare_versions`. The default is 4,096 hands per version for a specialist opponent.
4. Use `finalize_strategy` only when you intend to permanently freeze the project. A host organizes any subsequent blind evaluation separately.

In the [paired example](research/DiceLab-Research/api/series-demo.json), changing an exploration coefficient from 1.2 to 0.2 increased the win rate during hands 21–40 from 68.32% to 71.66% against the impersonator. The estimated difference was +3.34 percentage points, with an approximate 95% paired interval of +2.85 to +3.83. Each version played 16,384 hands. These are example submissions, separate from the two benchmark bots.

See [tool schemas](research/DiceLab-Research/api/tools.json), [sample responses](research/DiceLab-Research/api/examples.json) and [statistical methods](research/DiceLab-Research/多场实验.md). Keep the referee on a trusted machine. Inspect exported reports for source code or private notes before sharing.

## Verify and reproduce

```sh
git clone https://github.com/Andy021110/DiceLab.git
cd DiceLab
python3 -B research/Benchmark/audit.py
node research/Benchmark/run.cjs  # Node.js 20+
```

The audit uses the Python standard library. The Node.js runner replays public matches. For training and policy checks, install the Python dependencies in a virtual environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest -q tests
python3 -B scripts/verify.py
python3 -m dicelab.train --out scratch/demo --history full --steps 100 --every 50
```

The archive includes [12 PPO self-play runs](docs/log.md) totaling 36,864,000 hands, a separate [16-bot round robin](research/RoundRobin/README.md), a [bluff case study](results/bluff/full-17/findings.md) and an [exact best response](research/Ceiling/prob/README.md) for a specified fixed opponent. The best-response value changes with the opponent and rules.

[Game engine](dicelab/game.py) · [Policy network](dicelab/policy.py) · [Training loop](dicelab/train.py) · [Web source](web/) · [Colab notebook](DiceLab-Colab.ipynb) · [Report a reproducible issue](https://github.com/Andy021110/DiceLab/issues)
