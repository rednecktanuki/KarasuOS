#!/bin/bash
# Upgrades a made-up installed system and goes back again. Needs root.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "${t:?}"' EXIT; r=$t/root; mkdir "$t/src" "$r"
fail() { echo "FAIL: $*"; cat "$t/log" 2>/dev/null; exit 1; }
cp -r "$here"/{overlay,boot,packages,release,branding.conf,stage.sh,services.list,VERSION} "$t/src/"
# the installed system: an older version with one old file, one changed by its owner, and one that is gone by now
(here=$t/src version=0.0.1 release=0 variant=Private stage=$r; . "$here/branding.conf"; . "$here/stage.sh")
mkdir -p "$r"/{home/me,etc/default,run}; echo mine > "$r/home/me/notes"; echo 'KarasuOS' > "$r/etc/issue"; echo 'GRUB_CMDLINE_LINUX_DEFAULT="quiet"' > "$r/etc/default/grub"
echo "old tool" > "$r/usr/bin/karasu"; echo gone > "$r/usr/share/karasuos/old.txt"; echo "my own rules" > "$r/etc/karasuos/firewall.nft"; echo "older defaults" > "$r/etc/sysctl.d/90-karasuos.conf"; mv "$r/usr/bin/karasu-run" "$t/not-there-yet"
(cd "$r"; sha256sum usr/share/karasuos/old.txt etc/sysctl.d/90-karasuos.conf) >> "$t/src/release/known.sha256"
cp -a "$r" "$t/before"
# Void's base system has gzip, but not xz. Neither making nor using the file may need it.
mkdir "$t/bin"; for x in xz cmp; do printf '#!/bin/sh\necho "$0 is not there" >&2; exit 127\n' > "$t/bin/$x"; chmod 755 "$t/bin/$x"; done
( PATH=$t/bin:$PATH; "$t/src/release/upgrade.sh" ) >"$t/log" 2>&1 || fail "making the file"
run=$(echo "$t"/src/*-Private-upgrade.run); export KARASUOS_ROOT=$r
bash "$run" --check >"$t/log" 2>&1 || fail check; grep -q firewall.nft "$t/log" || fail "a changed file isn't named"; [ "$(<"$r/etc/karasuos/version")" = 0.0.1 ] || fail "--check changed something"
echo n | bash "$run" >"$t/log" 2>&1; [ "$(<"$r/etc/karasuos/version")" = 0.0.1 ] || fail "no was ignored"
echo y | PATH=$t/bin:$PATH bash "$run" >"$t/log" 2>&1 || fail upgrade
v=$(<"$here/VERSION"); [ "$(<"$r/etc/karasuos/version")" = "$v" ] || fail version
cmp -s "$r/usr/bin/karasu" "$here/overlay/usr/bin/karasu" && cmp -s "$r/etc/sysctl.d/90-karasuos.conf" "$here/overlay/etc/sysctl.d/90-karasuos.conf" && [ -x "$r/usr/bin/karasu-run" ] || fail "new files"
[ "$(<"$r/home/me/notes")" = mine ] && [ "$(<"$r/etc/karasuos/firewall.nft")" = "my own rules" ] && [ -s "$r/etc/karasuos/firewall.nft.karasuos-new" ] && [ "$(<"$r/etc/issue")" = KarasuOS ] || fail "the owner's files"
[ ! -e "$r/usr/share/karasuos/old.txt" ] || fail "an old file stayed"; grep -q hyperv_fb "$r/etc/default/grub" || fail grub
echo y | bash "$run" >"$t/log" 2>&1; grep -q "already in place" "$t/log" || fail "twice"
# a repaired copy of the same version goes on top, and undo still leads to the version before
echo "# fixed" >> "$t/src/overlay/usr/bin/karasu"; echo "# fixed" >> "$t/src/overlay/usr/bin/karasu-run"; "$t/src/release/upgrade.sh" >"$t/log" 2>&1 || fail "second file"
echo y | bash "$run" >"$t/log" 2>&1 || fail repair; tail -n1 "$r/usr/bin/karasu" | grep -q fixed || fail "the repair isn't there"; [ "$(<"$r/var/lib/karasuos/before/version")" = 0.0.1 ] || fail "the way back was lost"
echo y | bash "$r/var/lib/karasuos/before/undo.sh" --undo >"$t/log" 2>&1 || fail undo
for f in etc/karasuos/version usr/bin/karasu usr/share/karasuos/old.txt etc/default/grub etc/sysctl.d/90-karasuos.conf usr/lib/os-release; do cmp -s "$r/$f" "$t/before/$f" || fail "undo: $f"; done; [ ! -e "$r/usr/bin/karasu-run" ] || fail "undo left a new file"
# refuses what it should
head -c 3000000 "$run" > "$t/part.run"; if echo y | bash "$t/part.run" >"$t/log" 2>&1; then fail "a damaged file was used"; fi; grep -q damaged "$t/log" || fail damaged
echo 99.0 > "$r/etc/karasuos/version"; if echo y | bash "$run" >"$t/log" 2>&1; then fail "went back in time"; fi
echo 0.0.1 > "$r/etc/karasuos/version"; "$t/src/release/upgrade.sh" --release >"$t/log" 2>&1; if echo y | bash "$t"/src/*-Alpha-upgrade.run >"$t/log" 2>&1; then fail "public over private"; fi
echo "upgrade: keeps the owner's files, can be undone, refuses damaged, older and wrong editions"
