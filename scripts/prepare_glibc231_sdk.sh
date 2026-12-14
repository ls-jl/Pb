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

root="${CHROMIUM_GLIBC231_ROOT:-$CHROMIUM_WORK_ROOT/glibc231}"
[[ $root = /* && $(realpath -m -- "$root") = "$root" ]] || {
  echo 'Use an absolute, unlinked compatibility build directory' >&2; exit 2;
}
PYTHONPATH="$PROJECT_ROOT/chromium" python3 -B -c 'import sys; from build_paths import isolated_path; isolated_path(sys.argv[1])' \
  "$root" </dev/null
mkdir -p "$root"
exec 9>"$root/sdk.lock"
flock -n 9
sdk="$root/sysroot"
if [[ -f "$sdk/.chromium-glibc231-sdk" ]]; then
  (cd "$root" && sha256sum --check --quiet debian-packages.sha256)
  python3 -B "$PROJECT_ROOT/chromium/glibc231_sdk.py" "$sdk"
  printf '%s\n' "$sdk"
  exit
fi
[[ ! -e "$sdk" ]] || { echo "Refuse incomplete SDK: $sdk" >&2; exit 2; }
apt="$root/apt"
mkdir -p "$apt"/{lists/partial,archives/partial,empty}
touch "$apt/status"
keyring=/usr/share/keyrings/debian-archive-bullseye-automatic.gpg
test -s "$keyring"
printf 'deb [arch=arm64 signed-by=%s] https://deb.debian.org/debian bullseye main\n' "$keyring" >"$apt/sources.list"
opts=(-o "Dir::Etc::sourcelist=$apt/sources.list" -o "Dir::Etc::sourceparts=$apt/empty"
      -o "Dir::Etc::preferencesparts=$apt/empty" -o "Dir::State::status=$apt/status"
      -o "Dir::State::lists=$apt/lists" -o "Dir::Cache::archives=$apt/archives"
      -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache=
      -o APT::Architecture=arm64 -o APT::Architectures=arm64
      -o "APT::Sandbox::User=$(id -un)" -o Acquire::Retries=2
      -o Acquire::AllowInsecureRepositories=false -o APT::Get::AllowUnauthenticated=false)
export https_proxy="${https_proxy:-${HTTPS_PROXY:-}}"
apt-get "${opts[@]}" update
packages=(libc6-dev libgcc-10-dev libstdc++-10-dev linux-libc-dev
          libglib2.0-dev libwayland-dev wayland-protocols libpixman-1-dev libinput-dev libevdev-dev
          libdrm-dev libgbm-dev libegl-dev libgles-dev libxkbcommon-dev libudev-dev
          libsqlite3-dev libcurl4-openssl-dev zlib1g-dev libexpat1-dev
          libdbus-1-dev libsystemd-dev libva-dev libcairo2-dev liblcms2-dev libpng-dev libjpeg-dev libwebp-dev
          libasound2-dev libatk1.0-dev libatk-bridge2.0-dev libnss3 libnspr4 libx11-6 libxext6 libxi6)
apt-get "${opts[@]}" --download-only --no-install-recommends -y install "${packages[@]}"
scratch=$(mktemp -d "$root/.sysroot.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
for deb in "$apt"/archives/*.deb; do
  test -s "$deb"
  dpkg-deb --extract "$deb" "$scratch"
done
test -f "$scratch/lib/aarch64-linux-gnu/libc-2.31.so"
test -f "$scratch/usr/include/sqlite3.h"
(cd "$root" && sha256sum apt/archives/*.deb) >"$root/debian-packages.sha256"
printf 'arm64-debian-bullseye\n' >"$scratch/.chromium-glibc231-sdk"
python3 -B "$PROJECT_ROOT/chromium/glibc231_sdk.py" "$scratch"
mv -T "$scratch" "$sdk"
printf '%s\n' "$sdk"
