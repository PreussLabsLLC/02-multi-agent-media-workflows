#!/bin/bash
# Run SANA in the foreground. Press Ctrl-C to stop it.
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"

case "${1:-start}" in
    status)
        curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8001/status
        printf '\n'
        exit
        ;;
    start)
        ;;
    *)
        echo "Usage: $0 [start|status]" >&2
        exit 2
        ;;
esac

sana_python="${SANA_PYTHON:-/Volumes/Patriot/Users/peter/Downloads/anaconda3/envs/ai-studio/bin/python}"
export HF_HOME="${SANA_HF_HOME:-/Volumes/BadSea/HuggingFace}"
export HF_HUB_CACHE="$HF_HOME/hub"
export HF_HUB_OFFLINE=1
export PYTORCH_ENABLE_MPS_FALLBACK=1

if [[ ! -x "$sana_python" ]]; then
    echo "Set SANA_PYTHON to the path of the ai-studio Python executable." >&2
    exit 1
fi

cd -- "$project_dir"
exec "$sana_python" -u sana-server.py
