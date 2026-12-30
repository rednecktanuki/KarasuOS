# Security and privacy: what KarasuOS does and how to check it
  cat /sys/module/apparmor/parameters/enabled    Y means AppArmor is on
  sudo nft list table inet karasuos               the firewall rules
  sudo ss -tulpn                                 what is listening

KarasuOS blocks incoming connections, sends no telemetry, runs no remote login
service, and shows each Wi-Fi network a different hardware address.
Version 0.1 does not encrypt the disk yet, so a stolen laptop can be read.
