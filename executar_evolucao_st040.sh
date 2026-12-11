#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
exec bash executar_st040.sh \
 --population 100 --max-population 200 --ticks 2400 \
 --lab-slots 200 --backtests-per-tick 1600 --project-turns 120 \
 --career-turns 600 --selection-every 60 --selection-min-turns 40 \
 --career-jitter .2 --credit-grant .04 --parent-min-credits 6 --max-helpers 2 \
 --synergy-pay .25 --synergy-lease 16 --synergy-stall 12 \
 --synergy-tasks 3 --synergy-min-credits 12 --neat \
 --api-calls 500 --token-budget 1500000 --rpm 12 --api-error-limit 3 \
 --review-share .30 --scientific-credit-pool 8000 --review-credit-reward .02 \
 --checkpoint 60 --publish-every 1 --visual-delay .04 --minutes 60 \
 --evaluation-reserve .20 --evaluation-seed 605042 --seed 42 --conditions full "$@"
