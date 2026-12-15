#!/bin/zsh
set -eu
cd -- "${0:A:h}"
target="runs/$(date +%Y%m%d-%H%M%S)-$$"
entry="${1:-entry/strategy.py}"
python3 -B league.py "$entry" --control --pairs 1000 --seed 7129 --out "$target"
open "$target/index.html"
