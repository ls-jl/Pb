#!/usr/bin/env bash
# Host-only production-logic dependencies; never assembled into the runtime.
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/.." && pwd)
source "$PROJECT/scripts/build-env.sh"
mkdir -p "$CHROMIUM_PEN_ROOT/logs"
exec 9>"$CHROMIUM_PEN_ROOT/build.lock"
flock -n 9 || { echo 'Another Chromium build owns the output' >&2; exit 75; }
source "$PROJECT/chromium/build-support/env.sh"
[[ -f "$CHROMIUM_SOURCE/out/dictpen-arm64/build.ninja" ]] || {
  echo 'Configure the pinned production engine before building host logic dependencies' >&2
  exit 2
}
python3 "$PROJECT/chromium/build-support/run_checked.py" --reserve-gb 20 \
  --cwd "$CHROMIUM_SOURCE" --log "$CHROMIUM_PEN_ROOT/logs/host-logic.log" \
  --status "$CHROMIUM_PEN_ROOT/logs/host-logic.json" -- \
  ninja -C out/dictpen-arm64 -j "$JOBS" \
  clang_x64/obj/base/libbase.a clang_x64/obj/crypto/libcrcrypto.a
