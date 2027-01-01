#!/bin/bash
# The public release check and the installer's clean-up, tried on made-up systems. Needs root.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; r=$t/root
mkdir -p "$r"/{home,root,var/log,var/lib/dbus,usr/bin,etc/{ssh/sshd_config.d,NetworkManager/system-connections,runit/runsvdir/default,lightdm,default}}
cp -r "$here/overlay/." "$r/"; chown -R 0:0 "$r"; chmod -R go-w "$r"
printf 'root:x:0:0::/root:/bin/sh\n' > "$r/etc/passwd"; printf 'root:!:19000::::::\n' > "$r/etc/shadow"; chmod 600 "$r/etc/shadow"
"$here/release/audit.sh" "$r" > "$t/clean" || { cat "$t/clean"; echo "FAIL: a clean system did not pass"; exit 1; }
# every kind of leak must be caught
leak() { local want=$1; shift; "$@"; if "$here/release/audit.sh" "$r" > "$t/out"; then echo "FAIL: not caught: $want"; exit 1; fi; grep -q "FAIL  $want" "$t/out" || { cat "$t/out"; echo "FAIL: wrong reason: $want"; exit 1; }; }
f() { mkdir -p "$(dirname "$r/$1")"; printf '%s\n' "${2:-x}" > "$r/$1"; }
leak "no saved Wi-Fi" f etc/NetworkManager/system-connections/home.nmconnection; rm "$r"/etc/NetworkManager/system-connections/*
leak "no SSH keys" f etc/ssh/ssh_host_rsa_key; rm "$r"/etc/ssh/ssh_host*
leak "no shared machine ID" f etc/machine-id; rm "$r/etc/machine-id"
leak "no shell history" f root/.bash_history; rm "$r/root/.bash_history"
leak "no personal accounts" f etc/passwd "someone:x:1000:1000::/home/someone:/bin/sh"; f etc/passwd "root:x:0:0::/root:/bin/sh"
leak "no password is set" f etc/shadow 'root:$6$abc$def:1::::::'; f etc/shadow 'root:!:1::::::'; chmod 600 "$r/etc/shadow"
leak "remote login is off" f etc/runit/runsvdir/default/sshd; rm "$r/etc/runit/runsvdir/default/sshd"
leak "old name is gone" f etc/karasuos/x "Welcome to RavenOS"; rm "$r/etc/karasuos/x"
leak "ordinary users cannot" chmod 666 "$r/etc/issue"; chmod 644 "$r/etc/issue"
"$here/release/audit.sh" "$r" >/dev/null
# the installer's clean-up
sed -n 's/^+//p' "$here/boot/mklive.patch" | sed -n '/^karasuos_clean_target()/,/^}/p' > "$t/fn"; [ -s "$t/fn" ]; . "$t/fn"
printf '[Seat:*]\nautologin-user=karasuos\nautologin-user-timeout=0\nuser-session=xfce\nautologin-session=xfce\n' > "$r/etc/lightdm/lightdm.conf"
f etc/machine-id abc; f etc/ssh/sshd_config.d/00-live.conf; f etc/ssh/ssh_host_ed25519_key; f etc/default/live.conf USERNAME=karasuos; f var/log/messages "live boot"
karasuos_clean_target "$r"
! grep -q '^autologin' "$r/etc/lightdm/lightdm.conf" && grep -q '^user-session=xfce' "$r/etc/lightdm/lightdm.conf"
[ ! -e "$r/etc/machine-id" ] && [ ! -e "$r/etc/ssh/sshd_config.d/00-live.conf" ] && [ ! -e "$r/etc/ssh/ssh_host_ed25519_key" ] && [ ! -e "$r/etc/default/live.conf" ] && [ ! -s "$r/var/log/messages" ]
! grep -q 'password' "$r/etc/issue"
if karasuos_clean_target /; then echo "FAIL: would clean the running system"; exit 1; fi
# disk encryption: in the menu, nothing written before the last question, and the passphrase never in the settings file
sed -n 's/^+//p' "$here/boot/mklive.patch" > "$t/new"; grep -q '"Encrypt" "Whole disk' "$t/new"; [ "$(grep -c CRYPT_PASS "$t/new")" -ge 5 ]; ! grep 'CRYPT_PASS' "$t/new" | grep -qE 'set_option|>>|CONF_FILE|echo'
grep -q 'rd.luks.uuid=' "$t/new"; grep -B1 -A1 '^encrypt_disk$' <(sed 's/^ *//' "$t/new") >/dev/null
echo "release: finds ten kinds of leaks, installer removes live login, keys and IDs"
