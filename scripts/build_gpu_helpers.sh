#!/usr/bin/env bash
set -euo pipefail
unset LD_PRELOAD LD_LIBRARY_PATH
source "$(dirname "$0")/build-env.sh"
output="${GPU_BUILD_SOURCE:-$CHROMIUM_NATIVE_BUILD_ROOT/gpu}"
[ ! -e "$output" ] && [ ! -L "$output" ] || {
  echo "Preserving existing GPU helper build; choose a fresh GPU_BUILD_SOURCE: $output" >&2; exit 2;
}
mali=$(node "$PROJECT_ROOT/scripts/fetch_mali_driver.mjs" "$CHROMIUM_DOWNLOADS_ROOT/mali")
python3 "$PROJECT_ROOT/chromium/mali_inputs.py" build "$output" \
  --compiler "$CHROMIUM_CLANG" --linker ld.lld-18 \
  --gcc-toolchain "$BR_TOOLCHAIN" --sysroot "$DEB_SYSROOT" --driver "$mali"
