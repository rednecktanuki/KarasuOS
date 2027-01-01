#!/bin/bash
# Upgrades this computer to KarasuOS @@VERSION@@ without reinstalling:   sudo bash KarasuOS-...-upgrade.run
# Your files, settings, passwords and programs stay. What it replaces is saved first.
#   --check   show what would change, and change nothing
#   --undo    put back the version from before the last upgrade (also: sudo karasu-update --undo)
set -uo pipefail
umask 022
VERSION=@@VERSION@@ KIND=@@KIND@@ SHA=@@SHA@@
R=${KARASUOS_ROOT:-/}; R=${R%/}/; KEEP=${R:?}var/lib/karasuos/before      # R is / on a real computer. Tests use another folder.
say() { printf '\n==> %s\n' "$*"; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }
older() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | head -n1)" = "$1" ]; }
ask() { [ -n "${YES:-}" ] && return 0; local a; read -rp "$1 [Y/n] " a || return 1; case $a in [Nn]*) return 1 ;; esac; }
real() { [ "$R" = / ]; }
# Removes one file under etc or usr. Anything else, such as an empty name, a folder or a path with .. in it, is refused.
drop() {
	case ${1:?no name} in *..*|/*) return 1 ;; etc/?*|usr/?*) ;; *) return 1 ;; esac
	[ ! -d "${R:?}${1:?}" ] || [ -L "${R:?}${1:?}" ] || return 1
	rm -f -- "${R:?}${1:?}"
}

[ "$(id -u)" -eq 0 ] || die "start it with sudo:  sudo bash $(basename "$0")"
[ -s "${R}etc/karasuos/version" ] || die "this isn't KarasuOS. Nothing was changed."
if real && grep -q 'root=live:' /proc/cmdline; then die "this is the live system. Start the installed one first."; fi
now=$(<"${R}etc/karasuos/version")
mkdir -p "${R}run"; exec 9>"${R}run/karasuos-upgrade.lock" && flock -n 9 || die "an upgrade is already running"

restore() {     # $1: the folder with what was saved
	local f bad=0
	while IFS= read -r f; do drop "$f" || bad=1; done < "$1/added"
	tar -C "$R" -xpf "$1/files.tar" || bad=1
	return $bad
}
after() {     # things that are made from the files
	real || return 0
	gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null
	sysctl -q --system >/dev/null 2>&1
	if [ -s "$KEEP/boot" ]; then
		echo "Updating the start screen. This can take a minute."
		local k; k=$(xbps-query -l | awk '{print $2}' | sed -n 's/^\(linux[0-9][0-9.]*\)-.*/\1/p' | sort -V | tail -n1)
		[ -z "$k" ] || xbps-reconfigure -f "$k" >/dev/null 2>&1 || echo "The start files could not be made again. The old ones still work."
		update-grub >/dev/null 2>&1 || grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1
	fi
	return 0
}
if [ "${1:-}" = --undo ]; then
	[ -s "$KEEP/files.tar" ] || die "there is nothing to go back to"
	to=$(<"$KEEP/version")
	[ "$to" != "$now" ] || die "KarasuOS $to is already in place"
	echo "This puts KarasuOS $to back. Your own files and programs stay as they are now."
	ask "Go back to $to?" || { echo "Nothing was changed."; exit 0; }
	restore "$KEEP" || die "some files could not be put back. They are in $KEEP/files.tar"
	after; say "KarasuOS $to is back. Please restart the computer."; exit 0
fi

t=$(mktemp -d); trap 'rm -rf "${t:?}"' EXIT
tail -n +"$(( $(grep -a -n -m1 '^#--DATA--$' "$0" | cut -d: -f1) + 1 ))" "$0" > "$t/data"
[ "$(sha256sum < "$t/data" | cut -d' ' -f1)" = "$SHA" ] || die "this file is damaged or incomplete. Download or copy it again. Nothing was changed."
tar -C "$t" -xzf "$t/data" || die "this file can't be unpacked. Nothing was changed."
n=$t/files

older "$VERSION" "$now" && die "this computer already has KarasuOS $now, which is newer than $VERSION"
was=$(sed -n 's/^VARIANT="\(.*\)"/\1/p' "${R}usr/lib/os-release")
if [ "$KIND" = Public ] && { [ "$was" = Private ] || grep -qi 'small secret' "${R}usr/share/karasuos/personality.txt"; }; then die "this computer has your personal edition. Use the upgrade file that says Private, or her personality would be lost."; fi

# What changes. A file the owner edited is kept, and ours is put next to it.
: > "$t/put"; : > "$t/added"; : > "$t/side"; : > "$t/gone"; same=0
sum() { if [ -L "$1" ]; then echo link; else sha256sum < "$1" | cut -d' ' -f1; fi; }
while read -r hash f; do
	old=$R$f
	if [ ! -e "$old" ] && [ ! -L "$old" ]; then echo "$f" >> "$t/added"; continue; fi
	have=$(sum "$old")
	[ "$have" != "$hash" ] || { same=$((same + 1)); continue; }
	case $f in
		etc/karasuos/version|etc/karasuos/branding.conf|etc/lsb-release|etc/xbps.d/*|etc/skel/*) echo "$f" >> "$t/put" ;;
		etc/*) if grep -qxF "$have  $f" "$t/known"; then echo "$f" >> "$t/put"; else echo "$f" >> "$t/side"; fi ;;
		*) echo "$f" >> "$t/put" ;;
	esac
done < "$t/new"
(cd "$n" && find . -type l -printf '%P\n') | while IFS= read -r f; do
	if [ -L "$R$f" ]; then [ "$(readlink "$R$f")" = "$(readlink "$n/$f")" ] || echo "$f" >> "$t/put"; elif [ ! -e "$R$f" ]; then echo "$f" >> "$t/added"; fi
done
# Files that earlier versions had and this one doesn't, if nobody changed them
awk '{print $2}' "$t/known" | sort -u | while IFS= read -r f; do
	[ "$f" != etc/issue ] && [ ! -e "$n/$f" ] && [ -f "$R$f" ] && [ ! -L "$R$f" ] && grep -qxF "$(sum "$R$f")  $f" "$t/known" && echo "$f" >> "$t/gone"
done
# Programs this version needs that aren't here
: > "$t/need"
if real; then while read -r p; do xbps-query "$p" >/dev/null 2>&1 || echo "$p"; done < "$t/packages" > "$t/need"; fi
grubfix=0; [ ! -f "${R}etc/default/grub" ] || grep -q 'modprobe.blacklist=hyperv_fb' "${R}etc/default/grub" || grubfix=1

echo "KarasuOS $now will become $VERSION."
echo "  $(cat "$t/put" "$t/added" | wc -l) files to install, $same already up to date, $(wc -l < "$t/gone") old ones to remove"
[ ! -s "$t/need" ] || echo "  programs to add from Void Linux: $(paste -sd' ' "$t/need")"
if [ -s "$t/side" ]; then echo "  You changed these, so yours stay. The new ones get .karasuos-new at the end:"; sed 's|^|    /|' "$t/side"; fi
echo "  Your home folder, accounts, passwords and network settings are not touched."
[ "${1:-}" != --check ] || { echo "This was only a look. Nothing was changed."; exit 0; }
if [ ! -s "$t/put" ] && [ ! -s "$t/added" ] && [ ! -s "$t/gone" ] && [ ! -s "$t/need" ] && [ "$grubfix" = 0 ]; then echo "Everything is already in place."; exit 0; fi
free=$(df -Pk "$R" | awk 'NR==2{print $4}'); [ "$free" -ge 300000 ] || die "this needs 300 MB of free space. Nothing was changed."
for b in "$R"sys/class/power_supply/BAT*; do
	[ -r "$b/capacity" ] && [ "$(<"$b/capacity")" -lt 20 ] && [ "$(cat "$b/status")" = Discharging ] && die "the battery is low. Plug in the charger and start again. Nothing was changed."
done
ask "Go on?" || { echo "Nothing was changed."; exit 0; }

if [ -s "$t/need" ]; then
	say "Adding programs"
	xbps-install -Sy $(<"$t/need") || die "the programs could not be added. Is the network on? KarasuOS itself was not changed, so you can try again."
fi

say "Saving the files that will be replaced"
new=$t/before; mkdir -m700 "$new"
cat "$t/put" "$t/gone" > "$t/save"; [ "$grubfix" = 0 ] || echo etc/default/grub >> "$t/save"
tar -C "$R" -cpf "$new/files.tar" -T "$t/save" && tar -tf "$new/files.tar" >/dev/null || die "the old files could not be saved. Nothing was changed."
cp "$t/added" "$new/added"; echo "$now" > "$new/version"; sed '/^#--DATA--$/,$d' "$0" > "$new/undo.sh"
grep -hE '^(usr/share/plymouth/|etc/plymouth/|etc/dracut|usr/share/grub/|etc/modprobe)' "$t/put" "$t/added" "$t/gone" > "$new/boot"
[ "$grubfix" = 0 ] || echo etc/default/grub >> "$new/boot"
if [ "$now" = "$VERSION" ] && [ -s "$KEEP/version" ] && [ "$(<"$KEEP/version")" != "$now" ]; then
	# A repaired copy of the same version. Going back must still lead to the version before, so only add what wasn't saved yet.
	tar -tf "$KEEP/files.tar" > "$t/had" && grep -vxF -f "$t/had" "$t/save" | grep -vxF -f "$KEEP/added" > "$t/more"
	cp "$KEEP/files.tar" "$t/merged.tar" && { [ ! -s "$t/more" ] || tar -C "$R" -rpf "$t/merged.tar" -T "$t/more"; } || die "the old files could not be saved. Nothing was changed."
	grep -vxF -f "$t/had" "$t/added" > "$t/fresh"; cat "$KEEP/added" "$t/fresh" | sort -u > "$t/merged.added"
	cp "$t/merged.tar" "$KEEP/files.tar" && cp "$t/merged.added" "$KEEP/added" && cat "$new/boot" >> "$KEEP/boot" && cp "$new/undo.sh" "$KEEP/" && [ "$(sum "$t/merged.tar")" = "$(sum "$KEEP/files.tar")" ] || die "the old files could not be saved. Nothing was changed."
else
mkdir -p "$KEEP" && chmod 700 "$KEEP" && cp "$new"/* "$KEEP/" && [ "$(sum "$new/files.tar")" = "$(sum "$KEEP/files.tar")" ] || die "the old files could not be saved. Nothing was changed."
fi
sync

back() { trap - INT TERM HUP; echo "Something went wrong, so the old files go back." >&2; restore "$new"; die "$1. KarasuOS $now is still in place."; }
trap 'back "it was interrupted"' INT TERM HUP
say "Installing KarasuOS $VERSION"
put() {       # $1 from, $2 to: in one step, so a power cut never leaves half a file
	mkdir -p "$(dirname "$2")" && cp -P --preserve=mode "$1" "$2.karasuos-tmp" && chown -h 0:0 "$2.karasuos-tmp" && mv -Tf "$2.karasuos-tmp" "$2"
}
cat "$t/put" "$t/added" > "$t/all" || back "the list of files was lost"
while IFS= read -r f; do [ "$f" = etc/karasuos/version ] && continue; put "$n/$f" "$R$f" || back "/$f could not be written"; done < "$t/all"
while IFS= read -r f; do put "$n/$f" "$R$f.karasuos-new" || true; done < "$t/side"
while IFS= read -r f; do drop "$f" || true; done < "$t/gone"
if [ "$grubfix" = 1 ]; then sed -i -E 's/^(GRUB_CMDLINE_LINUX_DEFAULT=")(.*)"/\1\2 modprobe.blacklist=hyperv_fb"/' "${R}etc/default/grub"; fi

say "Checking"
bad=0
while read -r hash f; do grep -qxF "$f" "$t/side" || [ "$f" = etc/karasuos/version ] || [ "$(sum "$R$f")" = "$hash" ] || { echo "  wrong: /$f"; bad=1; }; done < "$t/new"
[ "$bad" = 0 ] || back "the check found a file that isn't right"
put "$n/etc/karasuos/version" "${R}etc/karasuos/version" || back "the version could not be written"
trap - INT TERM HUP; sync
after
say "Done. This is KarasuOS $VERSION now. Please restart the computer."
echo "If something is wrong, go back with:  sudo karasu-update --undo"
exit 0
#--DATA--
