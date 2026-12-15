def tails(p):
    mass = [1.0, 0, 0, 0, 0, 0]
    for i in range(1, 6):
        for k in range(i, 0, -1):
            mass[k] = mass[k] * (1 - p) + mass[k - 1] * p
        mass[0] = mass[0] * (1 - p)
    for k in range(4, -1, -1):
        mass[k] = mass[k] + mass[k + 1]
    return mass


def chance(o, action, plain, wild):
    face = (action - 1) % 6 + 1
    quantity = (action - 1) // 6 + 1
    extra = o["wild_active"] and face != 1
    need = quantity - o["my_dice"].count(face)
    if extra:
        need = need - o["my_dice"].count(1)
    if need > 5:
        return 0
    return (wild if extra else plain)[max(0, need)]


def decide(observation):
    bid = None
    threshold = 0.4
    only = False
    o = observation
    legal = o["legal_actions"]
    if only:
        return bid if bid in legal else 0
    if len(o["history"]) <= 1 and bid in legal:
        return bid
    plain, wild = tails(1 / 6), tails(1 / 3)
    if o["history"]:
        if len(legal) == 1 or chance(o, legal[1] - 1, plain, wild) < threshold:
            return 0
    best, score = legal[-1], -1
    for action in legal:
        if action:
            p = chance(o, action, plain, wild)
            if p > score:
                best, score = action, p
    return best
