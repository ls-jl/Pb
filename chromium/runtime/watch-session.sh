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
set -eu
limit=$1
parent=$2
parent_started=$3
reason_file=$4
shift 4
ticks=0
while [ "$(awk '{print $22}' /proc/$parent/stat 2>/dev/null || true)" = "$parent_started" ]; do
    reason=
    for token do
        pid=${token%%:*}
        started=${token#*:}
        if [ "$(cat /proc/$pid/comm 2>/dev/null || true)" != miniapp ] || \
           [ "$(awk '{print $22}' /proc/$pid/stat 2>/dev/null || true)" != "$started" ]; then
            reason=host_changed
            break
        fi
    done
    if [ "$ticks" -ge "$limit" ]; then reason=timeout; fi
    if [ -n "$reason" ]; then
        printf '%s\n' "$reason" > "$reason_file"
        if [ "$(awk '{print $22}' /proc/$parent/stat 2>/dev/null || true)" = "$parent_started" ]; then
            kill -TERM "$parent"
        fi
        exit 0
    fi
    sleep 1
    ticks=$((ticks + 1))
done
