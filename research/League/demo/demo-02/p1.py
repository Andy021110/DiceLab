"""A two-arm UCB example. The tag is for the judge's private trace only."""

def initialize():
    return {"seen": [0, 0], "wins": [0, 0], "recent": []}


def begin_game(memory, context):
    seen = memory["seen"]
    if sum(seen) == 0:
        return {"tag": int(context["random_unit"] < 0.5)}
    if min(seen) == 0:
        return {"tag": seen.index(0)}
    scores = []
    for i in range(2):
        bonus = math.sqrt(0.2 * math.log(1 + sum(seen)) / seen[i])
        scores.append(memory["wins"][i] / seen[i] + bonus)
    return {"tag": 0 if scores[0] > scores[1] else 1}


def chance(o, bid):
    q = (bid - 1) // 6 + 1
    face = (bid - 1) % 6 + 1
    use_one = o["wild_active"] and face != 1
    dice = o["my_dice"]
    need = q - dice.count(face) - (dice.count(1) if use_one else 0)
    p = 1/3 if use_one else 1/6
    return sum(math.comb(5, k) * p**k * (1-p)**(5-k) for k in range(max(need,0),6))


def decide(observation):
    o = observation
    legal = o["legal_actions"]
    if o["game_state"]["tag"] == 0:
        return 19 if 19 in legal else 0
    if 0 in legal and (len(legal) == 1 or chance(o, legal[1] - 1) < 0.5):
        return 0
    best = -1
    move = legal[-1]
    for a in legal:
        if a:
            q = chance(o, a)
            if q > best:
                best = q
                move = a
    return move


def update(memory, game_state, result):
    k = game_state["tag"]
    win = int(result["won"])
    memory["recent"].append(2*k + win)
    memory["seen"][k] += 1
    memory["wins"][k] += win
    if len(memory["recent"]) > 80:
        old = memory["recent"].pop(0)
        memory["seen"][old//2] -= 1
        memory["wins"][old//2] -= old % 2
    return memory
