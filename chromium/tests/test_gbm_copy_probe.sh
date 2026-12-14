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
SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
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
