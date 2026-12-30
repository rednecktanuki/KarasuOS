# Lesson 6: Look at Wi-Fi like a defender (aircrack-ng suite)
Only use this on your own machines, coursework, or systems you have written permission to test.

First, what your card already sees:
  nmcli -f SSID,BSSID,CHAN,SIGNAL,SECURITY device wifi list

Check your own network's SECURITY column:
  WPA3        good
  WPA2        fine with a long random password
  WPA or WEP  replace it today

Can your card listen to raw Wi-Fi ("monitor mode")?
  sudo airmon-ng                 list Wi-Fi cards and drivers
  iw list | grep -A 10 "interface modes"
The built-in Realtek cards may not. A supported USB adapter usually can.

Defender's view: turn off WPS, use WPA3 or WPA2 with 16 or more random
characters, and keep guests on a guest network.
