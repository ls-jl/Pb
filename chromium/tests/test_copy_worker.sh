#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -euo pipefail
umask 022
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/runtime/libexec/visibility" "$WORK/runtime/lib"
FLAGS=(-std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie)
cc "${FLAGS[@]}" '-DPEN_VIS_COPY_ABI="../tests/fixtures/rga-copy-abi.h"' \
    "$PROJECT/chromium/platform/pen-copy-worker.c" -ldl -o "$WORK/runtime/libexec/pen-vis-copy"
cc "${FLAGS[@]}" "$PROJECT/chromium/tests/pen-copy-test.c" -o "$WORK/test"
for fault in {0..10} 12 13 14; do
    cc -std=c11 -O1 -g -Wall -Wextra -Werror -fPIC -shared -fsanitize=address,undefined \
        -DCOPY_FAULT="$fault" "$PROJECT/chromium/tests/fixtures/rga-copy-fake.c" -o "$WORK/lib$fault.so"
done
ASAN_OPTIONS=detect_leaks=1 "$WORK/test" "$WORK/runtime" "$WORK"
cc "${FLAGS[@]}" "$PROJECT/chromium/tests/pen-visibility-copy-test-unit.c" -o "$WORK/cache"
ASAN_OPTIONS=detect_leaks=1 "$WORK/cache"
c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$PROJECT/jsapi/tests/browser-visibility-copy-test.cpp" -o "$WORK/permissions"
ASAN_OPTIONS=detect_leaks=1 "$WORK/permissions"
