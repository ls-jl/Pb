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
HERE=$(cd -- "$(dirname "$0")" && pwd)
source "$HERE/../../scripts/build-env.sh"
ROOT=${CHROMIUM_PEN_ROOT:-/srv/Pb-build/Pb}
OUTPUT="$ROOT/platform-preflight"
mkdir -p "$OUTPUT"
CC=("$CHROMIUM_CLANG" --target=aarch64-buildroot-linux-gnu
    "--gcc-toolchain=$BR_TOOLCHAIN" "--sysroot=$DEB_SYSROOT"
    -mcpu=cortex-a53 -fuse-ld=lld-18 -Os -std=c11 -Wall -Wextra -Werror)
"${CC[@]}" "$HERE/sandbox_probe.c" -o "$OUTPUT/sandbox-probe"
"${CC[@]}" -I"$DEB_SYSROOT/usr/include/libdrm" "$HERE/drm_overlay_probe.c" \
    -L"$DEB_SYSROOT/usr/lib/aarch64-linux-gnu" -ldrm -o "$OUTPUT/drm-overlay-probe"
sha256sum "$HERE/sandbox_probe.c" "$HERE/drm_overlay_probe.c" \
    "$OUTPUT/sandbox-probe" "$OUTPUT/drm-overlay-probe" > "$OUTPUT/build-inputs.sha256"
file "$OUTPUT/sandbox-probe" "$OUTPUT/drm-overlay-probe"
