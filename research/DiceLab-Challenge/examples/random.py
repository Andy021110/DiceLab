"""Uniform random legal move using the official per-turn draw."""
def decide(observation: dict) -> int:
    legal = observation["legal_actions"]
    return legal[int(observation["random_unit"] * len(legal))]
