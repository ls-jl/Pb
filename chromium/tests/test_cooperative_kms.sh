#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
flags=()
if pkg-config --exists libdrm; then
    read -r -a flags <<< "$(pkg-config --cflags libdrm)"
else
    # Only architecture-neutral declarations are needed: libdrm is mocked.
    SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
    [[ -f "$SDK/usr/include/xf86drmMode.h" ]] || { echo 'libdrm headers required' >&2; exit 2; }
    flags=(-idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm")
fi
cc -std=c11 -Wall -Wextra -Werror "${flags[@]}" -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/tests/pen-kms-test.c" \
    -o "$WORK/test"
"$WORK/test"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -fno-omit-frame-pointer "${flags[@]}" -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/tests/pen-kms-test.c" \
    -o "$WORK/test-sanitized"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test-sanitized"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -fno-omit-frame-pointer "${flags[@]}" -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/tests/pen-kms-flip-test.c" -o "$WORK/flip-test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/flip-test"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "${flags[@]}" -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/tests/pen-presentation-test.c" -o "$WORK/presentation"
ASAN_OPTIONS=detect_leaks=1 "$WORK/presentation"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -I"$PROJECT/chromium/platform" "$PROJECT/chromium/tests/pen-fence-test.c" -o "$WORK/fence"
ASAN_OPTIONS=detect_leaks=1 "$WORK/fence"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -fno-omit-frame-pointer "${flags[@]}" "$PROJECT/chromium/tests/pen-kms-event-probe-test.c" \
    -l:libdrm.so.2 -o "$WORK/events"
ASAN_OPTIONS=detect_leaks=1 "$WORK/events"
