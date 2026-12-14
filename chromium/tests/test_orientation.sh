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
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -fno-omit-frame-pointer -fno-pie -no-pie "$PROJECT/chromium/tests/orientation_test.c" -lm -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -fno-omit-frame-pointer -fno-pie -no-pie "$PROJECT/chromium/tests/rotation_animation_test.c" -lm -o "$WORK/animation"
ASAN_OPTIONS=detect_leaks=1 "$WORK/animation"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -fno-omit-frame-pointer -fno-pie -no-pie "$PROJECT/chromium/tests/web_sensor_test.c" -lm -o "$WORK/web-sensor"
ASAN_OPTIONS=detect_leaks=1 "$WORK/web-sensor"
SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
HEADERS=${CHROMIUM_WESTON_HEADERS:-/srv/Pb-build/host/weston-root/usr/include/libweston-10}
SOURCE=${WESTON_SOURCE:-/srv/Pb-build/Pb/sources/weston-10.0.1}
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -fno-omit-frame-pointer -fno-pie -no-pie -idirafter "$SDK/usr/include" \
  -I"$PROJECT/chromium/platform/weston-config" -I"$SDK/usr/include/pixman-1" \
  -I"$HEADERS" -I"$SOURCE/libweston" "$PROJECT/chromium/tests/orientation_transaction_test.c" \
  -l:libwayland-server.so.0 -lm -o "$WORK/transaction"
ASAN_OPTIONS=detect_leaks=1 "$WORK/transaction"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -DPEN_ORIENTATION_SENSOR_TEST \
  -fsanitize=address,undefined -fno-pie -no-pie \
  "$PROJECT/chromium/runtime/pen-orientation-sensor.c" -lm -o "$WORK/sensor"
python3 "$PROJECT/chromium/tests/test_orientation_sensor.py" "$WORK/sensor"
python3 "$PROJECT/chromium/tests/test_orientation_authority.py"
python3 "$PROJECT/chromium/tests/test_orientation_ipc_cleanup.py"
python3 "$PROJECT/chromium/tests/test_orientation_output_metrics.py"
python3 "$PROJECT/chromium/tests/test_orientation_layout.py"
python3 "$PROJECT/chromium/tests/test_orientation_toggle.py"
