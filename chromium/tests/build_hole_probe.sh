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
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
source "$PROJECT/scripts/build-env.sh"
STAGE=$(mktemp -d "$CHROMIUM_WORK_ROOT/Pb/hole-probe.XXXXXX")
cp -a "$PROJECT/chromium/tests/miniapp-hole/." "$STAGE/"
BACKEND=${CHROMIUM_PROBE_KEYBOARD_BACKEND:-auto}
case "$BACKEND" in auto|textarea|global) ;; *) echo 'Invalid probe keyboard backend' >&2; exit 2 ;; esac
node -e 'const fs=require("node:fs"); const path=process.argv[1];
  const value=JSON.parse(fs.readFileSync(path,"utf8")); value.props ||= {}; value.props.keyboard_backend=process.argv[2];
  fs.writeFileSync(path,JSON.stringify(value,null,2)+"\n");' "$STAGE/src/app.json" "$BACKEND"
ln -s "$PROJECT/node_modules" "$STAGE/node_modules"
mkdir -p "$STAGE/libs"
mkdir -p "$STAGE/src/utils"
for source in keyboard.js keyboard-event.js keyboard-bridge.js display-resolver.js; do
    cp "$PROJECT/src/utils/$source" "$STAGE/src/utils/$source"
done
cp "$PROJECT/libs/arm64-orange/libjsapi_browser.so" "$STAGE/libs/"
"$BR_TOOLCHAIN/bin/aarch64-buildroot-linux-gnu-g++" -std=c++11 -Os -shared -fPIC -Wall -Wextra \
    -I"$PROJECT/jsapi/iot-miniapp-sdk/include" "$STAGE/platform-audit.cc" \
    -pthread -ldl -Wl,-unresolved-symbols=ignore-all -o "$STAGE/libs/libjsapi_pen_platform_12345.so"
(
    cd "$STAGE"
    "$PROJECT/node_modules/.bin/aiot-cli" -p
)
test -f "$STAGE/8001779591038451.1_0_0.amr"
sha256sum "$STAGE/8001779591038451.1_0_0.amr"
printf 'HOLE_PROBE_STAGE=%s\n' "$STAGE"
