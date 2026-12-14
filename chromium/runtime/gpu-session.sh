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
# Probe existing system GPU only. The native supervisor owns browser restarts.
set -eu
umask 077
DIR=$1
VAR_DIR=$2
case "${CHROMIUM_GPU_MODE-auto}" in auto|required) ;; *) exit 2 ;; esac
trap 'exit 143' TERM INT HUP
profile=cpu-unavailable
if [ -c /dev/mali0 ]; then
    echo "Pen GPU: existing /dev/mali0; kernel modules remain system-owned"
    if LD_LIBRARY_PATH="$DIR/gpu/mali/lib:$DIR/lib" \
      LD_PRELOAD="$DIR/gpu/mali/lib/libpen-mali-gbm-compat.so" \
      "$DIR/libexec/pen-gpu-probe" "${CHROMIUM_DRM_DEVICE:?missing selected DRM device}"; then
        profile=gpu
    else
        profile=cpu-fallback
    fi
else
    # The packaged g17 KO has an unresolved power/refcount teardown defect.
    # A matching release string is not evidence that autoload is safe.
    echo "Pen GPU unavailable: reason=module_autoload_unvalidated; existing /dev/mali0 required"
fi
"$DIR/pen_state" "$VAR_DIR" gpu-profile "$profile"
if IFS= read -r command; then
    case "$command" in stop|retain) ;; *) exit 2 ;; esac
else
    exit 93
fi
