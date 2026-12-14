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
SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
SOURCE=${WESTON_SOURCE:-/srv/Pb-build/Pb/sources/weston-10.0.1}
HEADERS=/srv/Pb-build/host/weston-root/usr/include/libweston-10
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
