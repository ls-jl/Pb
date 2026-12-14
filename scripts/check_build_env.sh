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
source "$(dirname "$0")/build-env.sh"
mode="${1:---all}"
case "$mode" in --host|--all) ;; *) echo 'Usage: check_build_env.sh --host|--all' >&2; exit 2 ;; esac
errors=0
missing() { printf 'MISSING: %s\n' "$*" >&2; errors=$((errors + 1)); }
for tool in node npm git cmake ninja "$CHROMIUM_CLANG" "$CHROMIUM_CLANGXX" ld.lld-18 \
    meson pkg-config cc c++ readelf curl unzip zip python3; do
  command -v "$tool" >/dev/null 2>&1 || missing "host command $tool"
done
for dependency in glib-2.0 sqlite3; do
  pkg-config --exists "$dependency" || missing "host development package $dependency"
done
for value in "$JOBS" "$LINK_JOBS" "$THINLTO_JOBS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || missing "invalid concurrency $value"
done
[ -d "$CHROMIUM_WORK_ROOT" ] && [ -w "$CHROMIUM_WORK_ROOT" ] || missing "writable $CHROMIUM_WORK_ROOT"
if [ "$mode" = --all ]; then
  for file in "$BR_TOOLCHAIN/bin/aarch64-buildroot-linux-gnu-gcc" \
      "$DEB_SYSROOT/usr/include/stdio.h" "$DEVICE_CXX/libstdc++.so.6.0.29"; do
    [ -e "$file" ] || missing "$file"
  done
  python3 -c 'import elftools' 2>/dev/null || missing 'Python pyelftools (use the prepared build venv)'
  source="${CHROMIUM_SOURCE:-$CHROMIUM_WORK_ROOT/research/chromium/chromium-150}"
  revision=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["chromium"]["revision"])' "$PROJECT_ROOT/chromium/sources.json")
  actual=$(git -C "$source" rev-parse HEAD 2>/dev/null || true)
  [ "$actual" = "$revision" ] || missing 'pinned Chromium checkout'
fi
printf 'build root=%s sdk=%s jobs=%s link_jobs=%s thinlto_jobs=%s\n' \
  "$CHROMIUM_NATIVE_BUILD_ROOT" "$CHROMIUM_SDK_ROOT" "$JOBS" "$LINK_JOBS" "$THINLTO_JOBS"
if [ "$errors" -ne 0 ]; then
  echo "Preflight failed: $errors prerequisites missing; no build started" >&2
  exit 1
fi
available=$(df -Pk "$CHROMIUM_WORK_ROOT" | awk 'NR==2 { print $4 }')
if [ "$mode" = --all ] && [ "${available:-0}" -lt 20971520 ]; then
  echo 'Preflight failed: at least 20 GiB free required for an incremental engine build' >&2
  exit 1
fi
echo 'Build environment preflight passed'
