"""DiceLab Challenge · 可自行修改的参赛策略。math 已由裁判提供。
估计每一口按随机骰面成立的概率，低于一半就开，否则挑最可信的加叫。
"""
def probability(dice, q, f, wild):
    use_one = wild and f != 1
    support = dice.count(f) + (dice.count(1) if use_one else 0)
    need = q - support
    if need <= 0:
        return 1.0
    p = 1 / 3 if use_one else 1 / 6
    return sum(math.comb(5, k) * p**k * (1-p)**(5-k) for k in range(need, 6))

def decide(observation: dict) -> int:
    dice = observation["my_dice"]
    history = observation["history"]
    legal = observation["legal_actions"]
    wild = observation["wild_active"]
    if history:
        previous = history[-1]
        if len(legal) == 1 or probability(dice, previous["quantity"], previous["face"], wild) < 0.5:
            return 0
    best = -1
    answer = legal[-1]
    for a in legal:
        if a == 0:
            continue
        q, f = divmod(a - 1, 6)
        score = probability(dice, q + 1, f + 1, wild)
        if score > best + 1e-12:
            best = score
            answer = a
    return answer
