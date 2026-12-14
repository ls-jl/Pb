#!/bin/sh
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
# Bounded by the launching session identity, including PID reuse protection.
set -eu
[ "$#" = 2 ] || exit 2
parent=$1 birth=$2
case "$parent:$birth" in *[!0-9:]*|'') exit 2 ;; esac
command -v hal-screen >/dev/null 2>&1 || exit 0
alive() {
    record=$(awk '{print $3 " " $22}' /proc/$parent/stat 2>/dev/null || true)
    case "$record" in ''|Z\ *|X\ *) return 1 ;; esac
    [ "${record#* }" = "$birth" ]
}
while alive; do
    env -u LD_LIBRARY_PATH -u LD_PRELOAD hal-screen keep >/dev/null 2>&1 || true
    sleep 20
done
