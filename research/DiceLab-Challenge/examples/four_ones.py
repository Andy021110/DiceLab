"""探索性投稿。只要能叫四个 1 就叫，否则立即开。不读取模型编号或手牌。"""
def decide(observation: dict) -> int:
    return 19 if 19 in observation["legal_actions"] else 0
