
def chance(o, a):
    face = (a-1) % 6 + 1
    dice = o["my_dice"]
    wild = o["wild_active"] and face != 1
    need = (a-1)//6 + 1 - dice.count(face) - (dice.count(1) if wild else 0)
    if need <= 0:
        return 1.0
    p = 1/3 if wild else 1/6
    return sum(math.comb(5, i)*p**i*(1-p)**(5-i) for i in range(need, 6))

def decide(o):
    legal = o["legal_actions"]
    if 0 in legal and (len(legal)==1 or chance(o, legal[1]-1) < 0.26025582437097183):
        return 0
    best = max(chance(o, a) for a in legal if a)
    if o["random_unit"] < 0.47229530411509435:
        return max(a for a in legal if a and chance(o, a) >= best*0.7605041873188795)
    return min(a for a in legal if a and chance(o, a) == best)
