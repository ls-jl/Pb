#!/bin/sh
# Chromium prepends this wrapper only to the GPU process command.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -gt 1 ] || exit 2
case "$1" in "$ROOT/pen_browser"|"$ROOT/content_shell") ;; *) exit 2 ;; esac
gpu=0
for argument in "$@"; do
    case "$argument" in
        --type=gpu-process) gpu=$((gpu + 1)) ;;
        --type=*) exit 2 ;;
    esac
done
[ "$gpu" = 1 ] || exit 2
[ -f "$ROOT/gpu/mali/lib/libmali.so.1" ] || exit 2
export LD_LIBRARY_PATH="$ROOT:$ROOT/gpu/mali/lib:$ROOT/lib"
export LD_PRELOAD="$ROOT/gpu/mali/lib/libpen-mali-gbm-compat.so"
# Keep direct diagnostic invocation as strict as the native supervisor.
# Mali is loaded explicitly; never fall through to firmware Mesa/GLVND plugins.
export GBM_DRIVERS_PATH=/dev/null LIBGL_DRIVERS_PATH=/dev/null GBM_BACKENDS_PATH=/dev/null
export __EGL_VENDOR_LIBRARY_DIRS=/dev/null __EGL_VENDOR_LIBRARY_FILENAMES=
unset LD_AUDIT GBM_BACKEND GALLIUM_DRIVER MESA_LOADER_DRIVER_OVERRIDE LIBGL_ALWAYS_SOFTWARE GBM_ALWAYS_SOFTWARE
trace_marker="$ROOT/gbm-allocation-trace"
trace_library="$ROOT/libexec/libpen-gbm-allocation-trace.so"
if [ -e "$trace_marker" ] || [ -e "$trace_library" ] || [ -L "$trace_marker" ] || [ -L "$trace_library" ]; then
    [ -f "$trace_marker" ] && [ ! -L "$trace_marker" ] || exit 2
    [ -f "$trace_library" ] && [ ! -L "$trace_library" ] || exit 2
    [ "$(cat "$trace_marker")" = bounded-v1 ] || exit 2
    export LD_PRELOAD="$trace_library:$LD_PRELOAD"
fi
exec "$@"
