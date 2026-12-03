#!/usr/bin/env bash
# Fetch Browser Use's benchmark at the pinned commit into ./upstream and apply the Browserless changes.
# Safe to rerun: it resets ./upstream to the pinned commit first, keeping run_data/ and .env.
set -euo pipefail
cd "$(dirname "$0")"

UPSTREAM_URL=https://github.com/browser-use/benchmark
UPSTREAM_COMMIT=74b427184d84b0df391a9c337def5aadf115a893

if [ ! -d upstream/.git ]; then
  git init -q upstream
  git -C upstream remote add origin "$UPSTREAM_URL"
fi
git -C upstream fetch -q --depth 1 origin "$UPSTREAM_COMMIT"
git -C upstream checkout -q --force "$UPSTREAM_COMMIT"
git -C upstream clean -qfd -e .env -e run_data/

git -C upstream apply ../patches/browserless.patch
cp overlay/stealth_bench/*.py upstream/stealth_bench/
if [ -f .env ] && [ ! -e upstream/.env ]; then ln -s ../.env upstream/.env; fi

echo "upstream/ is ready at ${UPSTREAM_COMMIT:0:7} with the Browserless changes applied"
