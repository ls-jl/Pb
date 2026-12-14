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
directory="$CHROMIUM_DOWNLOADS_ROOT/host-packages"
prefix="$CHROMIUM_SDK_ROOT/host/packages"
mkdir -p "$directory" "$prefix" "$CHROMIUM_SDK_ROOT/host/bin"
cd "$directory"
# apt-get download verifies against the host's authenticated package indexes.
# Extract only; never install packages or change the host package database.
for package in unifdef libwayland-bin; do
  apt-get download "$package"
  for deb in "${package}"_*.deb; do
    test "$(dpkg-deb -f "$deb" Architecture)" = amd64
    dpkg-deb --extract "$deb" "$prefix"
  done
done
for tool in unifdef unifdefall wayland-scanner; do
  test -x "$prefix/usr/bin/$tool"
  ln -sfn "$prefix/usr/bin/$tool" "$CHROMIUM_SDK_ROOT/host/bin/$tool"
done
sha256sum ./*.deb > "$CHROMIUM_SDK_ROOT/host-packages.sha256"
