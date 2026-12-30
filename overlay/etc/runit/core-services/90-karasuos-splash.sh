# If the desktop has not taken over the start screen after a minute, show the
# console so problems can be seen. It must be the same start screen, not the
# one that a shutdown puts up.
if grep -qw splash /proc/cmdline && splash=$(cat /run/plymouth/pid 2>/dev/null) && [ -n "$splash" ]; then
	(
		sleep 60
		[ "$(cat /run/plymouth/pid 2>/dev/null)" = "$splash" ] && kill -0 "$splash" && [ ! -e /run/karasuos-stopping ] && plymouth quit &&
			printf "\nThe desktop did not start. Press Ctrl+Alt+F2 to log in.\n" >/dev/tty1
	) </dev/null >/dev/null 2>&1 &
fi
