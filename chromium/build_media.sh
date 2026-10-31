#!/usr/bin/env bash
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")" && pwd)
ROOT=${CHROMIUM_PEN_ROOT:-/srv/wpe-build/chromium-pen}
SDK=${CHROMIUM_MEDIA_SYSROOT:-/srv/wpe-build/sdk/debian12-arm64}
BR=${CHROMIUM_MEDIA_GCC:-/srv/wpe-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1}
export CHROMIUM_MEDIA_SYSROOT="$SDK" CHROMIUM_MEDIA_GCC="$BR"
python3 "$PROJECT/prepare_media.py"
mkdir -p "$ROOT/build" "$ROOT/stage"
export PKG_CONFIG_LIBDIR="$ROOT/stage/lib/pkgconfig:$SDK/usr/lib/aarch64-linux-gnu/pkgconfig:$SDK/usr/share/pkgconfig"
unset PKG_CONFIG_PATH PKG_CONFIG_SYSROOT_DIR LD_LIBRARY_PATH LD_PRELOAD
cmake -G Ninja -S "$ROOT/sources/mpp" -B "$ROOT/build/mpp" \
  -DCMAKE_TOOLCHAIN_FILE="$PROJECT/media-toolchain.cmake" -DCMAKE_BUILD_TYPE=MinSizeRel \
  -DCMAKE_INSTALL_PREFIX="$ROOT/stage" -DCMAKE_INSTALL_LIBDIR=lib \
  -DRKPLATFORM=ON -DHAVE_DRM=ON -DBUILD_TEST=ON
cmake --build "$ROOT/build/mpp" -j "${JOBS:-6}"
cmake --install "$ROOT/build/mpp"
mkdir -p "$ROOT/build/v4l-utils-pen"
cd "$ROOT/build/v4l-utils-pen"
CC="clang-18 --target=aarch64-buildroot-linux-gnu --gcc-toolchain=$BR --sysroot=$SDK" \
CXX="clang++-18 --target=aarch64-buildroot-linux-gnu --gcc-toolchain=$BR --sysroot=$SDK" \
AR="$BR/bin/aarch64-buildroot-linux-gnu-ar" \
CFLAGS='-Os -fPIC -mcpu=cortex-a53 -D_FILE_OFFSET_BITS=64 -D_LARGEFILE64_SOURCE' \
LDFLAGS='-fuse-ld=lld-18' \
"$ROOT/sources/v4l-utils-pen/configure" --host=aarch64-linux-gnu \
  --prefix="$ROOT/stage" --libdir="$ROOT/stage/lib" --disable-static \
  --disable-v4l-utils --disable-libdvbv5 --disable-qv4l2 --disable-qvidcap --without-jpeg
make -j "${JOBS:-6}" -C lib
make -C lib install
meson setup --reconfigure "$ROOT/build/libv4l-rkmpp" \
  "${LIBV4L_RKMPP_SOURCE:-/srv/wpe-build/research/chromium/libv4l-rkmpp}" \
  --cross-file "$ROOT/media-cross.ini" --prefix="$ROOT/stage" --libdir=lib \
  --buildtype=minsize -Dmax-dec-width=1920 -Dmax-dec-height=1080
meson compile -C "$ROOT/build/libv4l-rkmpp" -j "${JOBS:-6}"
meson install -C "$ROOT/build/libv4l-rkmpp"
