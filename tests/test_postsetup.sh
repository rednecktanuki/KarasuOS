#!/bin/bash
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); r=$(mktemp -d); trap 'rm -rf "$r"' EXIT
mkdir -p "$r/etc/default" "$r/etc/runit/runsvdir/default"
printf 'GRUB_TIMEOUT=5\nGRUB_DISTRIBUTOR="Void"\nGRUB_CMDLINE_LINUX_DEFAULT="loglevel=4"\n' > "$r/etc/default/grub"
mkdir -p "$r/etc/sv/agetty-tty1"; echo BAUD_RATE=38400 > "$r/etc/sv/agetty-tty1/conf"
mkdir -p "$r/usr/share/icons/hicolor"; touch "$r/usr/share/icons/hicolor/icon-theme.cache"
ln -s /etc/sv/sshd "$r/etc/runit/runsvdir/default/sshd"
"$here/postsetup.sh" "$r"; "$here/postsetup.sh" "$r"
grep -qx 'GRUB_CMDLINE_LINUX_DEFAULT="loglevel=4 apparmor=1 security=apparmor modprobe.blacklist=hyperv_fb quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0"' "$r/etc/default/grub"
[ "$(grep -c GRUB_THEME "$r/etc/default/grub")" = 1 ] && grep -qx GRUB_TIMEOUT=2 "$r/etc/default/grub"
[ "$(grep -c "exec pause" "$r/etc/sv/agetty-tty1/conf")" = 1 ]
[ ! -L "$r/etc/runit/runsvdir/default/sshd" ]
if "$here/postsetup.sh" / 2>/dev/null; then echo "FAIL: touched running system"; exit 1; fi
[ ! -e "$r/usr/share/icons/hicolor/icon-theme.cache" ]
echo "postsetup: AppArmor on once, stale icon list gone, SSH off, refuses the running system"
