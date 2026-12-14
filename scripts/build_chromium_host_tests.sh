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
# Host-only production-logic dependencies; never assembled into the runtime.
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/.." && pwd)
source "$PROJECT/scripts/build-env.sh"
mkdir -p "$CHROMIUM_PEN_ROOT/logs"
exec 9>"$CHROMIUM_PEN_ROOT/build.lock"
flock -n 9 || { echo 'Another Chromium build owns the output' >&2; exit 75; }
source "$PROJECT/chromium/build-support/env.sh"
[[ -f "$CHROMIUM_SOURCE/out/dictpen-arm64/build.ninja" ]] || {
  echo 'Configure the pinned production engine before building host logic dependencies' >&2
  exit 2
}
python3 "$PROJECT/chromium/build-support/run_checked.py" --reserve-gb 20 \
  --cwd "$CHROMIUM_SOURCE" --log "$CHROMIUM_PEN_ROOT/logs/host-logic.log" \
  --status "$CHROMIUM_PEN_ROOT/logs/host-logic.json" -- \
  ninja -C out/dictpen-arm64 -j "$JOBS" \
  clang_x64/obj/base/libbase.a clang_x64/obj/crypto/libcrcrypto.a
