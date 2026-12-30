# Shows the KarasuOS screen while services stop. The desktop has to let go of
# the display first. plymouthd stays in this session, so 70-pkill.sh spares it.
if [ -z "$IS_CONTAINER" ] && grep -qw splash /proc/cmdline && [ -e /dev/dri/card0 -o -e /dev/dri/card1 ] && command -v plymouthd >/dev/null; then
	: >/run/karasuos-stopping
	# Empty the console and tint it blue, so no old text flashes past
	printf '\033]P00b1638\033[0m\033[2J\033[H\033[?25l' >/dev/tty1 2>/dev/null
	sv -w 5 force-stop lightdm >/dev/null 2>&1
	mkdir -p /run/plymouth
	plymouthd --no-daemon --mode=shutdown --pid-file=/run/plymouth/pid </dev/null >/dev/null 2>&1 &
	for _ in 1 2 3 4 5 6 7 8 9 10; do
		plymouth --ping 2>/dev/null && break
		sleep 0.1
	done
	plymouth show-splash >/dev/null 2>&1
fi
