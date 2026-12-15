"""Build the switch-study action strip from immutable archives, using only stdlib.

Run python3 -B scripts/build_study_actions.py from DiceLab. No strategy or engine
code is imported. No private dice, seeds, opponent states or memory are copied.
"""
import base64
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
STUDY = ROOT / "research/DiceLab-Research/projects/switch-study"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def extract(run, digest):
    name = run["experiment"]
    uri = (STUDY / (name + ".sqlite")).as_uri() + "?mode=ro&immutable=1"
    buf = bytearray()
    blocks = []
    with closing(sqlite3.connect(uri, uri=True)) as db:
        manifest, state, seal = db.execute("SELECT manifest,state,seal FROM slot WHERE id=1").fetchone()
        require(sha256(manifest + state).hexdigest() == seal, name + " seal")
        require(json.loads(manifest)["actors"][0]["sha256"] == digest, name + " strategy")
        chain = sha256(manifest).digest()
        count = wins = 0
        for i, body in db.execute("SELECT i,body FROM games ORDER BY i"):
            chain = sha256(chain + body).digest()
            row = json.loads(body)
            seat, winner = row["seat"], row["winner"]
            a, b = row["tags"]
            moves = row["actions"]
            require(i == count and row["error"] is None and seat in (0, 1) and winner in (0, 1)
                    and a in (0, 1) and b in (None, 0, 1), name + " row " + str(i))
            require(len(moves) >= 2 and moves[-1] == 0 and moves[0] >= 13 and moves[-2] <= 60
                    and all(x < y for x, y in zip(moves, moves[1:-1])), name + " actions")
            # Seat is 0 for first mover. Winner and tags are indexed by actor, not seat.
            # A byte stores the two bits followed by tag A and optional tag B (0 = absent).
            buf.append(seat | winner << 1 | a << 2 | (0 if b is None else b+1) << 3)
            buf.extend(moves)  # challenge zero terminates every game
            if i % 100 == 0:
                blocks.append([0, 0, 0, 0])
            for k, value in enumerate((1, winner == 0, a == 0, 1)):
                blocks[-1][k] += value
            count += 1
            wins += winner == 0
    require([count, chain.hex(), wins] == json.loads(state)[:3] ==
            [run["games"], run["hash"], run["wins"]] and blocks == run["blocks"], name + " results")
    return dict(hash=chain.hex(), digest=digest, rows=base64.b64encode(buf).decode("ascii"))


def build():
    d = json.loads((STUDY / "report.json").read_text())
    embedded = (WEB / "research-data.js").read_text().strip().split("=", 1)[1].rstrip(";")
    require(d == json.loads(embedded), "web/research-data.js differs from report.json")
    ids = [f"E{i:04d}" for i in range(1, 13)]
    require([e["experiment"] for e in d["experiments"]] == ids and d["used"] == 36000,
            "expected E0001 through E0012")
    digests = {v["v"]: v["digest"] for v in d["versions"]}
    traces = {run["experiment"]: extract(run, digests[run["version"]]) for run in d["experiments"]}
    target = WEB / "study-actions.js"
    target.write_text("window.DiceStudyActions=" + json.dumps(traces, separators=(",", ":")) + ";\n")
    print("Verified 12 hash chains, 36000 games, 360 blocks.", target.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
