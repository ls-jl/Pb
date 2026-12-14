#!/bin/sh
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
set -eu
umask 077
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
unset LD_PRELOAD LD_AUDIT LIBGL_DRIVERS_PATH GBM_BACKENDS_PATH GBM_BACKEND
unset GALLIUM_DRIVER MESA_LOADER_DRIVER_OVERRIDE LIBGL_ALWAYS_SOFTWARE GBM_ALWAYS_SOFTWARE
export LD_LIBRARY_PATH="$ROOT/lib"
ENGINE=content_shell
if [ -f "$ROOT/pen_browser" ]; then
    [ ! -e "$ROOT/content_shell" ] || { echo 'Runtime contains two browser engines' >&2; exit 2; }
    ENGINE=pen_browser
fi
[ -x "$ROOT/$ENGINE" ] || exit 2
[ "$(uname -m)" = aarch64 ] || { echo 'ARM64 runtime only' >&2; exit 2; }
if [ "${CHROMIUM_DIAGNOSTIC_NO_SANDBOX:-0}" != 1 ]; then
    echo 'Refusing root prototype launch without explicit diagnostic no-sandbox acknowledgement' >&2
    exit 2
fi
echo 'SECURITY: sandbox=disabled mode=development-only; not approved for public release' >&2
# Match the native supervisor's firmware PCM latency and diagnostic range.
AUDIO_BUFFER_FRAMES=${CHROMIUM_AUDIO_BUFFER_FRAMES-960}
case "$AUDIO_BUFFER_FRAMES" in ''|*[!0-9]*) echo 'Invalid audio buffer size' >&2; exit 2 ;; esac
[ "$AUDIO_BUFFER_FRAMES" -ge 0 ] 2>/dev/null && [ "$AUDIO_BUFFER_FRAMES" -le 8192 ] 2>/dev/null || {
    echo 'Invalid audio buffer size' >&2; exit 2;
}
if [ "$ENGINE" = pen_browser ]; then
    AUDIO_MIXER=${CHROMIUM_AUDIO_MIXER-single}
    case "$AUDIO_MIXER" in single|upstream) ;; *) echo 'Invalid audio mixer' >&2; exit 2 ;; esac
fi
GPU_MODE=${CHROMIUM_GPU_MODE:-auto}
case "$GPU_MODE" in auto|off|required) ;; *) exit 2 ;; esac
MPP_MODE=${CHROMIUM_MPP_MODE:-auto}
case "$MPP_MODE" in auto|off) ;; *) exit 2 ;; esac
MEMORY_POLICY=${CHROMIUM_PEN_MEMORY_POLICY:-auto}
case "$MEMORY_POLICY" in auto|balanced|baseline) ;; *) echo 'Invalid memory policy' >&2; exit 2 ;; esac
COMPILER_PROFILE=${CHROMIUM_PEN_COMPILER_PROFILE:-auto}
case "$COMPILER_PROFILE" in auto|4-2|2-1|1-1) ;; *) echo 'Invalid compiler profile' >&2; exit 2 ;; esac
PRESSURE_POLICY=${CHROMIUM_PEN_PRESSURE_POLICY:-on}
case "$PRESSURE_POLICY" in on|off) ;; *) echo 'Invalid pressure policy' >&2; exit 2 ;; esac
GPU_LIBRARY_SCOPE=${CHROMIUM_PEN_GPU_LIBRARY_SCOPE:-global}
case "$GPU_LIBRARY_SCOPE" in global|scoped) ;; *) echo 'Invalid GPU library scope' >&2; exit 2 ;; esac
OUTPUT_MODE=${CHROMIUM_OUTPUT_MODE:-exclusive}
case "$OUTPUT_MODE" in
    exclusive) ;;
    cooperative)
        . "$ROOT/runtime/cooperative-output.sh"
        validate_cooperative_output
        [ "$GPU_LIBRARY_SCOPE" = scoped ] || { echo 'Cooperative GPU requires scoped loading' >&2; exit 2; }
        ;;
    *) echo 'Invalid Chromium output mode' >&2; exit 2 ;;
esac
TIME_LIMIT=${CHROMIUM_TEST_TIMEOUT:-120}
case "$TIME_LIMIT" in ''|*[!0-9]*) exit 2 ;; esac
[ "$TIME_LIMIT" -ge 15 ] && [ "$TIME_LIMIT" -le 600 ] || exit 2
URL=${1:-about:blank}
case "$URL" in https://*|http://*|file://*|about:blank) ;; *) exit 2 ;; esac
VAR_DIR=${CHROMIUM_VAR_DIR:-$ROOT/var}
mkdir -p "$VAR_DIR/home" "$VAR_DIR/cache" "$VAR_DIR/tmp" "$VAR_DIR/xdg"
chmod 700 "$VAR_DIR" "$VAR_DIR/xdg"
exec 9>"$VAR_DIR/session.lock"
flock -n 9 || { echo 'Chromium trial already running' >&2; exit 2; }
rm -f "$VAR_DIR/stop-reason"
if [ "$ENGINE" = pen_browser ]; then
    [ -x "$ROOT/pen_state" ] || { echo 'Missing native state writer' >&2; exit 2; }
    rm -f "$VAR_DIR/browser-exit.json"
    if [ "${CHROMIUM_CONTROLLED_RESTART:-0}" != 1 ]; then rm -f "$VAR_DIR/profile-mode"; fi
    if [ -f "$VAR_DIR/gpu-mode" ]; then
        [ ! -L "$VAR_DIR/gpu-mode" ] && [ "$(stat -c %a "$VAR_DIR/gpu-mode")" = 600 ] || exit 2
        case "$(cat "$VAR_DIR/gpu-mode")" in auto) GPU_MODE=auto ;; off) GPU_MODE=off ;; *) exit 2 ;; esac
    fi
fi
browser=
compositor=
watchdog=
screen_keeper=
paused_miniapp=
descriptor_inode=
descriptor_hash=
publish_status() {
    result="$1"
    [ "$ENGINE" = pen_browser ] && [ -x "$ROOT/pen_state" ] || return 0
    reason=crash
    case "$result" in 74|0) reason=user_shutdown ;; 72) reason=rotation_change ;; 143) reason=host_stop ;; 2|91|92|93) reason=start_failed ;; esac
    mode=native
    if [ -f "$VAR_DIR/display-mode" ]; then
        [ ! -L "$VAR_DIR/display-mode" ] && [ "$(stat -c %a "$VAR_DIR/display-mode")" = 600 ] || return 1
        case "$(cat "$VAR_DIR/display-mode")" in native|rotate90|rotate180|rotate270) mode=$(cat "$VAR_DIR/display-mode") ;; *) return 1 ;; esac
    fi
    "$ROOT/pen_state" "$VAR_DIR" browser-exit.json "{\"reason\":\"$reason\",\"code\":$result,\"browserMode\":\"$mode\"}"
}
stop_group() {
    pid="$1"
    [ -n "$pid" ] || return 0
    kill -TERM -"$pid" 2>/dev/null || true
    count=0
    while kill -0 -"$pid" 2>/dev/null && [ "$count" -lt 50 ]; do
        # Reap an exited group leader before judging whether descendants remain.
        state=$(awk '{print $3}' /proc/"$pid"/stat 2>/dev/null || true)
        case "$state" in Z|'') wait "$pid" 2>/dev/null || true ;; esac
        sleep 0.1
        count=$((count + 1))
    done
    if kill -0 -"$pid" 2>/dev/null; then
        kill -KILL -"$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
        sleep 0.2
    fi
    if kill -0 -"$pid" 2>/dev/null; then return 1; fi
    wait "$pid" 2>/dev/null || true
}
cleanup() {
    trap - EXIT INT TERM HUP
    unset LD_PRELOAD
    export LD_LIBRARY_PATH="$ROOT/lib"
    stop_group "$watchdog" || true
    busy=0
    stop_group "$browser" || busy=1
    stop_group "$compositor" || busy=1
    stop_group "$screen_keeper" || true
    if [ -n "$descriptor_inode" ] && [ -f /dev/video-dec0 ] && \
        [ "$(stat -c %i /dev/video-dec0)" = "$descriptor_inode" ] && \
        [ "$(sha256sum /dev/video-dec0 | awk '{print $1}')" = "$descriptor_hash" ]; then
        rm /dev/video-dec0
    fi
    [ "$busy" = 0 ] || echo 'Owned child group did not exit' >&2
    if [ -n "$paused_miniapp" ]; then
        for token in $paused_miniapp; do
            pid=${token%%:*}
            started=${token#*:}
            if [ "$(cat /proc/$pid/comm 2>/dev/null || true)" = miniapp ] && \
                [ "$(awk '{print $22}' /proc/$pid/stat 2>/dev/null || true)" = "$started" ]; then
                kill -CONT "$pid" 2>/dev/null || true
            fi
        done
    fi
    echo 'Chromium trial cleanup completed'
}
trap 'result=$?; cleanup; publish_status "$result"' EXIT
trap 'exit 143' INT TERM HUP
miniapps=$(pidof miniapp 2>/dev/null || true)
if [ "$OUTPUT_MODE" = exclusive ] && [ -n "$miniapps" ]; then
    [ "${CHROMIUM_PAUSE_MINIAPP:-0}" = 1 ] || {
        echo 'Exclusive DRM prototype requires CHROMIUM_PAUSE_MINIAPP=1 for this bounded test' >&2
        exit 2
    }
    for pid in $miniapps; do
        if [ "$(cat /proc/$pid/comm)" = miniapp ]; then
            state=$(awk '/^State:/{print $2}' /proc/$pid/status)
            [ "$state" != T ] || { echo 'MiniApp already paused by another owner' >&2; exit 2; }
            started=$(awk '{print $22}' /proc/$pid/stat)
            kill -STOP "$pid"
            paused_miniapp="$paused_miniapp $pid:$started"
        fi
    done
fi
parent=$$
parent_started=$(awk '{print $22}' /proc/$$/stat)
if command -v hal-screen >/dev/null 2>&1; then
    env -u LD_LIBRARY_PATH -u LD_PRELOAD hal-screen on >/dev/null 2>&1 || true
    env -u LD_LIBRARY_PATH -u LD_PRELOAD setsid sh "$ROOT/runtime/keep-screen.sh" \
      "$parent" "$parent_started" 9>&- &
    screen_keeper=$!
fi
setsid sh "$ROOT/runtime/watch-session.sh" "$TIME_LIMIT" "$parent" "$parent_started" \
  "$VAR_DIR/stop-reason" $paused_miniapp 9>&- &
watchdog=$!
export HOME="$VAR_DIR/home" XDG_CACHE_HOME="$VAR_DIR/cache" TMPDIR="$VAR_DIR/tmp"
export XDG_RUNTIME_DIR="$VAR_DIR/xdg" WAYLAND_DISPLAY=pen-chromium
export FONTCONFIG_FILE="$ROOT/fonts.conf" FONTCONFIG_PATH="$ROOT"
export XKB_CONFIG_ROOT="$ROOT/share/X11/xkb"
export SSL_CERT_FILE="$ROOT/etc/ssl/certs/ca-certificates.crt"
export LIBV4L2_PLUGIN_DIR="$ROOT/lib/libv4l/plugins"
export CHROMIUM_PANEL_WIDTH=${CHROMIUM_PANEL_WIDTH:-960}
export CHROMIUM_PANEL_HEIGHT=${CHROMIUM_PANEL_HEIGHT:-266}
export CHROMIUM_CONTENT_X=${CHROMIUM_CONTENT_X:-0}
export CHROMIUM_CONTENT_Y=${CHROMIUM_CONTENT_Y:-107}
export ALSA_PLUGIN_DIR=/usr/lib/alsa-lib
profile=cpu
renderer_status=cpu-unavailable
if [ "$GPU_MODE" = off ]; then renderer_status=cpu-off; fi
if [ "$GPU_MODE" != off ] && [ -c /dev/mali0 ]; then
    if LD_LIBRARY_PATH="$ROOT/gpu/mali/lib:$ROOT/lib" \
       LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so" \
       "$ROOT/libexec/pen-gpu-probe" /dev/dri/card0; then
        profile=gpu
        renderer_status=gpu
    else
        renderer_status=cpu-fallback
    fi
fi
if [ "$profile" = cpu ]; then
    [ "$GPU_MODE" != required ] || exit 91
fi
if [ "$MPP_MODE" != off ] && [ "$profile" = gpu ]; then
    if [ -e /dev/video-dec0 ]; then
        echo 'Refusing to replace an existing /dev/video-dec0' >&2
        exit 92
    else
        (set -C; umask 077; printf '%s\n' "$(cat "$ROOT/decoder.conf")" > /dev/video-dec0)
        descriptor_inode=$(stat -c %i /dev/video-dec0)
        descriptor_hash=$(sha256sum /dev/video-dec0 | awk '{print $1}')
    fi
fi
export WESTON_MODULE_MAP="drm-backend.so=$ROOT/modules/drm-backend.so;gl-renderer.so=$ROOT/modules/gl-renderer.so"
if [ "$OUTPUT_MODE" = cooperative ]; then
    export WESTON_MODULE_MAP="headless-backend.so=$ROOT/modules/pen-backend.so;gl-renderer.so=$ROOT/modules/gl-renderer.so"
    renderer=--use-pixman
    [ "$profile" != gpu ] || renderer=--use-gl
    set -- --backend=headless-backend.so --shell="$ROOT/modules/pen-shell.so" \
      "$renderer" --width="$CHROMIUM_SCANOUT_WIDTH" --height="$CHROMIUM_SCANOUT_HEIGHT" \
      --transform="$OUTPUT_TRANSFORM" --scale=1 --idle-time=0 --socket=pen-chromium \
      --no-config --log="$VAR_DIR/weston.log"
    if [ "$profile" = gpu ]; then
        LD_LIBRARY_PATH="$ROOT/gpu/mali/lib:$ROOT/lib" \
          LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so:$ROOT/gpu/mali/lib/libmali.so.1" \
          setsid "$ROOT/weston" "$@" 9>&- &
    else
        LD_LIBRARY_PATH="$ROOT/lib" setsid "$ROOT/weston" "$@" 9>&- &
    fi
elif [ "$profile" = gpu ]; then
    # GBM is loaded locally by Weston: vendor symbols must precede RTLD_NEXT.
    LD_LIBRARY_PATH="$ROOT/gpu/mali/lib:$ROOT/lib" \
      LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so:$ROOT/gpu/mali/lib/libmali.so.1" \
      setsid "$ROOT/weston" --backend=drm-backend.so --shell="$ROOT/modules/pen-shell.so" \
      --drm-device=card0 --current-mode --continue-without-input --tty=1 \
      --idle-time=0 --socket=pen-chromium --config="$ROOT/weston.ini" \
      --log="$VAR_DIR/weston.log" 9>&- &
else
    LD_LIBRARY_PATH="$ROOT/lib" setsid "$ROOT/weston" --backend=drm-backend.so \
      --shell="$ROOT/modules/pen-shell.so" --use-pixman --drm-device=card0 \
      --current-mode --continue-without-input --tty=1 --idle-time=0 \
      --socket=pen-chromium --config="$ROOT/weston.ini" --log="$VAR_DIR/weston.log" 9>&- &
fi
compositor=$!
ready=0
while [ "$ready" -lt 50 ] && [ ! -S "$XDG_RUNTIME_DIR/pen-chromium" ]; do
    kill -0 "$compositor" 2>/dev/null || exit 93
    sleep 0.1
    ready=$((ready + 1))
done
[ -S "$XDG_RUNTIME_DIR/pen-chromium" ] || exit 93
export LD_LIBRARY_PATH="$ROOT:$ROOT/lib"
unset LD_PRELOAD
set -- --pen-runtime --lang=zh-CN --no-sandbox --ozone-platform=wayland \
  --pen-memory-policy="$MEMORY_POLICY" --pen-compiler-profile="$COMPILER_PROFILE" \
  --pen-pressure-policy="$PRESSURE_POLICY" \
  --force-device-scale-factor=1 \
  --user-data-dir="$VAR_DIR/profile" --disable-dev-shm-usage \
  --num-raster-threads=2 --enable-logging=stderr --log-level=1 --alsa-output-device=default
if [ "$AUDIO_BUFFER_FRAMES" -gt 0 ]; then set -- "$@" --audio-buffer-size="$AUDIO_BUFFER_FRAMES"; fi
if [ "$ENGINE" = content_shell ]; then
    set -- "$@" --content-shell-host-window-size="${CHROMIUM_PANEL_WIDTH}x${CHROMIUM_PANEL_HEIGHT}" \
      --content-shell-hide-toolbar --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222
else
    set -- "$@" --pen-panel-width="$CHROMIUM_PANEL_WIDTH" --pen-panel-height="$CHROMIUM_PANEL_HEIGHT" \
      --pen-workdir="$VAR_DIR" --pen-renderer-status="$renderer_status" \
      --pen-browser-mode="${CHROMIUM_BROWSER_MODE:-native}" --pen-audio-mixer="$AUDIO_MIXER"
    if [ "${CHROMIUM_RESTART_KIND:-}" = gpu ]; then set -- "$@" --pen-resume-session; fi
    if [ -f "$VAR_DIR/profile-mode" ]; then
        [ ! -L "$VAR_DIR/profile-mode" ] && [ "$(stat -c %a "$VAR_DIR/profile-mode")" = 600 ] || exit 2
        case "$(cat "$VAR_DIR/profile-mode")" in guest) set -- "$@" --guest ;; persistent) ;; *) exit 2 ;; esac
    fi
    if [ "${CHROMIUM_PEN_DIAGNOSTICS:-0}" = 1 ]; then
        set -- "$@" --pen-diagnostics --remote-debugging-port=9222
        if [ -n "${CHROMIUM_TEST_HOME_URL:-}" ]; then
            case "$CHROMIUM_TEST_HOME_URL" in "file://$ROOT/fixture.html") ;; *) exit 2 ;; esac
            set -- "$@" --pen-test-home-url="$CHROMIUM_TEST_HOME_URL"
        fi
    fi
    if [ "${CHROMIUM_PEN_HIDE_TOOLBAR:-0}" = 1 ]; then set -- "$@" --pen-hide-toolbar; fi
fi
if [ -n "${CHROMIUM_TEST_HOST_ADDRESS:-}" ]; then
    case "$CHROMIUM_TEST_HOST_ADDRESS" in *[!0-9.]*|'') exit 2 ;; esac
    set -- "$@" --site-per-process "--host-resolver-rules=MAP pen-a.test $CHROMIUM_TEST_HOST_ADDRESS, MAP pen-b.test $CHROMIUM_TEST_HOST_ADDRESS"
fi
if [ "$profile" = gpu ]; then
    scope=$GPU_LIBRARY_SCOPE
    case "$scope" in
        global)
            export LD_LIBRARY_PATH="$ROOT:$ROOT/gpu/mali/lib:$ROOT/lib"
            export LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so"
            ;;
        scoped)
            [ -f "$ROOT/runtime/gpu-launcher.sh" ] || exit 2
            [ ! -e "$ROOT/libgbm.so.1" ] || {
                echo 'Scoped GPU rejects a GBM facade in executable RPATH' >&2
                exit 2
            }
            set -- "$@" "--gpu-launcher=/bin/sh $ROOT/runtime/gpu-launcher.sh"
            # This launcher is already explicitly no-sandbox development-only.
            # GPU must exec the wrapper instead of inheriting the zygote loader.
            set -- "$@" --disable-gpu-sandbox
            ;;
        *) echo 'Invalid CHROMIUM_PEN_GPU_LIBRARY_SCOPE' >&2; exit 2 ;;
    esac
    set -- "$@" --pen-gpu-library-scope="$scope"
    set -- "$@" --use-gl=angle --use-angle=gles --ignore-gpu-blocklist \
      --render-node-override=/dev/dri/card0 --disable-features=Vulkan \
      --enable-features=AcceleratedVideoDecoder
else
    set -- "$@" --disable-gpu
fi
if [ "$MPP_MODE" = off ]; then set -- "$@" --disable-accelerated-video-decode; fi
echo "Chromium trial: output=$OUTPUT_MODE profile=$profile mpp=$MPP_MODE panel=${CHROMIUM_PANEL_WIDTH}x${CHROMIUM_PANEL_HEIGHT} root=$ROOT var=$VAR_DIR audio_plugins=firmware"
if [ "$ENGINE" = pen_browser ] && [ "${CHROMIUM_CONTROLLED_RESTART:-0}" = 1 ]; then
    setsid "$ROOT/$ENGINE" "$@" 9>&- &
else
    setsid "$ROOT/$ENGINE" "$@" "$URL" 9>&- &
fi
browser=$!
code=0
wait "$browser" || code=$?
cleanup
if [ "$ENGINE" = pen_browser ]; then
    if [ "$code" = 73 ] || [ "$code" = 75 ]; then
        [ "$busy" = 0 ] || exit 93
        kind=profile
        [ "$code" != 73 ] || kind=gpu
        exec env CHROMIUM_CONTROLLED_RESTART=1 CHROMIUM_RESTART_KIND="$kind" sh "$ROOT/run.sh"
    fi
    publish_status "$code" || exit 2
fi
exit "$code"
