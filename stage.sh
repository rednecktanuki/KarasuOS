# Puts all KarasuOS files into $stage. Used by build.sh for an image and by release/upgrade.sh for an upgrade.
# Needs: here, version, release (1 = public), stage, variant, and branding.conf
# Everything must belong to root, or an ordinary user could edit system files
cp -r --no-preserve=ownership "$here/overlay/." "$stage/"
chown -R root:root "$stage"
find "$stage" -type d -exec chmod 755 {} +
find "$stage" -type f -exec chmod 644 {} +
find "$stage" -name '*.pyc' -delete; find "$stage" -name __pycache__ -empty -delete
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
# The public key that checks upgrades. It is made by the owner of the project: see RELEASING.md
if [ -s "$here/release/release-signers" ]; then install -m644 "$here/release/release-signers" "$stage/usr/share/karasuos/release-signers"; fi
