#!/bin/sh
# Bounded diagnostic only; paths/state must belong to the current trial.
set -eu
umask 077
[ "$#" = 5 ] || exit 2
engine=$1 runtime=$2 work=$3 mode=$4 url=$5
case "$engine:$mode" in chromium:required|chromium:off|wpe:required|wpe:off) ;; *) exit 2 ;; esac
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
child= watcher= hosts=
cleanup() {
    trap - EXIT INT TERM HUP
    [ -z "$watcher" ] || kill -TERM -"$watcher" 2>/dev/null || true
    if [ -n "$child" ]; then
        kill -TERM -"$child" 2>/dev/null || true
        count=0
        while kill -0 -"$child" 2>/dev/null && [ "$count" -lt 80 ]; do
            state=$(awk '{print $3}' /proc/"$child"/stat 2>/dev/null || true)
            case "$state" in Z|'') wait "$child" 2>/dev/null || true ;; esac
            sleep 0.1
            count=$((count + 1))
        done
        if kill -0 -"$child" 2>/dev/null; then
            echo 'Owned WPE group timed out during shutdown' >&2
            kill -KILL -"$child" 2>/dev/null || true
        fi
        wait "$child" 2>/dev/null || true
    fi
    [ -z "$watcher" ] || wait "$watcher" 2>/dev/null || true
    for token in $hosts; do
        pid=${token%%:*} birth=${token#*:}
        if [ "$(cat /proc/$pid/comm 2>/dev/null || true)" = miniapp ] && \
            [ "$(awk '{print $22}' /proc/$pid/stat 2>/dev/null || true)" = "$birth" ]; then
            kill -CONT "$pid" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT
trap 'exit 143' INT TERM HUP
for pid in $(pidof miniapp); do
    [ "$(awk '{print $3}' /proc/$pid/stat)" != T ] || exit 2
    birth=$(awk '{print $22}' /proc/$pid/stat)
    kill -STOP "$pid"
    hosts="$hosts $pid:$birth"
done
setsid sh "$work/watch-session.sh" 180 "$$" "$started" "$work/stop-reason" $hosts &
watcher=$!
setsid env WPE_VAR_DIR="$work" WPE_GPU_MODE="$mode" \
    WPE_PANEL_SIZE=960x266 WPE_VIEWPORT=960x266 WPE_DRM_VIEWPORT=960x266 \
    WPE_DRM_MODE=480x960 WPE_PANEL_ROTATION=270 WPE_TOUCH_ROTATION=270 \
    WPE_PANEL_CRTC_X=107 WPE_DRM_ROTATED_X=107 WPE_TOUCH_ACTIVE_X=107..373 \
    WPE_RAW_TOUCH=0 WPE_TOUCH_DEVICE= WPE_DRM_USE_OVERLAY=1 WPE_DRM_SKIP_MASTER=1 \
    WPE_DRM_ZPOS=3 WPE_START_URL_OVERRIDE=1 WPE_CHROME_ENABLED=0 WPE_CLOUD_AUTOSTART=0 \
    sh "$runtime/run.sh" "$url" /dev/dri/card0 960x266 270 &
child=$!
wait "$child"
