#!/usr/bin/env bash
# Source in the owned build process; do not modify the user's login environment.
source "$(dirname -- "${BASH_SOURCE[0]}")/../../scripts/build-env.sh"
export CHROMIUM_WORK_ROOT=${CHROMIUM_WORK_ROOT:-/srv/chromium-build}
export CHROMIUM_BUILD_ROOT=${CHROMIUM_BUILD_ROOT:-$CHROMIUM_WORK_ROOT/chromium-build}
export GIT_CONFIG_GLOBAL=${GIT_CONFIG_GLOBAL:-$HOME/.gitconfig}
export HOME="$CHROMIUM_BUILD_ROOT/home"
export TMPDIR="$CHROMIUM_BUILD_ROOT/tmp"
export XDG_CACHE_HOME="$CHROMIUM_BUILD_ROOT/cache"
export CIPD_CACHE_DIR="$XDG_CACHE_HOME/cipd"
export VPYTHON_VIRTUALENV_ROOT="$XDG_CACHE_HOME/vpython"
export CARGO_HOME="$XDG_CACHE_HOME/cargo"
export RUSTUP_HOME="$XDG_CACHE_HOME/rustup"
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME"
export GIT_TERMINAL_PROMPT=0
export DEPOT_TOOLS_UPDATE=0
export PATH="$CHROMIUM_BUILD_ROOT/tools/depot_tools:/usr/local/bin:/usr/bin:/bin"
CHROMIUM_PINNED_TOOLS=${CHROMIUM_SOURCE:-$CHROMIUM_WORK_ROOT/research/chromium/chromium-150}/third_party/depot_tools
if [[ -x "$CHROMIUM_PINNED_TOOLS/gclient" ]]; then
  export PATH="$CHROMIUM_PINNED_TOOLS:$PATH"
fi
unset DEPOT_TOOLS_DIR
unset CC CXX AR NM STRIP CROSS_COMPILE SDKROOT CFLAGS CXXFLAGS LDFLAGS
unset PKG_CONFIG_PATH PKG_CONFIG_LIBDIR PKG_CONFIG_SYSROOT_DIR
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH LIBRARY_PATH LD_LIBRARY_PATH
