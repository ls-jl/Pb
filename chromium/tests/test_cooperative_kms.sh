#!/usr/bin/env bash
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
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
