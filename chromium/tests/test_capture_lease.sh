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
ROOT=${CHROMIUM_PEN_ROOT:-/srv/Pb-build/Pb}
SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
HEADERS=/srv/Pb-build/host/weston-root/usr/include/libweston-10
SOURCE=${WESTON_SOURCE:-$ROOT/sources/weston-10.0.1}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
python3 "$PROJECT/chromium/platform/protocol_inputs.py" --output "$WORK/protocol" \
    --scanner "${WAYLAND_SCANNER:-${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/host/packages/usr/bin/wayland-scanner}" \
    --xml "$SDK/usr/share/wayland-protocols/unstable/linux-dmabuf/linux-dmabuf-unstable-v1.xml" >/dev/null
python3 "$PROJECT/chromium/platform/feedback_inputs.py" --output "$WORK/feedback" \
    --source "$SOURCE/libweston/compositor.c" \
    --scanner "${WAYLAND_SCANNER:-${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/host/packages/usr/bin/wayland-scanner}" \
    --xml "$SDK/usr/share/wayland-protocols/stable/presentation-time/presentation-time.xml" >/dev/null
cc -std=c11 -g -O1 -Wall -Wextra -Werror -ffunction-sections -fdata-sections \
    -fsanitize=address,undefined -fno-pie -no-pie \
    -idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm" \
    -I"$SDK/usr/include/pixman-1" -I"$HEADERS" -I"$SOURCE/libweston" \
    -I"$PROJECT/chromium/platform/weston-config" -I"$WORK/protocol" -I"$WORK/feedback" \
    "$PROJECT/chromium/tests/pen-capture-test.c" -Wl,--gc-sections -l:libpixman-1.so.0 -l:libwayland-server.so.0 -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
