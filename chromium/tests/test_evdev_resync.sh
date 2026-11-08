#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
SDK=${CHROMIUM_SDK_ROOT:-/srv/chromium-build/sdk}/debian12-arm64
SOURCE=${WESTON_SOURCE:-/srv/chromium-build/chromium-pen/sources/weston-10.0.1}
HEADERS=/srv/chromium-build/chromium-build/weston-root/usr/include/libweston-10
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -ffunction-sections -fdata-sections -idirafter "$SDK/usr/include" \
    -I"$SDK/usr/include/pixman-1" -I"$SDK/usr/include/libdrm" -I"$HEADERS" -I"$SOURCE/libweston" \
    -I"$PROJECT/chromium/platform/weston-config" \
    $(pkg-config --cflags glib-2.0) -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/tests/pen-input-resync-test.c" "$PROJECT/chromium/platform/pen-evdev.c" \
    "$PROJECT/chromium/platform/pen-gesture.c" "$PROJECT/chromium/platform/browser-touch-gesture.c" \
    "$PROJECT/chromium/platform/pen-admission.c" "$PROJECT/chromium/platform/pen-system-edge.c" \
    -Wl,--gc-sections $(pkg-config --libs glib-2.0) -lm -o "$WORK/resync"
ASAN_OPTIONS=abort_on_error=1:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$WORK/resync"
