"""Switch using only the public opening bids of the last twelve opponent starts."""
def initialize():
    return {"recent": []}


def begin_game(memory, context):
    r = memory["recent"]
    if len(r) < 4:
        return {"tag": int(context["random_unit"] < 0.5)}
    return {"tag": 0 if sum(r) >= 0.6 * len(r) else 1}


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
    if result["player_id"] == 1:
        memory["recent"].append(int(result["actions"][0] == 17))
        if len(memory["recent"]) > 12:
            memory["recent"].pop(0)
    return memory
