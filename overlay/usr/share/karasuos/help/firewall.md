# Firewall and open ports
Nothing can connect in to this laptop unless you allow it. Outgoing
connections work normally.

  sudo nft list table inet karasuos          show the rules
  sudo ss -tulpn                            show what is listening

The rules are in /etc/karasuos/firewall.nft. After an edit, load them with:
  sudo nft -f /etc/karasuos/firewall.nft
