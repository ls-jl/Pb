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
unset LD_PRELOAD LD_LIBRARY_PATH
source "$(dirname "$0")/build-env.sh"
output="${GPU_BUILD_SOURCE:-$CHROMIUM_NATIVE_BUILD_ROOT/gpu}"
[ ! -e "$output" ] && [ ! -L "$output" ] || {
  echo "Preserving existing GPU helper build; choose a fresh GPU_BUILD_SOURCE: $output" >&2; exit 2;
}
mali=$(node "$PROJECT_ROOT/scripts/fetch_mali_driver.mjs" "$CHROMIUM_DOWNLOADS_ROOT/mali")
python3 "$PROJECT_ROOT/chromium/mali_inputs.py" build "$output" \
  --compiler "$CHROMIUM_CLANG" --linker ld.lld-18 \
  --gcc-toolchain "$BR_TOOLCHAIN" --sysroot "$DEB_SYSROOT" --driver "$mali"
