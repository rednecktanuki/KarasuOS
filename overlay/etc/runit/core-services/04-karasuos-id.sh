# KarasuOS: every computer gets its own ID the first time it starts.
# The image is built without one, so copies of it never share an ID.
if [ ! -s /etc/machine-id ] && command -v dbus-uuidgen >/dev/null; then
	rm -f /etc/machine-id /var/lib/dbus/machine-id
	dbus-uuidgen --ensure=/etc/machine-id
	chmod 444 /etc/machine-id
	mkdir -p /var/lib/dbus
	ln -sf /etc/machine-id /var/lib/dbus/machine-id
fi
