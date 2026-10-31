#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# Bounded by the launching session identity, including PID reuse protection.
set -eu
[ "$#" = 2 ] || exit 2
parent=$1 birth=$2
case "$parent:$birth" in *[!0-9:]*|'') exit 2 ;; esac
command -v hal-screen >/dev/null 2>&1 || exit 0
alive() {
    record=$(awk '{print $3 " " $22}' /proc/$parent/stat 2>/dev/null || true)
    case "$record" in ''|Z\ *|X\ *) return 1 ;; esac
    [ "${record#* }" = "$birth" ]
}
while alive; do
    env -u LD_LIBRARY_PATH -u LD_PRELOAD hal-screen keep >/dev/null 2>&1 || true
    sleep 20
done
