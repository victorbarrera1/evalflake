#!/usr/bin/env sh
# Run the support-bot evals 5 times with the old prompt (base) and the new
# prompt (head), then let evalflake decide what actually regressed.
set -e
cd "$(dirname "$0")"
rm -rf runs
PROMPT_VERSION=v1 evalflake run -n 5 -q -o runs/base -- python -m pytest evals -q -p no:cacheprovider --junitxml {out}
PROMPT_VERSION=v2 evalflake run -n 5 -q -o runs/head -- python -m pytest evals -q -p no:cacheprovider --junitxml {out}
evalflake compare --base runs/base --head runs/head
