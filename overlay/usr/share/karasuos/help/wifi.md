# Wi-Fi and network connection
Easiest: click the network icon in the taskbar.

In a terminal:
  nmtui                      menu for choosing a network
  nmcli device wifi list     show nearby networks
  nmcli device               show whether the Wi-Fi card is found

No Wi-Fi card listed? Look for firmware errors:
  sudo dmesg | grep -i rtw
Restart the network service:
  sudo sv restart NetworkManager
