#!/bin/sh
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
# Bounded diagnostic only; paths/state must belong to the current trial.
set -eu
umask 077
[ "$#" = 5 ] || exit 2
engine=$1 runtime=$2 work=$3 mode=$4 url=$5
case "$engine:$mode" in chromium:required|chromium:off) ;; *) exit 2 ;; esac
mkdir -p "$work"
started=$(awk '{print $22}' /proc/$$/stat)
printf '%s:%s\n' "$$" "$started" > "$work/supervisor"
if [ "$engine" = chromium ]; then
    if grep -q 'runtime/keep-screen.sh' "$runtime/run.sh"; then
        exec env CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1 CHROMIUM_PAUSE_MINIAPP=1 \
            CHROMIUM_TEST_TIMEOUT=180 CHROMIUM_GPU_MODE="$mode" CHROMIUM_MPP_MODE="${CHROMIUM_MPP_MODE:-off}" \
            CHROMIUM_VAR_DIR="$work" CHROMIUM_PANEL_WIDTH=960 CHROMIUM_PANEL_HEIGHT=266 \
            CHROMIUM_CONTENT_X=0 CHROMIUM_CONTENT_Y=107 sh "$runtime/run.sh" "$url"
    fi
    # Legacy immutable runtimes lack a power lease. The runtime remains
    # responsible for its MiniApp pause and GPU; this wrapper owns its keeper.
    chrome_child= chrome_keeper=
    chrome_cleanup() {
        trap - EXIT INT TERM HUP
        if [ -n "$chrome_child" ]; then
            kill -TERM "$chrome_child" 2>/dev/null || true
            wait "$chrome_child" 2>/dev/null || true
        fi
        if [ -n "$chrome_keeper" ]; then
            kill -TERM -"$chrome_keeper" 2>/dev/null || true
            wait "$chrome_keeper" 2>/dev/null || true
        fi
    }
    trap chrome_cleanup EXIT
    trap 'exit 143' INT TERM HUP
    if ! grep -q 'runtime/keep-screen.sh' "$runtime/run.sh" && command -v hal-screen >/dev/null 2>&1; then
        env -u LD_LIBRARY_PATH -u LD_PRELOAD hal-screen on >/dev/null 2>&1 || true
        setsid sh "$work/keep-screen.sh" "$$" "$started" &
        chrome_keeper=$!
    fi
    env CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1 CHROMIUM_PAUSE_MINIAPP=1 \
        CHROMIUM_TEST_TIMEOUT=180 CHROMIUM_GPU_MODE="$mode" CHROMIUM_MPP_MODE="${CHROMIUM_MPP_MODE:-off}" \
        CHROMIUM_VAR_DIR="$work" CHROMIUM_PANEL_WIDTH=960 CHROMIUM_PANEL_HEIGHT=266 \
        CHROMIUM_CONTENT_X=0 CHROMIUM_CONTENT_Y=107 sh "$runtime/run.sh" "$url" &
    chrome_child=$!
    printf '%s:%s\n' "$chrome_child" "$(awk '{print $22}' /proc/$chrome_child/stat)" > "$work/runtime-supervisor"
    if wait "$chrome_child"; then chrome_code=0; else chrome_code=$?; fi
    chrome_child=
    exit "$chrome_code"
fi
