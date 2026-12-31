#!/bin/bash
# Builds the KarasuOS image. Run on Void Linux (glibc), as root:  sudo ./build.sh
#   --check     only confirm that every package exists, then stop
#   --release   build for the public: ignores the private/ folder and build.local
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")" && pwd)
version=$(<"$here/VERSION")
. "$here/branding.conf"
check=0 release=0
for a; do case $a in --check) check=1 ;; --release) release=1 ;; *) echo "unknown option: $a" >&2; exit 1 ;; esac; done
timezone=UTC
variant=Private; if [ "$release" = 1 ]; then variant=Public; fi
# Your own settings, never published: timezone=Region/City, and private/personality.txt
if [ "$release" = 0 ] && [ -f "$here/build.local" ]; then . "$here/build.local"; fi
work=${KARASUOS_WORK:-/var/tmp/karasuos-build}
repo=${KARASUOS_REPO:-https://repo-default.voidlinux.org/current}
# Void keeps programs with special licenses, such as nmap, in a second folder
nonfree=$repo/nonfree
say() { printf '\n==> %s\n' "$*"; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run this with sudo"
command -v xbps-query >/dev/null || die "this must run on Void Linux"
[ "$(uname -m)" = x86_64 ] || die "this needs a 64-bit PC"
[ "$(xbps-uhelper arch)" = x86_64 ] || die "this needs the glibc version of Void, not musl"

mapfile -t pkgs < <(sed 's/#.*//' "$here"/packages/*.list | awk 'NF{print $1}' | sort -u)
if [ "$release" = 1 ]; then
	mapfile -t pkgs < <(printf '%s\n' "${pkgs[@]}" | grep -vxF -f <(sed 's/#.*//' "$here/packages/public-skip.txt" | awk 'NF{print $1}'))
fi
mapfile -t services < <(sed 's/#.*//' "$here/services.list" | awk 'NF{print $1}')

say "Checking ${#pkgs[@]} packages"
xbps-install -S >/dev/null || die "could not reach Void's servers"
missing=()
for p in "${pkgs[@]}"; do
	xbps-query --repository="$repo" -p pkgver "$p" >/dev/null 2>&1 ||
		xbps-query -R -p pkgver "$p" >/dev/null 2>&1 ||
		xbps-query -M --repository="$nonfree" -p pkgver "$p" >/dev/null 2>&1 || missing+=("$p")
done
[ ${#missing[@]} -eq 0 ] || die "Void has no package called: ${missing[*]}  (fix packages/*.list)"
echo "All packages found."
[ "$check" = 0 ] || exit 0

# Reuse the working folder from before the rename, so nothing downloads twice
if [ -d /var/tmp/ravenos-build ] && [ ! -e "$work" ]; then mv /var/tmp/ravenos-build "$work"; fi
mkdir -p "$work"
free=$(df --output=avail -BG "$work" | tail -n1 | tr -dc 0-9)
[ "$free" -ge 12 ] || die "needs 12 GB free in $work, found ${free} GB"
command -v git >/dev/null || xbps-install -y git

say "Getting Void's image builder"
if [ ! -d "$work/void-mklive/.git" ]; then
	git clone https://github.com/void-linux/void-mklive "$work/void-mklive"
fi
# mklive.commit pins the builder to the version that last worked
if [ -s "$here/mklive.commit" ]; then
	pin=$(<"$here/mklive.commit")
	git -C "$work/void-mklive" cat-file -e "$pin^{commit}" 2>/dev/null ||
		git -C "$work/void-mklive" fetch -q origin
	git -C "$work/void-mklive" checkout -qf "$pin"
fi
# KarasuOS's boot menu, and the live user
git -C "$work/void-mklive" checkout -qf .
git -C "$work/void-mklive" apply "$here/boot/mklive.patch" || die "the image builder changed, so boot/mklive.patch no longer fits"

say "Preparing KarasuOS files"
stage=$(mktemp -d "$work/stage.XXXXXX")
trap 'rm -rf "$stage"' EXIT
# Everything must belong to root, or an ordinary user could edit system files
cp -r --no-preserve=ownership "$here/overlay/." "$stage/"
chown -R root:root "$stage"
find "$stage" -type d -exec chmod 755 {} +
find "$stage" -type f -exec chmod 644 {} +
chmod 755 "$stage"/usr/bin/*
# The same boot menu look on an installed system
mkdir -p "$stage/usr/share/grub/themes"
cp -r --no-preserve=ownership "$here/boot/grub" "$stage/usr/share/grub/themes/karasuos"
# Taskbar shortcuts for each new user
for link in 3:thunar 4:xfce4-terminal 10:karasu; do
	dir=$stage/etc/skel/.config/xfce4/panel/launcher-${link%%:*}
	mkdir -p "$dir"
	ln -s "/usr/share/applications/${link#*:}.desktop" "$dir/"
done
# Other names that programs use for the same cursors
while read -r name target; do
	ln -s "$target" "$stage/usr/share/icons/KarasuOS-Cursor/cursors/$name"
done < "$here/boot/cursor-names.list"
# Clock for the live image. The installer asks for the time zone again.
ln -s "/usr/share/zoneinfo/${KARASUOS_TIMEZONE:-$timezone}" "$stage/etc/localtime"
echo "$version" > "$stage/etc/karasuos/version"
cp "$here/branding.conf" "$stage/etc/karasuos/branding.conf"
# What system this is. Void stays named as the base it is built from.
mkdir -p "$stage/usr/lib"
cat > "$stage/usr/lib/os-release" <<-R
	NAME="$BRAND_NAME"
	ID=$BRAND_ID
	ID_LIKE=void
	PRETTY_NAME="$BRAND_NAME $version ${BRAND_CHANNEL^} (based on Void Linux)"
	VERSION_ID=$version
	VERSION="$version ${BRAND_CHANNEL^}"
	VARIANT="$variant"
	VARIANT_ID=${variant,,}
	HOME_URL="$BRAND_URL"
	DOCUMENTATION_URL="${BRAND_URL}documentation/"
	BUG_REPORT_URL="$BRAND_BUGS"
	LOGO=$BRAND_ID
	ANSI_COLOR="0;38;2;95;88;189"
R
cat > "$stage/etc/lsb-release" <<-R
	DISTRIB_ID=$BRAND_NAME
	DISTRIB_RELEASE=$version
	DISTRIB_DESCRIPTION="$BRAND_NAME $version ${BRAND_CHANNEL^} (based on Void Linux)"
R
chmod 644 "$stage/usr/lib/os-release" "$stage/etc/lsb-release" "$stage/etc/karasuos/branding.conf"
# Package updates must not put Void's own identity file back
mkdir -p "$stage/etc/xbps.d"
echo 'noextract=/usr/lib/os-release' > "$stage/etc/xbps.d/10-karasuos.conf"
if [ "$release" = 0 ] && [ -s "$here/private/personality.txt" ]; then
	install -m644 "$here/private/personality.txt" "$stage/usr/share/karasuos/personality.txt"
	echo "Using your own personality for Karasu (private/personality.txt)."
fi
if [ "$release" = 1 ]; then install -m644 "$here/boot/karasu-browser.desktop" "$stage/usr/share/applications/"; fi
install -m755 "$here/postsetup.sh" "$work/postsetup.sh"
install -m755 "$here"/release/{audit,inventory}.sh "$work/"
installer=$work/void-mklive/installer.sh
[ -f "$installer" ] || die "the image builder no longer has installer.sh"
sed "s/@@MKLIVE_VERSION@@/$BRAND_NAME $version/" "$installer" > "$stage/usr/bin/void-installer"
chmod 755 "$stage/usr/bin/void-installer"

# A personal build says so in its name, so it can't be mistaken for the one to publish
kind=Private; if [ "$release" = 1 ]; then kind=${BRAND_CHANNEL^}; fi
out=$here/$BRAND_NAME-$version-$kind-x86_64.iso
rm -f "$out" "$out.sha256"
export KARASUOS_REPORT=$here/report; rm -rf "$KARASUOS_REPORT"; mkdir -p "$KARASUOS_REPORT"
[ "$release" = 0 ] || date -u +%F > "$KARASUOS_REPORT/release-build"
say "Building the image. This takes a while."
cd "$work/void-mklive"
export SPLASH_IMAGE="$here/boot/splash.png" KARASUOS_GRUB="$here/boot/grub"
# -g leaves out firmware for hardware the laptops do not have.
# The two ipw ones are for Wi-Fi cards from 2003 to 2005, under an Intel agreement of their own.
# hyperv_fb is an old driver that stops the desktop from starting in Hyper-V.
./mklive.sh -a x86_64 -r "$nonfree" -r "$repo" -T "KarasuOS $version" -o "$out" \
	-p "${pkgs[*]}" -S "${services[*]}" -I "$stage" -x "$work/postsetup.sh" \
	-g "linux-firmware-amd linux-firmware-nvidia linux-firmware-broadcom ipw2100-firmware ipw2200-firmware" \
	-C "apparmor=1 security=apparmor modprobe.blacklist=hyperv_fb"
[ -s "$out" ] || die "the builder finished but made no image"
git rev-parse HEAD > "$here/mklive.commit"
(cd "$here" && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
[ -z "${SUDO_USER:-}" ] || chown -R "$SUDO_USER" "$out" "$out.sha256" "$here/mklive.commit" "$KARASUOS_REPORT"
say "Done: $out ($(du -h "$out" | cut -f1))"
