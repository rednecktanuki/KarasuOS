#!/bin/bash
# Makes one file that upgrades an installed KarasuOS and keeps everything that belongs to its owner.
#   sudo release/upgrade.sh             for your own laptops: KarasuOS-<version>-Private-upgrade.run
#   sudo release/upgrade.sh --release   for everyone:         KarasuOS-<version>-Alpha-upgrade.run
# It needs no Void Linux and no network. What the file does is in release/upgrade-run.sh.
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")/.." && pwd); version=$(<"$here/VERSION"); . "$here/branding.conf"
release=0 variant=Private kind=Private
case ${1:-} in --release) release=1 variant=Public kind=${BRAND_CHANNEL^} ;; "") ;; *) echo "unknown option: $1" >&2; exit 1 ;; esac
[ "$(id -u)" -eq 0 ] || { echo "run this with sudo" >&2; exit 1; }
t=$(mktemp -d); trap 'rm -rf "${t:?}"' EXIT; stage=$t/files; mkdir "$stage"
. "$here/stage.sh"
# The installer writes its own sign-in text, and only the live image should show the live password
mv "$stage/etc/issue" "$t/issue-left-out"
list() { sed 's/#.*//' "$here"/packages/*.list | awk 'NF{print $1}' | sort -u; }
if [ "$release" = 1 ]; then list | grep -vxF -f <(sed 's/#.*//' "$here/packages/public-skip.txt" | awk 'NF{print $1}'); else list; fi > "$t/packages"
cp "$here/services.list" "$t/services"; cp "$here/release/known.sha256" "$t/known"; echo "$version" > "$t/version"; echo "$variant" > "$t/variant"
(cd "$stage" && find . -type f -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum) > "$t/new"
if [ "$release" = 1 ] && grep -qi 'small secret' "$stage/usr/share/karasuos/personality.txt"; then echo "private text in a public upgrade" >&2; exit 1; fi
out=$here/$BRAND_NAME-$version-$kind-upgrade.run
tar -C "$t" --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -czf "$t/data" files packages services known version variant new
sed "s/@@SHA@@/$(sha256sum < "$t/data" | cut -d' ' -f1)/; s/@@VERSION@@/$version/; s/@@KIND@@/$variant/" "$here/release/upgrade-run.sh" > "$out"
cat "$t/data" >> "$out"; chmod 755 "$out"
(cd "$here" && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
[ -z "${SUDO_USER:-}" ] || chown "$SUDO_USER" "$out" "$out.sha256"
echo "Made $(basename "$out") ($(du -h "$out" | cut -f1))"
