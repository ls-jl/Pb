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
WORK=$(mktemp -d "${TMPDIR:-/tmp}/pen-shared-native.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
export ASAN_OPTIONS="${ASAN_OPTIONS:-abort_on_error=1:detect_leaks=1}"
export UBSAN_OPTIONS="${UBSAN_OPTIONS:-halt_on_error=1:print_stacktrace=1}"
# Non-PIE avoids the host's previously observed sanitizer startup instability.
FLAGS=(-O1 -g -fno-pie -no-pie -fno-omit-frame-pointer
    -fsanitize=address,undefined -fno-sanitize-recover=all -Wall -Wextra -Werror)
read -r -a GLIB_CFLAGS <<< "$(pkg-config --cflags glib-2.0)"
read -r -a GLIB_LIBS <<< "$(pkg-config --libs glib-2.0)"

run_native() {
    local name=$1
    if ! (ulimit -f 8192; timeout -k 2 60 "$WORK/$name") > "$WORK/$name.log" 2>&1; then
        tail -60 "$WORK/$name.log"
        exit 1
    fi
    cat "$WORK/$name.log"
    printf 'ASan/UBSan passed: %s\n' "$name"
}

timeout -k 2 60 "${CXX:-c++}" -std=c++11 "${FLAGS[@]}" -I"$PROJECT/chromium/shared" \
    "$PROJECT/chromium/tests/dmabuf-cpu-access-test.cpp" -o "$WORK/dmabuf-cpu-access"
run_native dmabuf-cpu-access
timeout -k 2 60 "${CXX:-c++}" -std=c++11 "${FLAGS[@]}" \
    -I"$PROJECT/jsapi/src/jsapi_browser" "$PROJECT/jsapi/tests/browser-session-test.cpp" \
    "$PROJECT/jsapi/src/jsapi_browser/BrowserSpawn.cpp" \
    "$PROJECT/jsapi/src/jsapi_browser/BrowserProcessIdentity.cpp" -o "$WORK/browser-session"
run_native browser-session
timeout -k 2 60 "${CC:-cc}" -std=c11 "${FLAGS[@]}" "${GLIB_CFLAGS[@]}" \
    -I"$PROJECT/chromium/platform" "$PROJECT/chromium/platform/browser-touch-gesture.c" \
    "$PROJECT/chromium/tests/browser-touch-gesture-test.c" \
    "${GLIB_LIBS[@]}" -lm -o "$WORK/browser-touch-gesture"
run_native browser-touch-gesture
