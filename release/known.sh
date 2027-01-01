#!/bin/bash
# Writes release/known.sha256: every KarasuOS file of every earlier version. An upgrade uses it to tell
# a file nobody touched from one the owner changed. Run it after tagging a release:  release/known.sh
set -euo pipefail
cd "$(dirname "$0")/.."; t=$(mktemp -d); trap 'rm -rf "${t:?}"' EXIT
git tag -l 'v0.[4-9].*' 'v[1-9]*' | sort -V | while read -r tag; do
	x=$t/$tag; mkdir "$x"; git archive "$tag" overlay boot/grub | tar x -C "$x"
	mkdir -p "$x/overlay/usr/share/grub/themes"; mv "$x/boot/grub" "$x/overlay/usr/share/grub/themes/karasuos"
	(cd "$x/overlay" && find . -type f -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum)
done | LC_ALL=C sort -u -k2 -k1,1 > release/known.sha256
echo "$(wc -l < release/known.sha256) files known"
