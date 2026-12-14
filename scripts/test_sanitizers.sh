#!/usr/bin/env bash
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
set -euo pipefail
source "$(dirname "$0")/build-env.sh"
mkdir -p "$CHROMIUM_NATIVE_BUILD_ROOT/sanitizers"
directory=$(mktemp -d "$CHROMIUM_NATIVE_BUILD_ROOT/sanitizers/run.XXXXXX")
export ASAN_OPTIONS="${ASAN_OPTIONS:-abort_on_error=1:detect_leaks=1}"
export UBSAN_OPTIONS="${UBSAN_OPTIONS:-halt_on_error=1:print_stacktrace=1}"
export PYTHONDONTWRITEBYTECODE=1
# Use non-PIE test executables after observing unstable PIE sanitizer startup.
flags=(-O1 -g -fno-pie -no-pie -fno-omit-frame-pointer
  -fsanitize=address,undefined -fno-sanitize-recover=all -Wall -Wextra -Werror)

run_test() {
  local name=$1
  shift
  # Python runners also compile debug fixtures; the executable-only 8 MiB cap is too small.
  local file_limit=65536
  # This ownership test creates a real 1 GiB file, but mocks all kernel swap calls.
  # Give only that test a bounded 2 GiB file limit; keep the normal cap elsewhere.
  [[ "$name" != session-swap ]] || file_limit=2097152
  if ! (ulimit -f "$file_limit"; timeout -k 5 300 "$@") > "$directory/$name.log" 2>&1; then
    tail -60 "$directory/$name.log"
    printf 'Sanitizer test failed: %s (logs: %s)\n' "$name" "$directory" >&2
    exit 1
  fi
  printf 'ASan/UBSan passed: %s\n' "$name"
}

cd "$PROJECT_ROOT"
run_test shared-native bash scripts/test_shared_native.sh
run_test platform-compat bash chromium/tests/test_platform_compat.sh
run_test display-backend python3 chromium/tests/test_display_backend.py
run_test backend-gbm-failure python3 chromium/tests/test_backend_gbm_failure.py
run_test output-fence python3 chromium/tests/test_output_fence.py
run_test heap-ownership python3 chromium/tests/test_pen_heap_ownership.py
run_test legacy-heap-mapping python3 chromium/tests/test_legacy419_heap.py
run_test parent-surface python3 chromium/tests/test_parent_surface_policy.py
run_test presentation-feedback python3 chromium/tests/test_feedback_inputs.py
run_test selection-menu-expansion python3 chromium/tests/test_selection_menu_expansion.py
run_test session-swap python3 chromium/tests/test_session_swap.py
run_test process-identity python3 chromium/tests/test_process_identity.py
run_test inherited-null python3 chromium/tests/test_inherited_null.py
run_test preopened-entropy python3 chromium/tests/test_preopened_entropy.py
run_test page-canvas-view python3 chromium/tests/test_page_canvas_view.py
run_test extension-package env PB_EXTENSION_PACKAGE_SANITIZERS=undefined python3 chromium/tests/test_extension_package.py
run_test local-pinyin python3 chromium/tests/test_pen_pinyin_engine.py --sanitizers
run_test local-keyboard-layout python3 chromium/tests/test_local_keyboard_layout.py
run_test screen-safety python3 chromium/tests/test_screen_safety.py
run_test local-keyboard-controller python3 chromium/tests/test_local_keyboard_controller.py
read -r -a glib_cflags <<< "$(pkg-config --cflags glib-2.0)"
read -r -a glib_libs <<< "$(pkg-config --libs glib-2.0)"

build_native() {
  local name=$1
  shift
  timeout -k 2 60 "${CC:-cc}" -std=c11 "${flags[@]}" "${glib_cflags[@]}" \
    -I"$PROJECT_ROOT/chromium/platform" "$@" "${glib_libs[@]}" -lm -o "$directory/$name"
  run_test "$name" "$directory/$name"
}

build_native evdev chromium/platform/pen-evdev.c chromium/tests/pen-evdev-test.c
build_native system-edge chromium/platform/pen-system-edge.c chromium/tests/pen-system-edge-test.c
build_native gesture chromium/platform/pen-gesture.c chromium/platform/browser-touch-gesture.c \
  chromium/tests/pen-gesture-test.c
build_native evdev-gesture chromium/platform/pen-evdev.c chromium/platform/pen-gesture.c \
  chromium/platform/browser-touch-gesture.c chromium/tests/pen-evdev-gesture-test.c
build_native admission chromium/platform/pen-admission.c chromium/tests/pen-admission-test.c

# These runners compile production classes/helpers and execute host-only faults.
for name in pen_memory_policy production_embedder browser_spawn host_input_state \
    native_supervisor gpu_owner_probe; do
  run_test "$name" python3 "chromium/tests/test_$name.py"
done
run_test gpu-reset-sequence python3 chromium/tests/test_gpu_reset_sequence.py \
  ResetTests.test_actual_sequence_under_sanitizers \
  ResetTests.test_shared_body_move_preserves_measured_pm_identity_io
printf 'Chromium sanitizer logs: %s\n' "$directory"
