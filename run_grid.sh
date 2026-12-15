#!/bin/bash
set -eu
cd "$(dirname "$0")"
train_one() {
  local group="$1" seed="$2" mode="$3" output="results/$1-$2"
  if [ "$mode" != "cancel" ]; then output="results/$mode-$seed"; fi
  if [ -f "$output/final.pt" ]; then echo "Finished earlier: $output"; return; fi
  local flag=""
  if [ -f "$output/resume.pt" ]; then flag="--resume"; fi
  python3 -m dicelab.train --out "$output" --history "$group" --seed "$seed" --mode "$mode" --steps 3000 --every 100 --device "${DEVICE:-cpu}" $flag
}
for seed in 17 29 43; do
  if [ "${PARALLEL:-0}" = "1" ]; then
    train_one full "$seed" cancel & a=$!
    train_one last "$seed" cancel & b=$!
    train_one two "$seed" cancel & c=$!
    wait "$a"; wait "$b"; wait "$c"
  else
    for group in full last two; do train_one "$group" "$seed" cancel; done
  fi
done
if [ "${VARIANTS:-0}" = "1" ]; then
  train_one full 17 always
  train_one full 17 none
fi
