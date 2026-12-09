#!/bin/bash
# Start in the foreground. Run with "stop" from another terminal to shut down.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
exec "${AI_STUDIO_PYTHON:-${SANA_PYTHON:-/Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python}}" local-services.py "${1:-start}"
