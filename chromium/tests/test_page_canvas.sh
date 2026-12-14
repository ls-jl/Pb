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
ROOT=$(cd -- "$(dirname "$0")" && pwd)
EXE=$(mktemp)
trap 'rm -f -- "$EXE"' EXIT
"${CXX:-c++}" -std=c++20 -O1 -g -Wall -Wextra -Werror \
    -fsanitize=address,undefined -fno-sanitize-recover=all -fno-pie -no-pie \
    -I "$ROOT/../shared" "$ROOT/page_canvas_test.cc" -o "$EXE"
"$EXE"
printf '%s\n' 'Page canvas bounds and pan-only geometry passed'
