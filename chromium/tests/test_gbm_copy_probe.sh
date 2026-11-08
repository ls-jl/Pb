#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
SDK=${CHROMIUM_SDK_ROOT:-/srv/chromium-build/sdk}/debian12-arm64
WORK=$(mktemp -d)
trap 'rm -r -- "$WORK"' EXIT
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -ffunction-sections -fdata-sections -idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm" \
    "$PROJECT/chromium/tests/pen-gbm-copy-test.c" -Wl,--gc-sections -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm" \
    "$PROJECT/chromium/tests/pen-cached-gem-test.c" -o "$WORK/cached"
ASAN_OPTIONS=detect_leaks=1 "$WORK/cached"
