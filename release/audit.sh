#!/bin/bash
# Looks for anything that must not be in a public image:  audit.sh ROOT
# Prints one line per check. Ends with an error if any check fails.
set -uo pipefail
root=${1:?}; bad=0
[ -d "$root/usr" ] || { echo "not a system folder: $root"; exit 2; }
ok() { echo "ok    $1"; }; no() { echo "FAIL  $1"; shift; printf '        %s\n' "$@"; bad=1; }
check() { local what=$1; shift; mapfile -t hit < <("$@" 2>/dev/null | head -20); if [ ${#hit[@]} -eq 0 ]; then ok "$what"; else no "$what" "${hit[@]}"; fi; }
own() { find "$root"/usr/share/{karasuos,backgrounds/karasuos,themes/KarasuOS,plymouth/themes/karasuos,grub/themes/karasuos,icons/KarasuOS-Cursor,applications} "$root"/usr/bin/karasu* "$root"/etc/{karasuos,issue,skel,lightdm,runit,NetworkManager,plymouth,xdg/autostart} -type f 2>/dev/null; }
check "no personal accounts" awk -F: '$3>=1000 && $3<60000 {print $1}' "$root/etc/passwd"
check "home folders are empty" find "$root/home" -mindepth 1
check "no password is set for any account" awk -F: '$2 ~ /^\$/ {print $1}' "$root/etc/shadow"
check "no account opens without a password" awk -F: '$2 == "" {print $1}' "$root/etc/shadow"
check "no SSH keys" find "$root/etc/ssh" "$root/root" "$root/home" "$root/etc/skel" -name 'ssh_host_*' -o -name 'id_*' -o -name authorized_keys -o -name known_hosts
check "no private keys or certificates" grep -rlE -- '-----BEGIN ([A-Z]+ )*PRIVATE KEY-----' "$root/etc" "$root/root" "$root/usr/share/karasuos"
check "no shared machine ID" find "$root/etc/machine-id" "$root/var/lib/dbus/machine-id" "$root/var/lib/random-seed" -size +0
check "no saved Wi-Fi or network logins" find "$root/etc/NetworkManager/system-connections" "$root/var/lib/NetworkManager" "$root/var/lib/iwd" -type f
check "no shell history, browser data or tokens" find "$root/root" "$root/etc/skel" \( -name '*_history' -o -name .mozilla -o -name .netrc -o -name .git-credentials -o -name .gitconfig -o -name .gnupg -o -name .aws -o -name .config/gh \)
check "no access tokens in project files" bash -c 'xargs -d "\n" grep -lE "gh[pousr]_[A-Za-z0-9]{30,}|github_pat_|AKIA[0-9A-Z]{16}|xox[abp]-|sk-[A-Za-z0-9]{32,}"' < <(own)
check "no email addresses in project files" bash -c 'xargs -d "\n" grep -IhoE "[A-Za-z0-9._+-]+@[A-Za-z0-9-]+\.(com|net|org|edu|mil|gov|me|io)"' < <(own)
check "no home network addresses in project files" bash -c 'xargs -d "\n" grep -IhoE "\b172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+\b"' < <(own)
check "remote login is off" find "$root/etc/runit/runsvdir" -name 'sshd*' -o -name 'telnet*' -o -name 'xrdp*' -o -name 'vnc*'
check "ordinary users cannot change system files" find "$root/etc" "$root/usr" -xdev ! -type l -perm -0002 ! -perm -1000
check "project files belong to root" bash -c 'xargs -d "\n" -I{} find {} ! -user root' < <(own)
check "sensitive files are private" find "$root/etc/shadow" "$root/etc/gshadow" -perm /037
check "no log text left from the build" find "$root/var/log" -type f -size +0 ! -name '*.gz' -path '*karasuos*'
check "old name is gone" bash -c 'xargs -d "\n" grep -IliE "raven ?os" | grep -v "/python/conf.py$"' < <(own)
check "old name is gone from file names" find "$root/usr" "$root/etc" -iname '*ravenos*'
[ $bad = 0 ] && echo "All checks passed." || { echo "Do not publish this image until the failed checks are fixed."; exit 1; }
