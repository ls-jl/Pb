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
PROJECT=$(cd -- "$(dirname "$0")/.." && pwd)
source "$PROJECT/scripts/build-env.sh"
ROOT=$CHROMIUM_PEN_ROOT
SOURCE=${WESTON_SOURCE:-$ROOT/sources/weston-10.0.1}
SDK=$DEB_SYSROOT
BASELINE=${CHROMIUM_WESTON_RUNTIME:-${CHROMIUM_BUILD_ROOT:-$CHROMIUM_WORK_ROOT/host}/device-stage}
HEADERS=${CHROMIUM_WESTON_HEADERS:-${CHROMIUM_BUILD_ROOT:-$CHROMIUM_WORK_ROOT/host}/weston-root/usr/include/libweston-10}
OUTPUT=${CHROMIUM_PLATFORM_OUTPUT:-$ROOT/platform-stage}
trial_flags=()
rga_sources=()
case "${CHROMIUM_PARENT_SURFACE_TRIAL:-}" in
    '') ;;
    1) trial_flags+=("-DPEN_PARENT_SURFACE_TRIAL=1") ;;
    *) echo 'Parent compositor trial must be explicitly 1' >&2; exit 2 ;;
esac
case "${CHROMIUM_KMS_FLIP_COMPLETION_TRIAL:-}" in
    '') ;;
    1) trial_flags+=("-DPEN_KMS_FLIP_COMPLETION_TRIAL=1") ;;
    *) echo 'KMS completion trial must be explicitly 1' >&2; exit 2 ;;
esac
case "${CHROMIUM_REPAINT_WINDOW_TRIAL:-}" in
    '') ;;
    7|11|13) trial_flags+=("-DPEN_REPAINT_WINDOW_TRIAL=$CHROMIUM_REPAINT_WINDOW_TRIAL") ;;
    *) echo 'Repaint trial must be explicitly 7, 11 or 13 ms' >&2; exit 2 ;;
esac
if [[ -n ${CHROMIUM_RGA_OUTPUT_CANDIDATE:-} ]]; then
    python3 -c 'import sys;sys.path.insert(0,sys.argv[1]);from rga_source import verify_candidate;verify_candidate(sys.argv[2])' \
        "$PROJECT/chromium" "$CHROMIUM_RGA_OUTPUT_CANDIDATE"
    trial_flags+=("-DPEN_RGA_OUTPUT_TRIAL" "-I$CHROMIUM_RGA_OUTPUT_CANDIDATE/include/rga")
    rga_sources+=("$PROJECT/chromium/platform/pen-rga-output.c")
fi
mkdir -p "$OUTPUT" "$ROOT/logs"
exec 9>"$ROOT/build.lock"
flock -n 9 || { echo 'Another Chromium build owns the platform output' >&2; exit 75; }
for path in "$SOURCE/libweston/backend.h" "$SDK/usr/include/gbm.h" \
    "$BASELINE/lib/libweston-10.so.0" "$HEADERS/libweston/backend-headless.h"; do
    [[ -f "$path" ]] || { echo "Missing platform input: $path" >&2; exit 2; }
done
# The external backend consumes the pinned private libweston ABI.
protocols="$SDK/usr/share/wayland-protocols"
if [[ -f "$BASELINE/../weston-glibc231.json" ]]; then
    PYTHONPATH="$PROJECT/chromium" python3 -B -c '
import sys
from pathlib import Path
from glibc231_weston import verify
runtime, source, headers, sdk = (Path(value).resolve() for value in sys.argv[1:])
root = runtime.parent
assert runtime == root/"runtime" and source == root/"source" and headers == root/"headers"
assert sdk == root.parent/"sysroot"
verify(root)
' "$BASELINE" "$SOURCE" "$HEADERS" "$SDK"
    protocols="$SOURCE/protocol/pen-build-protocols"
else
[[ $(sha256sum "$BASELINE/lib/libweston-10.so.0" | cut -d' ' -f1) = \
    8cbd1a70f60d32278d40397a57df259611bee5d8500b8348a30499f15f6d471e ]] || {
    echo 'Unverified libweston ABI; do not link an arbitrary backend' >&2; exit 2;
}
fi
python3 "$PROJECT/chromium/platform/protocol_inputs.py" --output "$OUTPUT/protocol" \
    --scanner "${WAYLAND_SCANNER:-$CHROMIUM_SDK_ROOT/host/packages/usr/bin/wayland-scanner}" \
    --xml "$protocols/unstable/linux-dmabuf/linux-dmabuf-unstable-v1.xml"
python3 "$PROJECT/chromium/platform/feedback_inputs.py" --output "$OUTPUT/feedback" \
    --source "$SOURCE/libweston/compositor.c" \
    --scanner "${WAYLAND_SCANNER:-$CHROMIUM_SDK_ROOT/host/packages/usr/bin/wayland-scanner}" \
    --xml "$protocols/stable/presentation-time/presentation-time.xml"
command=(clang-18 --target=aarch64-linux-gnu --sysroot="$SDK" -fuse-ld=lld-18 \
    "${trial_flags[@]}" \
    -std=c11 -O2 -fPIC -shared -Wall -Wextra -Werror \
    -I"$PROJECT/chromium/platform/weston-config" -I"$HEADERS" -I"$OUTPUT/protocol" \
    -I"$OUTPUT/feedback" \
    -I"$SOURCE/libweston" -I"$SDK/usr/include/pixman-1" -I"$SDK/usr/include/libdrm" \
    -I"$PROJECT/chromium/platform" -I"$SDK/usr/include/glib-2.0" -I"$SDK/usr/lib/aarch64-linux-gnu/glib-2.0/include" \
    "$PROJECT/chromium/platform/pen-kms.c" "$PROJECT/chromium/platform/pen-backend.c" \
    "$PROJECT/chromium/platform/pen-parent.c" \
    "$PROJECT/chromium/platform/pen-evdev.c" "$PROJECT/chromium/platform/pen-input.c" \
    "$PROJECT/chromium/platform/pen-rotation.c" \
    "$PROJECT/chromium/platform/pen-visibility.c" \
    "$PROJECT/chromium/platform/pen-visibility-copy.c" "$PROJECT/chromium/platform/pen-copy-client.c" \
    "$PROJECT/chromium/platform/pen-cached-gem.c" \
    "$PROJECT/chromium/platform/pen-gesture.c" "$PROJECT/chromium/platform/pen-admission.c" \
    "$PROJECT/chromium/platform/pen-system-edge.c" \
    "$PROJECT/chromium/platform/browser-touch-gesture.c" \
    "${rga_sources[@]}" \
    -L"$BASELINE/lib" -Wl,--no-undefined \
    -l:libweston-10.so.0 -l:libwayland-server.so.0 -l:libpixman-1.so.0 \
    -l:libdrm.so.2 -l:libgbm.so.1 -l:libglib-2.0.so.0 -ldl -lm -lpthread -o "$OUTPUT/pen-backend.so.tmp")
"${command[@]}"
mv "$OUTPUT/pen-backend.so.tmp" "$OUTPUT/pen-backend.so"
clang-18 --target=aarch64-linux-gnu --sysroot="$SDK" -fuse-ld=lld-18 \
    -std=c11 -O2 -fPIC -shared -Wall -Wextra -Werror -Wno-unused-parameter \
    -I"$PROJECT/chromium/platform" -I"$HEADERS" -I"$SDK/usr/include/pixman-1" "$PROJECT/chromium/runtime/pen-shell.c" \
    -L"$BASELINE/lib" -Wl,--no-undefined -l:libweston-10.so.0 \
    -l:libweston-desktop-10.so.0 -l:libwayland-server.so.0 -lm -o "$OUTPUT/pen-shell.so.tmp"
mv "$OUTPUT/pen-shell.so.tmp" "$OUTPUT/pen-shell.so"
clang-18 --target=aarch64-linux-gnu --sysroot="$SDK" -fuse-ld=lld-18 \
    -std=c11 -O2 -Wall -Wextra -Werror -I"$PROJECT/chromium/platform" \
    -I"$SDK/usr/include/libdrm" "$PROJECT/tools/diagnostics/pen_drm_capture.c" \
    -L"$BASELINE/lib" -l:libdrm.so.2 -l:libpng16.so.16 -o "$OUTPUT/pen-drm-capture.tmp"
mv "$OUTPUT/pen-drm-capture.tmp" "$OUTPUT/pen-drm-capture"
clang-18 --target=aarch64-linux-gnu --sysroot="$SDK" -fuse-ld=lld-18 \
    -D_GNU_SOURCE -std=c11 -O2 -Wall -Wextra -Werror -I"$SDK/usr/include/libdrm" \
    "$PROJECT/tools/diagnostics/drm_fb_dump.c" -L"$BASELINE/lib" -l:libdrm.so.2 \
    -o "$OUTPUT/drm-fb-dump.tmp"
mv "$OUTPUT/drm-fb-dump.tmp" "$OUTPUT/drm-fb-dump"
gpu_command=(clang-18 --target=aarch64-linux-gnu --sysroot="$SDK" -fuse-ld=lld-18
    -std=c11 -O2 -fPIC -shared -Wall -Wextra -Werror -Wl,--no-undefined
    -I"$SDK/usr/include/libdrm" "$PROJECT/chromium/platform/pen-alpha-gpu.c"
    "$PROJECT/chromium/platform/pen-alpha-context.c" -lEGL -lGLESv2
    -o "$OUTPUT/pen-gpu-reader.so")
"${gpu_command[@]}"
chmod 0644 "$OUTPUT/pen-gpu-reader.so"
python3 "$PROJECT/chromium/platform/record_build.py" "$OUTPUT" "$SOURCE" "$BASELINE" "$HEADERS" -- "${command[@]}" --gpu-command "${gpu_command[@]}"
file "$OUTPUT/pen-backend.so"
sha256sum "$OUTPUT/pen-backend.so"
