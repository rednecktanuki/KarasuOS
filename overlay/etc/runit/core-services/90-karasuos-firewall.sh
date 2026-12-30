# KarasuOS: load the firewall before any network service starts.
if [ -z "$VIRTUALIZATION" ] || [ "$VIRTUALIZATION" != lxc ]; then
	if nft -f /etc/karasuos/firewall.nft; then
		echo "=> KarasuOS firewall loaded"
	else
		echo "=> WARNING: KarasuOS firewall did NOT load"
	fi
fi
