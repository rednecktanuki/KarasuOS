# Security and privacy: what KarasuOS does and how to check it
  cat /sys/module/apparmor/parameters/enabled    Y means AppArmor is on
  sudo nft list table inet karasuos               the firewall rules
  sudo ss -tulpn                                 what is listening

KarasuOS blocks incoming connections, sends no telemetry, runs no remote login
service, and shows each Wi-Fi network a different hardware address.
If you chose Encrypt in the installer, a stolen laptop can not be read while it
is off. Without it, it can. It can only be chosen while installing.
