#!/bin/bash
# Collects the source code that goes with an image. Run on Linux, as an ordinary user:
#   release/sources.sh report/packages.tsv OUTPUT-FOLDER [--list]
# For every package it reads Void's build recipe at the exact revision Void used, downloads the same
# source files, and compares each with the checksum in the recipe. Files it already has are kept, so
# it can be run again. Anything it cannot get is listed in missing.txt, and must be solved before publishing.
#   --list   only write files.tsv (what would be downloaded), without downloading
set -uo pipefail
list=$(realpath "${1:?packages.tsv}"); out=${2:?output folder}; only=${3:-}; mkdir -p "$out"; out=$(realpath "$out")
vp=$out/void-packages; rm -rf "$out/recipes"; mkdir -p "$out/files" "$out/recipes"; : > "$out/missing.txt"; : > "$out/files.tsv"
if [ -d "$vp/.git" ]; then git -C "$vp" fetch -q origin; else git clone -q --filter=blob:none --no-checkout https://github.com/void-linux/void-packages "$vp" || exit 1; fi
git -C "$vp" archive origin/HEAD common COPYING README.md xbps-src | tar x -C "$out/recipes" || exit 1

# Prints "name-version|file|address|checksum" for each source file in a recipe
recipe() (
	set +eu; set -a; . "$out/recipes/common/environment/setup/misc.sh"; set +a
	XBPS_MACHINE=x86_64 XBPS_TARGET_MACHINE=x86_64 XBPS_LIBC=glibc XBPS_TARGET_LIBC=glibc XBPS_TARGET_WORDSIZE=64 XBPS_WORDSIZE=64
	XBPS_TARGET_ENDIAN=le XBPS_ENDIAN=le build_option_all=1 FILESDIR=$1/files PATCHESDIR=$1/patches
	vopt_if() { echo "$2"; }; vopt_with() { echo "--with-${2:-$1}"; }; vopt_enable() { echo "--enable-${2:-$1}"; }; vopt_bool() { echo "-D$2=true"; }; vopt_feature() { echo "-D$2=enabled"; }; vopt_conflict() { :; }
	msg_error() { :; }; msg_warn() { :; }; msg_normal() { :; }
	. "$1/template" >/dev/null 2>&1
	set -f; d=($distfiles); c=($checksum); n=0
	for u in "${d[@]}"; do
		f=${u#*>}; f=${f##*/}; printf '%s|%s|%s|%s\n' "$pkgname-$version" "$f" "${u%%>*}" "${c[n]:-}"; n=$((n+1))
	done
	[ "$pkgname" ] && echo "ok|||"
)
get() { if command -v curl >/dev/null; then curl -fsSL --retry 2 --connect-timeout 20 -o "$2" "$1"; else xbps-fetch -o "$2" "$1" >/dev/null 2>&1; fi; }
right() { # a checksum that starts with @ is of what is inside the archive
	case $2 in
		@*) case $1 in *.zip) unzip -p "$1";; *.gz|*.xz|*.bz2|*.tgz|*.txz|*.zst|*.crate|*.tar) tar xOf "$1";; *) cat "$1";; esac 2>/dev/null | sha256sum | grep -q "^${2#@} " ;;
		*) echo "$2  $1" | sha256sum -c --status 2>/dev/null ;;
	esac
}
total=$(tail -n +2 "$list" | cut -f5 | tr ' ' '\n' | grep -c .); done=0
while IFS=$'\t' read -r src pkg; do
	name=${src%%:*} rev=${src#*:}; done=$((done+1)); dir=$out/recipes/srcpkgs/$name
	[ ! -t 2 ] || printf '\r%4d  %-40.40s' "$done" "$name" >&2
	if [ -z "$rev" ] || ! git -C "$vp" archive "$rev" "srcpkgs/$name" 2>/dev/null | tar x -C "$out/recipes" 2>/dev/null || [ ! -s "$dir/template" ]; then echo "$pkg: no recipe ($src)" >> "$out/missing.txt"; continue; fi
	lines=$(recipe "$dir"); [[ $lines == *'ok|||' ]] || { echo "$pkg: could not read the recipe" >> "$out/missing.txt"; continue; }
	while IFS='|' read -r pv f url sum; do
		[ "$pv" != ok ] || continue
		printf '%s\t%s\t%s\t%s\n' "$pv" "$f" "$url" "$sum" >> "$out/files.tsv"
		[ "$only" != --list ] || continue
		to=$out/files/$pv/$f; mkdir -p "$out/files/$pv"
		[ -s "$to" ] && right "$to" "$sum" && continue
		for try in "https://sources.voidlinux.org/$pv/$f" "$url"; do
			rm -f "$to"; get "$try" "$to" && [ -s "$to" ] && right "$to" "$sum" && continue 2
		done
		rm -f "$to"; echo "$pkg: $url" >> "$out/missing.txt"
	done <<< "$lines"
done < <(tail -n +2 "$list" | awk -F'\t' '{ if ($5 == "") print ":\t" $1 " " $2; n = split($5, s, " "); for (i = 1; i <= n; i++) print s[i] "\t" $1 " " $2 }' | sort -u -k1,1)
[ ! -t 2 ] || printf '\r%50s\r' '' >&2
echo "$done build recipes, $(wc -l < "$out/files.tsv") source files, $(wc -l < "$out/missing.txt") still missing (missing.txt)"
[ ! -s "$out/missing.txt" ]
