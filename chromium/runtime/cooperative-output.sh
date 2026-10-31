#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# Sourced before GPU init or any MiniApp/process mutation.
validate_cooperative_output() {
    [ "$ENGINE" = pen_browser ] || { echo 'Cooperative output requires Pen Browser' >&2; return 2; }
    [ "${CHROMIUM_PLATFORM_BRINGUP:-0}" = 1 ] || {
        echo 'Cooperative output is render-only bring-up, not accepted input/UI integration' >&2; return 2;
    }
    [ "${CHROMIUM_PAUSE_MINIAPP:-0}" = 0 ] || {
        echo 'Cooperative output must not pause MiniApp' >&2; return 2;
    }
    [ -f "$ROOT/modules/pen-backend.so" ] || { echo 'Cooperative backend not packaged' >&2; return 2; }
    for value in "${CHROMIUM_PANEL_WIDTH:-}" "${CHROMIUM_PANEL_HEIGHT:-}"; do
        case "$value" in ''|*[!0-9]*) echo 'Explicit panel geometry required' >&2; return 2 ;; esac
        [ "${#value}" -le 4 ] && [ "$value" -ge 64 ] && [ "$value" -le 4096 ] || return 2
    done
    case "${CHROMIUM_PANEL_ROTATION:-}" in
        0) OUTPUT_TRANSFORM=normal ;;
        # Wayland describes the transform from scanout to logical coordinates.
        # Invert it to implement display-resolver's logical-to-DRM rotation.
        90) OUTPUT_TRANSFORM=rotate-270 ;;
        180) OUTPUT_TRANSFORM=rotate-180 ;;
        270) OUTPUT_TRANSFORM=rotate-90 ;;
        *) echo 'Explicit display-resolver rotation required' >&2; return 2 ;;
    esac
    CHROMIUM_SCANOUT_WIDTH=$CHROMIUM_PANEL_WIDTH
    CHROMIUM_SCANOUT_HEIGHT=$CHROMIUM_PANEL_HEIGHT
    case "$CHROMIUM_PANEL_ROTATION" in
        90|270) CHROMIUM_SCANOUT_WIDTH=$CHROMIUM_PANEL_HEIGHT; CHROMIUM_SCANOUT_HEIGHT=$CHROMIUM_PANEL_WIDTH ;;
    esac
    for value in "${CHROMIUM_SCANOUT_X:-}" "${CHROMIUM_SCANOUT_Y:-}"; do
        case "$value" in ''|*[!0-9]*) echo 'Explicit calibrated scanout origin required' >&2; return 2 ;; esac
        [ "${#value}" -le 4 ] && [ "$value" -le 4096 ] || return 2
    done
    case "${CHROMIUM_DRM_DEVICE:-}" in
        /dev/dri/card*) suffix=${CHROMIUM_DRM_DEVICE#/dev/dri/card}
            case "$suffix" in ''|*[!0-9]*) return 2 ;; esac ;;
        *) echo 'Explicit DRM card required' >&2; return 2 ;;
    esac
    # Position is a KMS destination origin, not a logical Wayland surface offset.
    CHROMIUM_CONTENT_X=0
    CHROMIUM_CONTENT_Y=0
    export CHROMIUM_PANEL_WIDTH CHROMIUM_PANEL_HEIGHT CHROMIUM_PANEL_ROTATION
    export CHROMIUM_SCANOUT_WIDTH CHROMIUM_SCANOUT_HEIGHT CHROMIUM_SCANOUT_X CHROMIUM_SCANOUT_Y
    export CHROMIUM_DRM_DEVICE CHROMIUM_CONTENT_X CHROMIUM_CONTENT_Y
}
