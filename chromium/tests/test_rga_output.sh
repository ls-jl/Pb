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
RGA=${CHROMIUM_RGA_SOURCE:-$ROOT/build/rga-source-1d6a37afe2a31a0b/candidate}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
python3 - "$SOURCE" "$WORK" <<'PY'
from pathlib import Path
import sys
source=Path(sys.argv[1],'libweston/compositor.c').read_text()
begin=source.index('static void\nweston_buffer_reference_handle_destroy(')
end=source.index('WL_EXPORT void\nweston_buffer_release_move(',begin)
Path(sys.argv[2],'weston-reference-test.inc').write_text(source[begin:end])
PY
python3 "$PROJECT/chromium/platform/protocol_inputs.py" --output "$WORK/protocol" \
    --scanner "${WAYLAND_SCANNER:-${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/host/packages/usr/bin/wayland-scanner}" \
    --xml "$SDK/usr/share/wayland-protocols/unstable/linux-dmabuf/linux-dmabuf-unstable-v1.xml" >/dev/null
"${WAYLAND_SCANNER:-${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/host/packages/usr/bin/wayland-scanner}" server-header \
    "$SDK/usr/share/wayland-protocols/unstable/linux-explicit-synchronization/linux-explicit-synchronization-unstable-v1.xml" \
    "$WORK/protocol/linux-explicit-synchronization-unstable-v1-server-protocol.h"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -idirafter "$SDK/usr/include" -I"$SDK/usr/include/libdrm" -I"$RGA/include/rga" \
    -I"$SDK/usr/include/pixman-1" -I"$HEADERS" -I"$SOURCE/libweston" \
    -I"$PROJECT/chromium/platform/weston-config" -I"$WORK/protocol" -I"$WORK" \
    "$PROJECT/chromium/tests/pen-rga-output-test.c" -l:libwayland-server.so.0 -ldl -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
