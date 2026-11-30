#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname "$0")" && pwd)
EXE=$(mktemp)
trap 'rm -f -- "$EXE"' EXIT
"${CXX:-c++}" -std=c++20 -O1 -g -Wall -Wextra -Werror \
    -fsanitize=address,undefined -fno-sanitize-recover=all -fno-pie -no-pie \
    -I "$ROOT/../shared" "$ROOT/page_canvas_test.cc" -o "$EXE"
"$EXE"
printf '%s\n' 'Page canvas bounds and pan-only geometry passed'
