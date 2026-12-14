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
for output in "$CHROMIUM_SDK_ROOT" "$DEB_SYSROOT" "$DEB_SYSROOT.preparing" "$DEVICE_CXX" "$CROSS_FILE"; do
  if [ -e "$output" ] || [ -L "$output" ]; then
    echo "Preserving existing SDK input/output $output; choose fresh SDK paths" >&2
    exit 1
  fi
done
bash "$PROJECT_ROOT/scripts/check_build_env.sh" --host
archive="${BR_TOOLCHAIN_ARCHIVE:?Set BR_TOOLCHAIN_ARCHIVE to the verified standalone toolchain archive}"
device_cxx="${DEVICE_CXX_SOURCE:?Set DEVICE_CXX_SOURCE to the verified firmware libstdc++.so.6.0.29}"
test -f "$archive"
test -f "$device_cxx"
mkdir -p "$CHROMIUM_SDK_ROOT/toolchains" "$CHROMIUM_DOWNLOADS_ROOT" "$DEVICE_CXX" "$(dirname "$CROSS_FILE")" "$(dirname "$DEB_SYSROOT")"
# An explicitly selected existing toolchain is read-only; extraction only creates
# the default archive layout, never a second SDK or a replacement toolchain.
if [ ! -d "$BR_TOOLCHAIN" ]; then
  test "$BR_TOOLCHAIN" = "$CHROMIUM_SDK_ROOT/toolchains/aarch64--glibc--stable-2018.11-1"
  tar -xjf "$archive" -C "$CHROMIUM_SDK_ROOT/toolchains"
fi
"$BR_TOOLCHAIN/bin/aarch64-buildroot-linux-gnu-gcc" --version
install -m 0644 "$device_cxx" "$DEVICE_CXX/libstdc++.so.6.0.29"
ln -sfn libstdc++.so.6.0.29 "$DEVICE_CXX/libstdc++.so.6"
ln -sfn libstdc++.so.6 "$DEVICE_CXX/libstdc++.so"
sha256sum "$archive" "$device_cxx" > "$CHROMIUM_SDK_ROOT/local-inputs.sha256"

# APT authenticates InRelease and package hashes in private state. No host
# foreign architecture is enabled and no downloaded target executable is run.
bash "$PROJECT_ROOT/scripts/prepare_debian_keys.sh"
keyring="$CHROMIUM_SDK_ROOT/keyrings/bookworm.gpg"
test -s "$keyring"
apt_root="$CHROMIUM_SDK_ROOT/apt-arm64"
mkdir -p "$apt_root/etc/apt" "$apt_root/var/lib/apt/lists/partial" \
  "$apt_root/var/cache/apt/archives/partial" "$apt_root/var/lib/dpkg" "$apt_root/var/log/apt"
touch "$apt_root/var/lib/dpkg/status"
printf 'deb [arch=arm64 signed-by=%s] https://deb.debian.org/debian bookworm main\n' "$keyring" > "$apt_root/etc/apt/sources.list"
apt_args=(-o "Dir=$apt_root" -o "APT::Architecture=arm64" \
  -o "APT::Architectures::=arm64" -o "APT::Sandbox::User=$(id -un)" \
  -o 'Acquire::AllowInsecureRepositories=false' -o 'APT::Get::AllowUnauthenticated=false')
apt-get "${apt_args[@]}" update
packages=(
  libc6-dev libstdc++-12-dev libgcc-12-dev linux-libc-dev \
  libglib2.0-dev libicu-dev libfreetype-dev libharfbuzz-dev \
  libdrm-dev libgbm-dev libegl1-mesa-dev libgles2-mesa-dev libwayland-dev \
  libpixman-1-dev wayland-protocols \
  libxkbcommon-dev libinput-dev libudev-dev libsqlite3-dev \
  libjpeg-dev libpng-dev libwebp-dev liblcms2-dev \
  libatk1.0-dev libatk-bridge2.0-dev \
  libasound2-dev libopus-dev libvpx-dev liborc-0.4-dev zlib1g-dev libbrotli-dev libzstd-dev
)
# See tools/CHROMIUM_SDK_INPUTS.md for the production dependency audit.
printf '%s\n' "${packages[@]}" > "$CHROMIUM_SDK_ROOT/requested-packages.txt"
apt-get "${apt_args[@]}" --download-only --no-install-recommends -y install "${packages[@]}"
temporary="$DEB_SYSROOT.preparing"
test ! -e "$temporary"
mkdir -p "$temporary"
for deb in "$apt_root"/var/cache/apt/archives/*.deb; do
  test -s "$deb"
  dpkg-deb --extract "$deb" "$temporary"
done
printf 'chromium-sdk-sysroot-v1\n' > "$temporary/.chromium-sdk-owned"
mv "$temporary" "$DEB_SYSROOT"
sha256sum "$apt_root"/var/cache/apt/archives/*.deb > "$CHROMIUM_SDK_ROOT/debian-packages.sha256"
node "$PROJECT_ROOT/scripts/relocate_sdk_metadata.mjs" "$DEB_SYSROOT"
python3 "$PROJECT_ROOT/chromium/sdk_config.py" --cross-file "$CROSS_FILE" --device-cxx "$DEVICE_CXX"
echo 'Base Chromium ARM64 sysroot prepared; independent runtime/ABI validation is still required.'
