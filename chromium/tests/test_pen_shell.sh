#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
SDK=${CHROMIUM_SDK_ROOT:-/srv/chromium-build/sdk}/debian12-arm64
HEADERS=${CHROMIUM_WESTON_HEADERS:-/srv/chromium-build/chromium-build/weston-root/usr/include/libweston-10}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cc -std=c11 -g -O1 -Wall -Wextra -Werror -Wno-unused-parameter \
    -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie \
    -idirafter "$SDK/usr/include" -I"$SDK/usr/include/pixman-1" -I"$HEADERS" \
    -I"$PROJECT/chromium/platform" "$PROJECT/chromium/tests/pen-shell-test.c" \
    -l:libwayland-server.so.0 -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
