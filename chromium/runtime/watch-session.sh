#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
set -eu
limit=$1
parent=$2
parent_started=$3
reason_file=$4
shift 4
ticks=0
while [ "$(awk '{print $22}' /proc/$parent/stat 2>/dev/null || true)" = "$parent_started" ]; do
    reason=
    for token do
        pid=${token%%:*}
        started=${token#*:}
        if [ "$(cat /proc/$pid/comm 2>/dev/null || true)" != miniapp ] || \
           [ "$(awk '{print $22}' /proc/$pid/stat 2>/dev/null || true)" != "$started" ]; then
            reason=host_changed
            break
        fi
    done
    if [ "$ticks" -ge "$limit" ]; then reason=timeout; fi
    if [ -n "$reason" ]; then
        printf '%s\n' "$reason" > "$reason_file"
        if [ "$(awk '{print $22}' /proc/$parent/stat 2>/dev/null || true)" = "$parent_started" ]; then
            kill -TERM "$parent"
        fi
        exit 0
    fi
    sleep 1
    ticks=$((ticks + 1))
done
