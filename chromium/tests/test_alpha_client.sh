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
umask 022
PROJECT=$(cd -- "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/runtime/libexec" "$WORK/runtime/lib"
FLAGS=(-std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie)
cc "${FLAGS[@]}" -DALPHA_CLIENT_FIXTURE "$PROJECT/chromium/tests/alpha_worker_test.c" -o "$WORK/worker0"
for fault in {1..21}; do
    cc "${FLAGS[@]}" -DALPHA_FAULT="$fault" "$PROJECT/chromium/tests/alpha_fault_worker.c" -o "$WORK/worker$fault"
done
cc "${FLAGS[@]}" "$PROJECT/chromium/tests/pen-alpha-client-test.c" -o "$WORK/client"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$WORK/client" "$WORK/runtime" "$WORK" | tee "$WORK/client.log"
PYTHONPATH="$PROJECT/chromium/tests" python3 - "$WORK/client.log" <<'PY'
import sys
from pathlib import Path
from native_alpha_trace import read_alpha_trace,analyze_alpha_trace
trace=read_alpha_trace(Path(sys.argv[1]).read_text());assert trace['count']==32
stats=analyze_alpha_trace(trace);assert stats['samples']==32 and stats['expired']==0
print('Actual worker/client/C serializer/Python phase reader: 32 jobs passed; host DMA sync mocked')
PY
