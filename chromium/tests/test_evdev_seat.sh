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
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$PROJECT/chromium/platform/pen-evdev.c" "$PROJECT/chromium/tests/pen-evdev-test.c" \
    -o "$WORK/test"
ASAN_OPTIONS=detect_leaks=1 "$WORK/test"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$PROJECT/chromium/tests/touch_ids_test.c" -o "$WORK/touch-ids"
ASAN_OPTIONS=detect_leaks=1 "$WORK/touch-ids"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$PROJECT/chromium/platform/pen-system-edge.c" "$PROJECT/chromium/tests/pen-system-edge-test.c" \
    -o "$WORK/system-edge"
ASAN_OPTIONS=detect_leaks=1 "$WORK/system-edge"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    $(pkg-config --cflags glib-2.0) -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/platform/pen-gesture.c" "$PROJECT/chromium/platform/browser-touch-gesture.c" \
    "$PROJECT/chromium/tests/pen-gesture-test.c" $(pkg-config --libs glib-2.0) -lm -o "$WORK/gesture"
ASAN_OPTIONS=detect_leaks=1 "$WORK/gesture"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    $(pkg-config --cflags glib-2.0) -I"$PROJECT/chromium/platform" \
    "$PROJECT/chromium/platform/pen-evdev.c" "$PROJECT/chromium/platform/pen-gesture.c" \
    "$PROJECT/chromium/platform/browser-touch-gesture.c" "$PROJECT/chromium/tests/pen-evdev-gesture-test.c" \
    $(pkg-config --libs glib-2.0) -lm -o "$WORK/evdev-gesture"
ASAN_OPTIONS=detect_leaks=1 "$WORK/evdev-gesture"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    $(pkg-config --cflags glib-2.0) "$PROJECT/chromium/platform/pen-admission.c" \
    "$PROJECT/chromium/tests/pen-admission-test.c" $(pkg-config --libs glib-2.0) -o "$WORK/admission"
ASAN_OPTIONS=detect_leaks=1 "$WORK/admission"
SDK=${CHROMIUM_SDK_ROOT:-/srv/Pb-build/sdk}/debian12-arm64
SOURCE=${WESTON_SOURCE:-/srv/Pb-build/Pb/sources/weston-10.0.1}
HEADERS=/srv/Pb-build/host/weston-root/usr/include/libweston-10
build_seat() {
    local source=$1 output=$2
    shift 2
    cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -ffunction-sections -fdata-sections -idirafter "$SDK/usr/include" \
    -I"$SDK/usr/include/pixman-1" -I"$SDK/usr/include/libdrm" -I"$HEADERS" -I"$SOURCE/libweston" \
    -I"$PROJECT/chromium/platform/weston-config" \
    $(pkg-config --cflags glib-2.0) -I"$PROJECT/chromium/platform" \
    "$source" "$@" \
    "$PROJECT/chromium/platform/pen-gesture.c" "$PROJECT/chromium/platform/pen-admission.c" "$PROJECT/chromium/platform/browser-touch-gesture.c" \
    "$PROJECT/chromium/platform/pen-system-edge.c" \
    -Wl,--gc-sections $(pkg-config --libs glib-2.0) -lm -o "$output"
}
build_seat "$PROJECT/chromium/tests/pen-input-test.c" "$WORK/seat" "$PROJECT/chromium/platform/pen-evdev.c"
ASAN_OPTIONS=detect_leaks=1 "$WORK/seat" > "$WORK/seat.log"
cat "$WORK/seat.log"
PYTHONPATH="$PROJECT/chromium/tests" python3 - "$WORK/seat.log" <<'PY'
import json,re,sys
from pathlib import Path
from native_gate_trace import read_gate_trace
log=Path(sys.argv[1]).read_text()
metadata=[json.loads(row) for row in re.findall(r'Pen gate trace meta: (\{[^\n]+\})$',log,re.M)]
assert len(metadata)==2 and metadata[0]['count']>0 and metadata[1]['count']==0
cost=read_gate_trace(log,metadata[0])['visibility_cost']
assert cost['samples']>0 and cost['fault_samples']==cost['samples']
assert cost['minor_faults']==3*cost['samples'] and cost['states'][1]>0 and cost['states'][4]>0
assert cost['clock_errors']==0 and all(row['mean_ms']==0 for row in cost['phases'].values())
print('Actual native gate/profile serialization and Python reader passed; syscall/Weston boundaries mocked')
PY
build_seat "$PROJECT/chromium/tests/pen-input-clock-test.c" "$WORK/input-clock"
ASAN_OPTIONS=detect_leaks=1 "$WORK/input-clock"
build_seat "$PROJECT/chromium/tests/pen-input-authority-test.c" "$WORK/input-authority" "$PROJECT/chromium/platform/pen-evdev.c"
ASAN_OPTIONS=detect_leaks=1 "$WORK/input-authority"
build_seat "$PROJECT/chromium/tests/pen-input-readiness-test.c" "$WORK/input-readiness" \
    "$PROJECT/chromium/platform/pen-evdev.c" -l:libwayland-server.so.0
ASAN_OPTIONS=detect_leaks=1 "$WORK/input-readiness"
cc -std=c11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -I"$SDK/usr/include/libdrm" -idirafter "$SDK/usr/include" \
    "$PROJECT/chromium/tests/pen-visibility-test.c" -o "$WORK/visibility"
ASAN_OPTIONS=detect_leaks=1 "$WORK/visibility"
c++ -std=c++11 -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$PROJECT/chromium/tests/probe-session-test.cc" -o "$WORK/broker"
ASAN_OPTIONS=detect_leaks=1 "$WORK/broker"
