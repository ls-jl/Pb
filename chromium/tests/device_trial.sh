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
umask 077
[ "$#" = 4 ] || exit 2
root=$1
workdir=$2
mode=$3
url=$4
case "$mode" in auto|off|required) ;; *) exit 2 ;; esac
mkdir -p "$workdir"
code=0
env CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1 CHROMIUM_PAUSE_MINIAPP=1 \
    CHROMIUM_TEST_TIMEOUT=120 CHROMIUM_GPU_MODE="$mode" \
    CHROMIUM_VAR_DIR="$workdir" \
    sh "$root/run.sh" "$url" > "$workdir/trial.log" 2>&1 || code=$?
printf '%s\n' "$code" > "$workdir/trial-exit-code"
printf 'PEN_TRIAL_EXIT=%s\n' "$code"
exit "$code"
