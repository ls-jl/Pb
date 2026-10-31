#!/bin/sh
# Installed only on the owner's Y07 through S99_run_test_scripts.
set -eu

[ "$(uname -m)" = aarch64 ] || exit 1
[ "$(cat /etc/hostname)" = Y07-3562 ] || exit 1
[ "$(awk '/^Serial[[:space:]]*:/ {print $3}' /proc/cpuinfo)" = 55758b450e07fb41 ] || exit 1

umask 077
for marker in /tmp/.adb_auth_verified /tmp/.adbOn; do
  [ ! -L "$marker" ] || exit 1
  if [ -e "$marker" ] && [ ! -f "$marker" ]; then
    exit 1
  fi
  : > "$marker"
  chmod 600 "$marker"
done

# The stock USB service reads this temporary configuration on startup.
config=/tmp/.usb_config
[ ! -L "$config" ] || exit 1
temporary="$config.pen-boot.$$"
(set -C; printf 'usb_mtp_en\nusb_adb_en\n' > "$temporary")
mv -f "$temporary" "$config"
cat /proc/sys/kernel/random/boot_id > /tmp/pen-y07-adb-boot

# S99 may run before firmware has created its USB gadget. Never initialize a
# competing gadget, or retry indefinitely after a USB configuration failure.
attempt=0
while [ "$attempt" -lt 60 ]; do
  if pidof adbd >/dev/null; then
    exit 0
  fi
  gadget=/sys/kernel/config/usb_gadget/rockchip
  if [ -f "$gadget/UDC" ] && [ -d "$gadget/configs/b.1" ] &&
     [ -d "$gadget/functions/ffs.adb" ]; then
    exec /usr/bin/S98usbdevice restart > /tmp/pen-y07-adb-boot.log 2>&1
  fi
  sleep 1
  attempt=$((attempt + 1))
done
printf 'Firmware USB gadget did not become ready within 60 seconds.\n' > /tmp/pen-y07-adb-boot.log
exit 1
