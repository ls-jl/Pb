#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "$0")/.." && pwd)
temporary=$(mktemp -d)
trap 'rm -rf -- "$temporary"' EXIT
c++ -std=c++11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    "$project/jsapi/tests/browser_focus_request_test.cpp" -o "$temporary/test"
ASAN_OPTIONS=halt_on_error=1:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$temporary/test"
node "$project/tools/diagnostics/native-focus-root/test-rtti.mjs"
printf '%s\n' 'Production focus queue: one task, page/target/generation cancellation, ordering, failure and ownership passed'
