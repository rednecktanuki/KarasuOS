#!/bin/bash
# Rehearses build.sh with stand-ins for Void's tools. Builds no real image. Needs root.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
cp -r "$here" "$t/src"; rm -f "$t/src/mklive.commit"; chown -R 1234:1234 "$t/src"; mkdir "$t/bin"
echo 'echo x86_64' > "$t/bin/xbps-uhelper"
echo 'exit 0' > "$t/bin/xbps-install"
# shellcheck disable=SC2016
echo 'for a; do :; done; [ "$a" != "${MISSING:-}" ] || exit 1; [ "$a" != nmap ] || [[ "$*" == *--repository=*/nonfree* ]]' > "$t/bin/xbps-query"
sed -i '1i #!/bin/bash' "$t"/bin/*; chmod +x "$t"/bin/*
m=$t/work/void-mklive; mkdir -p "$m"; git -C "$m" init -q
echo 'VERSION=@@MKLIVE_VERSION@@' > "$m/installer.sh"; echo void > "$m/menu"
printf -- "--- a/menu\n+++ b/menu\n@@ -1 +1 @@\n-void\n+karasu\n" > "$t/src/boot/mklive.patch"
cat > "$m/mklive.sh" <<'S'
#!/bin/bash
printf '%s\n' "$@" > args
while [ $# -gt 0 ]; do case $1 in -I) inc=$2;; -o) out=$2;; -x) [ -x "$2" ] || exit 9;; esac; shift; done
[ -z "$(find "$inc" ! -user root)" ] || { echo "FAIL: files not owned by root"; exit 9; }
[ -z "$(find "$inc" ! -type l -perm /022)" ] || { echo "FAIL: files others can edit"; exit 9; }
[ -x "$inc/usr/bin/karasu" ] && grep -q "KarasuOS" "$inc/usr/bin/void-installer" || exit 9
[ -L "$inc/etc/skel/.config/xfce4/panel/launcher-3/thunar.desktop" ] && [ -L "$inc/etc/localtime" ] || exit 9
[ -x "$inc/usr/bin/karasu-desktop" ] && [ "$(readlink "$inc/usr/share/icons/KarasuOS-Cursor/cursors/default")" = left_ptr ] || exit 9
[ -z "$(find "$inc/usr/share/icons" -xtype l)" ] || { echo "FAIL: broken cursor link"; exit 9; }
[ "$(cat menu)" = karasu ] && [ -s "$KARASUOS_GRUB/theme.txt" ] && [ -s "$inc/usr/share/grub/themes/karasuos/theme.txt" ] || { echo "FAIL: boot menu"; exit 9; }
grep -q '^ID=karasuos$' "$inc/usr/lib/os-release" && grep -q '^ID_LIKE=void$' "$inc/usr/lib/os-release" || { echo "FAIL: os-release"; exit 9; }
[ -x "$inc/usr/bin/karasu-browser" ] || exit 9; grep -q crush "$inc/usr/share/karasuos/personality.txt" && echo private >> "$PWD/voice" || echo public >> "$PWD/voice"
[ -s "$SPLASH_IMAGE" ] || { echo "FAIL: no boot background"; exit 9; }
echo image > "$out"
S
chmod +x "$m/mklive.sh"; git -C "$m" -c user.name=t -c user.email=t@t add . ; git -C "$m" -c user.name=t -c user.email=t@t commit -qm t
export PATH="$t/bin:$PATH" KARASUOS_WORK="$t/work"
if MISSING=firefox "$t/src/build.sh" --check >"$t/log" 2>&1; then echo "FAIL: missing package not noticed"; exit 1; fi
grep -q 'no package called: firefox' "$t/log"
"$t/src/build.sh" --check >/dev/null
"$t/src/build.sh" >"$t/log" 2>&1 || { cat "$t/log"; exit 1; }
"$t/src/build.sh" >"$t/log" 2>&1 || { cat "$t/log"; exit 1; }
(cd "$t/src" && sha256sum -c KarasuOS-*.sha256 >/dev/null)
[ -z "$(find "$t/work" -name 'stage.*')" ]
mkdir -p "$t/src/private"; echo "crush" > "$t/src/private/personality.txt"; echo timezone=Europe/Oslo > "$t/src/build.local"
"$t/src/build.sh" >"$t/log" 2>&1; "$t/src/build.sh" --release >"$t/log" 2>&1
[ "$(tail -n2 "$m/voice" | tr '\n' ' ')" = "private public " ] || { echo "FAIL: private files in a public build"; exit 1; }
[ -s "$t/src/KarasuOS-$(<"$here/VERSION")-Alpha-x86_64.iso" ] && [ -s "$t/src/KarasuOS-$(<"$here/VERSION")-Private-x86_64.iso" ] || { echo "FAIL: image names"; exit 1; }
if (cd "$t/src" && release/publish-check.sh KarasuOS-*-Private-x86_64.iso) >"$t/log"; then echo "FAIL: private edition passed"; exit 1; fi
grep -q 'must never be published' "$t/log"
if grep -q firefox "$m/args"; then echo "FAIL: Firefox in a public build"; exit 1; fi
grep -q 'NetworkManager' "$m/args"; grep -q 'ipw2200-firmware' "$m/args"
grep -q '/current/nonfree$' "$m/args"
grep -q 'modprobe.blacklist=hyperv_fb' "$m/args"
echo "build: finds missing packages, root owns system files, image and checksum made, repeat build works"
