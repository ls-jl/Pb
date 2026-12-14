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
