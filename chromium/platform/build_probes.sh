#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd -- "$(dirname "$0")" && pwd)
source "$HERE/../../scripts/build-env.sh"
ROOT=${CHROMIUM_PEN_ROOT:-/srv/chromium-build/chromium-pen}
OUTPUT="$ROOT/platform-preflight"
mkdir -p "$OUTPUT"
CC=("$CHROMIUM_CLANG" --target=aarch64-buildroot-linux-gnu
    "--gcc-toolchain=$BR_TOOLCHAIN" "--sysroot=$DEB_SYSROOT"
    -mcpu=cortex-a53 -fuse-ld=lld-18 -Os -std=c11 -Wall -Wextra -Werror)
"${CC[@]}" "$HERE/sandbox_probe.c" -o "$OUTPUT/sandbox-probe"
"${CC[@]}" -I"$DEB_SYSROOT/usr/include/libdrm" "$HERE/drm_overlay_probe.c" \
    -L"$DEB_SYSROOT/usr/lib/aarch64-linux-gnu" -ldrm -o "$OUTPUT/drm-overlay-probe"
sha256sum "$HERE/sandbox_probe.c" "$HERE/drm_overlay_probe.c" \
    "$OUTPUT/sandbox-probe" "$OUTPUT/drm-overlay-probe" > "$OUTPUT/build-inputs.sha256"
file "$OUTPUT/sandbox-probe" "$OUTPUT/drm-overlay-probe"
