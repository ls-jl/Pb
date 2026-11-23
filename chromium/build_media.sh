#!/usr/bin/env bash
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")" && pwd)
source "$PROJECT/../scripts/build-env.sh"
exec python3 -B "$PROJECT/prepare_media.py" "$@"
