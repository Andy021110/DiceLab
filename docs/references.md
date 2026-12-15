# 研究背景及差异

本仓库的结果来自本次程序运行。以下资料用于核对问题和评测方法的背景。没有用外部策略权重或真人对局做训练。

- [NashPG 论文及附录 B](https://arxiv.org/pdf/2510.18183#page=22) 和 [作者的双人五骰环境](https://github.com/ntu-agents/nashpg/blob/main/envs/liar_dice.py#L221-L239) 是规模最接近的例子。它使用单手结算，作者代码按目标面实际颗数判定输赢。本实验默认三颗起叫，1 可万能，叫过 1 后失效。我们的 PPO 与 NashPG 是不同算法。
- [ReBeL 论文，表 2 与附录 C.3](https://arxiv.org/pdf/2007.13544) 在较小的双人吹牛骰变体上比较搜索和博弈算法，用最高点数作万能。本实验选用独立可枚举版本核对可利用度。五骰神经策略只报告受限回应的下界。
- [Neller 与 Hnath 的 Dudo 研究](https://cs.gettysburg.edu/~tneller/papers/acg2011.pdf) 涉及多轮减骰与有限历史。这里固定为单轮决胜，玩家不会因输掉一轮而失去骰子。
- [Rudolph 等对策略梯度方法的比较](https://www.mit.edu/~gfarina/2026/iclr26_reevaluating/iclr26_reevaluating.pdf) 讨论包括两颗五面骰在内的可精确评测任务。研究提示我们将对局胜率与面对最佳回应的表现分开。
- [周宗颖的学生参赛报告](https://www.mxeduc.org.tw/scienceaward/history/projectDoc/22th/doc/SA22-239_final.pdf) 讨论双人、多人吹牛骰和表格强化学习。与固定策略对手训练时，需要另外测试不同风格的对手。本次没有尝试复现该报告中的具体数值。
