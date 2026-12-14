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
# Resolve the standalone SDK and owned output without modifying shared inputs.
_chromium_project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
if [[ -n "${PROJECT_ROOT:-}" ]] &&
    [[ "$(cd -- "$PROJECT_ROOT" 2>/dev/null && pwd -P)" != "$_chromium_project_root" ]]; then
  echo 'PROJECT_ROOT belongs to another checkout; unset it and use the current build scripts' >&2
  return 2 2>/dev/null || exit 2
fi
export PROJECT_ROOT="$_chromium_project_root"
unset _chromium_project_root
export CHROMIUM_WORK_ROOT="${CHROMIUM_WORK_ROOT:-/srv/Pb-build}"
export CHROMIUM_PEN_ROOT="${CHROMIUM_PEN_ROOT:-$CHROMIUM_WORK_ROOT/Pb}"
export CHROMIUM_SDK_ROOT="${CHROMIUM_SDK_ROOT:-$CHROMIUM_WORK_ROOT/sdk}"
export CHROMIUM_NATIVE_BUILD_ROOT="${CHROMIUM_NATIVE_BUILD_ROOT:-$CHROMIUM_PEN_ROOT/build}"
export CHROMIUM_DOWNLOADS_ROOT="${CHROMIUM_DOWNLOADS_ROOT:-$CHROMIUM_WORK_ROOT/downloads}"
export CHROMIUM_SOURCE="${CHROMIUM_SOURCE:-$CHROMIUM_WORK_ROOT/research/chromium/chromium-150}"
export JSAPI_BUILD_ROOT="${JSAPI_BUILD_ROOT:-$CHROMIUM_NATIVE_BUILD_ROOT/jsapi}"
export JSAPI_TOOLCHAIN_ROOT="${JSAPI_TOOLCHAIN_ROOT:-${BR_TOOLCHAIN:-$CHROMIUM_SDK_ROOT/toolchains/aarch64--glibc--stable-2018.11-1}}"
export BR_TOOLCHAIN="$JSAPI_TOOLCHAIN_ROOT"
export BR_SYSROOT="$BR_TOOLCHAIN/aarch64-buildroot-linux-gnu/sysroot"
export DEB_SYSROOT="${DEB_SYSROOT:-$CHROMIUM_SDK_ROOT/debian12-arm64}"
export DEVICE_CXX="${DEVICE_CXX:-$CHROMIUM_SDK_ROOT/device-libstdcxx29/lib}"
export FULL_PREFIX="${FULL_PREFIX:-$DEB_SYSROOT/usr}"
export CROSS_FILE="${CROSS_FILE:-$CHROMIUM_SDK_ROOT/meson-arm64.ini}"
export JOBS="${JOBS:-6}"
export LINK_JOBS="${LINK_JOBS:-1}"
export THINLTO_JOBS="${THINLTO_JOBS:-2}"
export CHROMIUM_CLANG="${CHROMIUM_CLANG:-clang-18}"
export CHROMIUM_CLANGXX="${CHROMIUM_CLANGXX:-clang++-18}"
export CHROMIUM_NODE_ROOT="${CHROMIUM_NODE_ROOT:-$CHROMIUM_SDK_ROOT/host/node-v20.15.1-linux-x64}"
export PATH="$CHROMIUM_NODE_ROOT/bin:$CHROMIUM_SDK_ROOT/host/bin:$PATH"
_chromium_legacy_source="$(dirname -- "$PROJECT_ROOT")/web_browser"
for _chromium_name in CHROMIUM_WORK_ROOT CHROMIUM_PEN_ROOT CHROMIUM_SDK_ROOT \
    CHROMIUM_BUILD_ROOT CHROMIUM_NATIVE_BUILD_ROOT CHROMIUM_DOWNLOADS_ROOT \
    JSAPI_BUILD_ROOT JSAPI_TOOLCHAIN_ROOT BR_TOOLCHAIN BR_SYSROOT DEB_SYSROOT \
    DEVICE_CXX FULL_PREFIX CROSS_FILE CHROMIUM_NODE_ROOT CHROMIUM_SOURCE \
    CHROMIUM_WESTON_RUNTIME CHROMIUM_WESTON_HEADERS; do
  _chromium_value="${!_chromium_name-}"
  [[ -n "$_chromium_value" ]] || continue
  _chromium_selected=$(realpath -m -- "$_chromium_value")
  case "$_chromium_selected/" in
    /srv/wpe-build/*|"$_chromium_legacy_source/"*)
      echo "Legacy WPE build/source paths are not Chromium inputs: $_chromium_name" >&2
      return 2 2>/dev/null || exit 2 ;;
  esac
done
unset _chromium_legacy_source _chromium_name _chromium_value _chromium_selected
