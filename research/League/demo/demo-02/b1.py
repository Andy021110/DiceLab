
def chance(o, a):
    face = (a-1) % 6 + 1
    dice = o["my_dice"]
    wild = o["wild_active"] and face != 1
    need = (a-1)//6 + 1 - dice.count(face) - (dice.count(1) if wild else 0)
    if need <= 0:
        return 1.0
    p = 1/3 if wild else 1/6
    return sum(math.comb(5, i)*p**i*(1-p)**(5-i) for i in range(need, 6))

def initialize():
    return {"large":[]}

def begin_game(memory, context):
    recent = memory["large"]
    return {"t":0.4789756807565116 + 0.17181512851352707 * sum(recent)/max(1,len(recent))}

def decide(o):
    legal = o["legal_actions"]
    if 0 in legal and (len(legal)==1 or chance(o, legal[1]-1) < o["game_state"]["t"]):
        return 0
    best = max(chance(o,a) for a in legal if a)
    moves = [a for a in legal if a and chance(o,a) == best]
    return moves[min(len(moves)-1, int(o["random_unit"]*len(moves)))]

def update(memory, state, result):
    recent = memory["large"]
    if result["player_id"] == 1:
        recent.append(int(result["actions"][0] >= 19))
        if len(recent) > 10:
            recent.pop(0)
    return memory
