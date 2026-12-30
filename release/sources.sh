#!/bin/bash
# Collects the source code that goes with an image. Run on Void Linux, as an ordinary user:
#   release/sources.sh report/packages.tsv OUTPUT-FOLDER
# For every package it fetches the exact files Void built it from, with Void's build recipe.
# Anything it cannot get is listed in missing.txt, and must be solved before publishing.
set -uo pipefail
list=$(realpath "${1:?packages.tsv}"); out=${2:?output folder}; mkdir -p "$out"; out=$(realpath "$out")
[ -d "$out/void-packages/.git" ] || git clone --filter=blob:none https://github.com/void-linux/void-packages "$out/void-packages" || exit 1
cd "$out/void-packages" && : > "$out/missing.txt"
tail -n +2 "$list" | awk -F'\t' '$5!=""{print $5"\t"$1" "$2}' | sort -u -k1,1 | while IFS=$'\t' read -r src pkg; do
	name=${src%%:*} rev=$(echo "${src#*:}" | awk '{print $1}')
	git cat-file -e "$rev:srcpkgs/$name/template" 2>/dev/null && git checkout -q "$rev" -- "srcpkgs/$name" 2>/dev/null &&
		./xbps-src -H "$out/files" fetch "$name" >/dev/null 2>&1 || echo "$pkg ($name at $rev)" >> "$out/missing.txt"
done
echo "$(find "$out/files" -type f 2>/dev/null | wc -l) source files, $(wc -l < "$out/missing.txt") packages still missing (missing.txt)"
[ ! -s "$out/missing.txt" ]
