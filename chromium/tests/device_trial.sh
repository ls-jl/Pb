#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -eu
umask 077
[ "$#" = 4 ] || exit 2
root=$1
workdir=$2
mode=$3
url=$4
case "$mode" in auto|off|required) ;; *) exit 2 ;; esac
mkdir -p "$workdir"
code=0
env CHROMIUM_DIAGNOSTIC_NO_SANDBOX=1 CHROMIUM_PAUSE_MINIAPP=1 \
    CHROMIUM_TEST_TIMEOUT=120 CHROMIUM_GPU_MODE="$mode" \
    CHROMIUM_VAR_DIR="$workdir" \
    sh "$root/run.sh" "$url" > "$workdir/trial.log" 2>&1 || code=$?
printf '%s\n' "$code" > "$workdir/trial-exit-code"
printf 'PEN_TRIAL_EXIT=%s\n' "$code"
exit "$code"
