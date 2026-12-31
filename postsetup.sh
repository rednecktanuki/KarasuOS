#!/bin/bash
# Runs once during the build. $1 is the new system's root folder.
set -euo pipefail
root=${1:?root folder missing}
[ "$root" != / ] || { echo "refusing to change the running system" >&2; exit 1; }
grub=$root/etc/default/grub
if [ -f "$grub" ] && ! grep -q 'apparmor=1' "$grub"; then
	sed -i -E 's/^(GRUB_CMDLINE_LINUX_DEFAULT=")(.*)"/\1\2 apparmor=1 security=apparmor"/' "$grub"
	grep -q 'apparmor=1' "$grub" || { echo "could not switch AppArmor on in $grub" >&2; exit 1; }
fi
# The old Hyper-V display driver must also stay off while an installed system starts.
# /etc/modprobe.d is not part of the start files the installer makes, so it goes here as well.
if [ -f "$grub" ] && ! grep -q 'modprobe.blacklist=hyperv_fb' "$grub"; then
	sed -i -E 's/^(GRUB_CMDLINE_LINUX_DEFAULT=")(.*)"/\1\2 modprobe.blacklist=hyperv_fb"/' "$grub"
	grep -q 'modprobe.blacklist=hyperv_fb' "$grub" || { echo "could not switch hyperv_fb off in $grub" >&2; exit 1; }
fi
if [ -f "$grub" ] && ! grep -q KarasuOS "$grub"; then
	# An installed system waits 2 seconds, or shows its menu when Esc is pressed.
	# Recovery entries stay in the menu and always show their messages.
	sed -i -E -e 's/^(GRUB_CMDLINE_LINUX_DEFAULT=")(.*)"/\1\2 quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0"/' \
		-e 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=2/' -e 's/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="KarasuOS"/' "$grub"
	cat >> "$grub" <<-'G'
		GRUB_TIMEOUT_STYLE=hidden
		GRUB_THEME=/usr/share/grub/themes/karasuos/theme.txt
		GRUB_GFXPAYLOAD_LINUX=keep
	G
fi
# The start screen and the desktop share the first console, so keep its login
# prompt away while the start screen is in use. Ctrl+Alt+F2 always has one.
tty=$root/etc/sv/agetty-tty1/conf
if [ -f "$tty" ] && ! grep -q splash "$tty"; then
	cat >> "$tty" <<-'T'

		# KarasuOS: the desktop is on this screen. Log in on tty2 (Ctrl+Alt+F2).
		if grep -qw splash /proc/cmdline; then exec pause; fi
	T
fi
# The icon list was made before KarasuOS's icons arrived, so make it again
icons=$root/usr/share/icons/hicolor
if ! chroot "$root" gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null; then
	rm -f "$icons/icon-theme.cache"
fi
# No remote login service unless its owner turns it on
rm -f "$root/etc/runit/runsvdir/default/sshd"
# Sound starts with the desktop
mkdir -p "$root/etc/xdg/autostart" "$root/etc/pipewire/pipewire.conf.d" "$root/etc/alsa/conf.d"
ln -sf /usr/share/applications/pipewire.desktop "$root/etc/xdg/autostart/pipewire.desktop"
ln -sf /usr/share/examples/wireplumber/10-wireplumber.conf "$root/etc/pipewire/pipewire.conf.d/"
ln -sf /usr/share/examples/pipewire/20-pipewire-pulse.conf "$root/etc/pipewire/pipewire.conf.d/"
ln -sf /usr/share/alsa/alsa.conf.d/50-pipewire.conf "$root/etc/alsa/conf.d/"
ln -sf /usr/share/alsa/alsa.conf.d/99-pipewire-default.conf "$root/etc/alsa/conf.d/"
# Every computer makes its own ID on its first start (core-services/04-karasuos-id.sh).
# Without this, every copy of the image would have the same one.
rm -f "$root/etc/machine-id" "$root/var/lib/dbus/machine-id" "$root/var/lib/random-seed" "$root"/etc/ssh/ssh_host_*
# No password works for root until the installer asks for one
if [ -f "$root/etc/shadow" ]; then sed -i -E 's/^root:[^:]*:/root:!:/' "$root/etc/shadow"; fi
# What is inside, and a check that nothing private got in. A failed check stops the build.
here=$(cd "$(dirname "$0")" && pwd)
if [ -n "${KARASUOS_REPORT:-}" ]; then
	"$here/inventory.sh" "$root" "$KARASUOS_REPORT"
	mkdir -p "$root/usr/share/doc/karasuos"
	cp "$KARASUOS_REPORT/packages.tsv" "$root/usr/share/doc/karasuos/"
	"$here/audit.sh" "$root" | tee "$KARASUOS_REPORT/audit.txt"
fi
