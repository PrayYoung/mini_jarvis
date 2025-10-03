#!/usr/bin/env bash
set -euo pipefail

if [ -d /app ]; then
  cd /app
fi

python -m mini_jarvis.confluence.sync --run-once
