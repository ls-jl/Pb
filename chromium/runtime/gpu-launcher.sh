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
# Chromium prepends this wrapper only to the GPU process command.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
firmware=
case "${1:-}" in
    --firmware-mali-g13) firmware=g13; shift ;;
    --firmware-mali-r25) firmware=r25; shift ;;
esac
[ "$#" -gt 1 ] || exit 2
case "$1" in "$ROOT/pen_browser"|"$ROOT/content_shell") ;; *) exit 2 ;; esac
gpu=0
for argument in "$@"; do
    case "$argument" in
        --type=gpu-process) gpu=$((gpu + 1)) ;;
        --type=*) exit 2 ;;
    esac
done
[ "$gpu" = 1 ] || exit 2
[ -f "$ROOT/gpu/mali/lib/libmali.so.1" ] || exit 2
export LD_LIBRARY_PATH="$ROOT:$ROOT/gpu/mali/lib:$ROOT/lib"
export LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so"
if [ -n "$firmware" ]; then
    # Order must match pen-firmware-mali.h. Keep ANGLE in the package and
    # preload only the exact firmware GBM/EGL/GLES providers the owner probed.
    export LD_LIBRARY_PATH="$ROOT:$ROOT/lib"
    libraries="libmali.so.1 libgbm.so.1 libEGL.so.1 libGLESv2.so.2"
    if [ "$firmware" = g13 ]; then libraries="libmali_hook.so.1 $libraries"; fi
    for library in $libraries; do
        [ -r "/usr/lib/$library" ] || exit 2
        LD_PRELOAD="$LD_PRELOAD:/usr/lib/$library"
    done
fi
# Keep direct diagnostic invocation as strict as the native supervisor.
# Mali is loaded explicitly; never fall through to firmware Mesa/GLVND plugins.
export GBM_DRIVERS_PATH=/dev/null LIBGL_DRIVERS_PATH=/dev/null GBM_BACKENDS_PATH=/dev/null
export __EGL_VENDOR_LIBRARY_DIRS=/dev/null __EGL_VENDOR_LIBRARY_FILENAMES=
unset LD_AUDIT GBM_BACKEND GALLIUM_DRIVER MESA_LOADER_DRIVER_OVERRIDE LIBGL_ALWAYS_SOFTWARE GBM_ALWAYS_SOFTWARE
trace_marker="$ROOT/gbm-allocation-trace"
trace_library="$ROOT/libexec/libpen-gbm-allocation-trace.so"
if [ -e "$trace_marker" ] || [ -e "$trace_library" ] || [ -L "$trace_marker" ] || [ -L "$trace_library" ]; then
    [ -f "$trace_marker" ] && [ ! -L "$trace_marker" ] || exit 2
    [ -f "$trace_library" ] && [ ! -L "$trace_library" ] || exit 2
    [ "$(cat "$trace_marker")" = bounded-v1 ] || exit 2
    export LD_PRELOAD="$trace_library:$LD_PRELOAD"
fi
exec "$@"
