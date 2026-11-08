#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
if pkg-config --exists libdrm; then
    read -r -a flags <<< "$(pkg-config --cflags libdrm)"
else
    SDK=${CHROMIUM_SDK_ROOT:-/srv/chromium-build/sdk}/debian12-arm64
    flags=(-idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm")
fi
cc -std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "${flags[@]}" "$ROOT/chromium/tests/primary-snapshot-test.c" -o "$WORK/test"
ASAN_OPTIONS=abort_on_error=1:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$WORK/test"
