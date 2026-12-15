"""One independent series. The only information entering a player is a hook argument."""
from contextlib import ExitStack, closing, contextmanager
import platform
import random
from client import ROOT, Participant, encode, sha
import arena
from players import get_view

SCHEMA = "dicelab.adaptive.v1"
MAX_GAMES = 1_000_000


def config(a="examples/learner.py", b="full-17", games=1000, seed=151215,
           after=None, then=None, reset_a=False):
    if type(games) is not int or not 1 <= games <= MAX_GAMES:
        raise ValueError("每场 1 至 1,000,000 局")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("seed")
    if (after is None) != (then is None) or (after is not None and
                (type(after) is not int or not 0 < after < games)):
        raise ValueError("换手需要同时指定合法的 after 和 then")
    if type(reset_a) is not bool:
        raise ValueError("reset_a")
    return dict(a=a, b=b, games=games, seed=seed, after=after, then=then, reset_a=reset_a)


@contextmanager
def prepare(cfg):
    with ExitStack() as stack:
        actors = [stack.enter_context(closing(Participant(s))) for s in
                  [cfg["a"], cfg["b"], cfg["then"]] if s is not None]
        manifest = dict(version=SCHEMA, python=platform.python_version(),
                        engine=arena.digest(),
                        runner={name:sha((ROOT / name).read_bytes()) for name in
                                ("client.py", "bridge.py", "match.py", "lab.py")},
                        actors=[dict(kind=p.kind, sha256=p.fingerprint) for p in actors],
                        config=cfg)
        if any(p.ref for p in actors):
            import numpy
            manifest["numpy"] = numpy.__version__
        yield actors, manifest


def opener(seed, index):
    # Independent new hands every game, balanced starting seats in each adjacent pair.
    return random.Random(f"seat/{seed}/{index//2}").randrange(2) ^ (index % 2)


def one(actors, cfg, index, memories):
    seed = cfg["seed"]
    seat = opener(seed,index)
    change = cfg["after"]
    switched = change is not None and index >= change
    pair = (actors[0], actors[2 if switched else 1])
    mem = list(memories)
    if index == 0 or cfg["reset_a"]:
        mem[0] = pair[0].initial()
    if index == 0 or index == change:
        mem[1] = pair[1].initial()
    states = []
    for i,p in enumerate(pair):
        ctx = {"player_id":i ^ seat,
               "random_unit":random.Random(f"begin/{seed}/{index}/{i}").random()}
        states.append(p.begin(mem[i], ctx))
        tag = states[i].get("tag")
        if "tag" in states[i] and (type(tag) is not int or not 0 <= tag < 256):
            raise ValueError("tag 只能是 0..255 的整数")
    hands = arena.deal(seed, index)
    rngs = [random.Random(f"turn/{seed}/{index}/{i}") for i in range(2)]
    game = arena.Game(arena.RULES, hands=hands)
    actions = []
    while game.rewards is None:
        i = game.seat ^ seat
        view = get_view(game, rngs[i].random())
        action = pair[i].decide(view, mem[i], states[i])
        game.step(action)
        actions.append(action)
    winner = 0 if game.rewards[seat] == 1 else 1
    row = {"actions":actions, "error":None, "winner":winner}
    arena.audit_hand(hands,seat,row)
    # Both receive the result from the same settled game, neither sees the other's update.
    after = []
    for i,p in enumerate(pair):
        result = dict(player_id=i^seat, my_dice=hands[i^seat],
                      actions=actions, won=(i == winner))
        after.append(p.update(mem[i], states[i], result))
    row["seat"] = seat
    row["tags"] = [s.get("tag") for s in states]
    return row, after


def audit(cfg, index, row):
    if row["seat"] != opener(cfg["seed"],index) or row["error"] is not None:
        raise ValueError("座次或异常标记不符")
    arena.audit_hand(arena.deal(cfg["seed"],index), row["seat"], row)
