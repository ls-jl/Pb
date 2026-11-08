#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/build-env.sh"
if [ ! -w "$CHROMIUM_WORK_ROOT" ]; then
  echo "Create writable $CHROMIUM_WORK_ROOT before provisioning host tools" >&2
  exit 1
fi
mkdir -p "$CHROMIUM_DOWNLOADS_ROOT/node" "$CHROMIUM_SDK_ROOT/host"
archive=node-v20.15.1-linux-x64.tar.xz
base=https://nodejs.org/dist/v20.15.1
curl --proto '=https' -fSL --retry 3 "$base/SHASUMS256.txt" -o "$CHROMIUM_DOWNLOADS_ROOT/node/SHASUMS256.txt.tmp"
mv "$CHROMIUM_DOWNLOADS_ROOT/node/SHASUMS256.txt.tmp" "$CHROMIUM_DOWNLOADS_ROOT/node/SHASUMS256.txt"
if [ ! -f "$CHROMIUM_DOWNLOADS_ROOT/node/$archive" ]; then
  curl --proto '=https' -fSL --retry 3 "$base/$archive" -o "$CHROMIUM_DOWNLOADS_ROOT/node/$archive.tmp"
  mv "$CHROMIUM_DOWNLOADS_ROOT/node/$archive.tmp" "$CHROMIUM_DOWNLOADS_ROOT/node/$archive"
fi
(
  cd "$CHROMIUM_DOWNLOADS_ROOT/node"
  grep "  $archive\$" SHASUMS256.txt | sha256sum --check --strict
)
if [ ! -x "$CHROMIUM_NODE_ROOT/bin/node" ]; then
  tar -xJf "$CHROMIUM_DOWNLOADS_ROOT/node/$archive" -C "$CHROMIUM_SDK_ROOT/host"
fi
test "$("$CHROMIUM_NODE_ROOT/bin/node" --version)" = v20.15.1
"$CHROMIUM_NODE_ROOT/bin/npm" --version
echo 'Host Node ready. Enable with: source scripts/build-env.sh'
