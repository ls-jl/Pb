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
unset LD_PRELOAD LD_LIBRARY_PATH
source "$(dirname "$0")/build-env.sh"
BUILD_SOURCE="${GPU_BUILD_SOURCE:-$CHROMIUM_NATIVE_BUILD_ROOT/gpu}"
RUNTIME="${GPU_RUNTIME_DESTINATION:-$CHROMIUM_PEN_ROOT/stage/gpu-runtime}"
# Kernel modules are admitted separately through source-bound owner receipts.
[ ! -e "$RUNTIME" ] && [ ! -L "$RUNTIME" ] || { echo "Preserving existing GPU stage: $RUNTIME" >&2; exit 2; }
temporary="$RUNTIME.preparing"
[ ! -e "$temporary" ] && [ ! -L "$temporary" ] || { echo "Inspect incomplete GPU stage: $temporary" >&2; exit 2; }
python3 "$PROJECT_ROOT/chromium/mali_inputs.py" verify-build "$BUILD_SOURCE"
MALI_DRIVER=$(node "$PROJECT_ROOT/scripts/fetch_mali_driver.mjs" "$CHROMIUM_DOWNLOADS_ROOT/mali")
mkdir -p "$temporary/gpu/mali/lib" "$temporary/share/licenses/mali" "$temporary/libexec"
for name in libEGL.so.1 libGLESv2.so.2 libgbm.so.1 libpen-mali-gbm-compat.so; do
    install -m 0644 "$BUILD_SOURCE/$name" "$temporary/gpu/mali/lib/$name"
done
install -m 0644 "$BUILD_SOURCE/helper-build.json" "$temporary/gpu/mali/helper-build.json"
install -m 0644 "$MALI_DRIVER" "$temporary/gpu/mali/lib/libmali.so.1"
for name in END_USER_LICENCE_AGREEMENT.txt upstream-copyright source.json README.md; do
    install -m 0644 "$PROJECT_ROOT/licenses/mali/$name" "$temporary/share/licenses/mali/$name"
done
install -m 0644 "$PROJECT_ROOT/LICENSE" "$temporary/share/licenses/mali/WRAPPERS-LICENSE.txt"
node -e 'const fs=require("node:fs"); const pin=JSON.parse(fs.readFileSync(process.argv[1])); if(pin.profile!=="g29p1-gles-dev-v1")throw Error("Unknown default Mali profile"); fs.writeFileSync(process.argv[2],pin.profile+"\n",{mode:0o644,flag:"wx"})' "$PROJECT_ROOT/licenses/mali/source.json" "$temporary/mali-driver-profile"
install -m 0755 "$BUILD_SOURCE/pen-gpu-probe" "$temporary/libexec/pen-gpu-probe"
node "$PROJECT_ROOT/scripts/verify_mali_runtime.mjs" "$temporary"
node "$PROJECT_ROOT/scripts/verify_elf_abi.mjs" "$temporary"
python3 "$PROJECT_ROOT/chromium/mali_inputs.py" verify-runtime "$temporary"
mv "$temporary" "$RUNTIME"
echo "Standalone Mali staging: $RUNTIME; pass --gpu-stage explicitly to assembly"
