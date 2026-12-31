#!/bin/bash
# Packs collected sources into files small enough for a GitHub release:  bundle.sh SOURCES-FOLDER RELEASE-FOLDER NAME
# Makes NAME-sources-1.tar and so on, each under 1.9 GB, and a checksum list.
set -euo pipefail
src=$(realpath "${1:?}"); out=${2:?}; name=${3:?}; mkdir -p "$out"; out=$(realpath "$out"); limit=${LIMIT:-1900000000}
[ ! -s "$src/missing.txt" ] || { echo "some sources are missing, see missing.txt"; exit 1; }
cat > "$src/README.txt" <<-R
	Source code for $name.
	recipes/  Void Linux's build recipes and patches, at the revision each package was built from
	files/    the original source files those recipes use, as published by each project
	KarasuOS's own source code: https://github.com/rednecktanuki/KarasuOS
	To rebuild a package, put files/ in void-packages/hostdir/sources and see README.md in recipes/.
R
rm -f "$out/$name"-sources-*; cd "$src"; n=1 used=0; parts=("$(mktemp)")
printf '%s\n' README.txt files.tsv recipes > "${parts[0]}"; used=$(du -sb recipes | cut -f1); used=$((used * 2))
while read -r bytes path; do
	if [ $((used + bytes + 2048)) -gt "$limit" ] && [ "$used" -gt 0 ]; then n=$((n+1)); used=0; parts+=("$(mktemp)"); fi
	echo "$path" >> "${parts[n-1]}"; used=$((used + bytes + 2048))
done < <(find files -type f -printf '%s %p\n' | sort -k2)
for i in "${!parts[@]}"; do tar cf "$out/$name-sources-$((i+1)).tar" --owner=0 --group=0 -T "${parts[i]}"; rm "${parts[i]}"; done
cd "$out"; for f in "$name"-sources-*.tar; do [ "$(stat -c %s "$f")" -lt 2147483648 ] || { echo "$f is too big"; exit 1; }; done
sha256sum "$name"-sources-*.tar > "$name-sources.sha256"; ls -lh "$name"-sources-*.tar | awk '{print $5, $9}'
