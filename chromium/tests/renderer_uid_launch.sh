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
ulimit -c 0
umask 077
case "$PWD" in /userdisk/secondary/pb-isolate-*) ;; *) exit 3;; esac
test -f .owner
test "$(cat .owner)" = "${PWD##*-}"
r=$PWD
test "$(stat -c %u:%a .)" = 0:711
test "$(uname -m)" = aarch64
if pidof pen_browser; then exit 9; fi
awk -F: '$3>=58720 && $3<=58752 {exit 1}' /etc/passwd /etc/group
awk '/^(Uid|Gid|Groups):/ {n++;for(i=2;i<=NF;i++)if($i>=58720 && $i<=58752)bad=1}
END {exit (!n || bad)}' /proc/[0-9]*/status
test "$(awk '/MemAvailable:/{print $2}' /proc/meminfo)" -ge 350000
awk '$2 ~ /:(C0AD|C0AE)$/ && $4=="0A" {exit 4}' /proc/net/tcp
rm -f pool.log
mkdir work tmp
echo test >work/control
chown 58720:58720 work work/control tmp
for uid in 58721 58722 58723 58724 58725 58726 58727 58728; do
  mkdir "slot-$uid"
  echo test >"slot-$uid/control"
  chown "$uid:$uid" "slot-$uid" "slot-$uid/control"
done
chmod 755 bridge
chmod 700 fixture
setsid ./fixture </dev/null >http.log 2>&1 &
echo $! >http.pid
seed=
if [ "$1" = warm ]; then
  seed=--pb-renderer-seed
  prefix="--renderer-cmd-prefix=$r/bridge"
elif [ "$1" = split ]; then
  setsid ./bridge </dev/null >pool.log 2>&1 &
  echo $! >pool.pid
  i=0
  until grep -q 'uid-pool ready' pool.log; do i=$((i+1)); test "$i" -lt 40; sleep .1; done
  prefix="--renderer-cmd-prefix=$r/bridge"
elif [ "$1" = direct ]; then
  test -x /bin/env
  prefix=--renderer-cmd-prefix=/bin/env
else
  prefix=
fi
setsid env -i HOME="$r/work" PATH=/usr/bin:/bin:/usr/sbin:/sbin LD_LIBRARY_PATH="$r/runtime/lib" FONTCONFIG_FILE="$r/runtime/fonts.conf" FONTCONFIG_PATH="$r/runtime" TMPDIR="$r/tmp" XDG_RUNTIME_DIR="$r/tmp" "$r/runtime/pen_seed" $seed --pen-runtime --pen-process-uid=58720 --ozone-platform=headless --disable-gpu --no-sandbox --site-per-process --pen-diagnostics --remote-debugging-address=127.0.0.1 --remote-debugging-port=49326 --user-data-dir="$r/work/profile" --pen-workdir="$r/work" --pen-session="$2" --disable-dev-shm-usage --no-first-run $prefix about:blank </dev/null >browser.log 2>&1 &
echo $! >browser.pid
sleep .5
test "$(readlink /proc/$(cat browser.pid)/exe)" = "$r/runtime/pen_seed"
echo started
