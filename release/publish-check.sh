#!/bin/bash
# The last gate before a release goes public:  release/publish-check.sh KarasuOS-....iso
# Checks the image, checksum, signature and build reports against site/releases.json.
# Nothing is uploaded. With --write it puts the measured size and checksum into releases.json.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); iso=${1:?give the .iso file}; write=${2:-}
[ -s "$iso" ] || { echo "no such file: $iso"; exit 1; }
name=$(basename "$iso"); dir=$(cd "$(dirname "$iso")" && pwd); bad=0
ok() { echo "ok    $1"; }; no() { echo "TODO  $1"; bad=1; }
sum=$(sha256sum "$iso" | cut -d' ' -f1); size=$(stat -c %s "$iso")
(cd "$dir" && sha256sum -c "$name.sha256" >/dev/null 2>&1) && ok "checksum file matches" || no "no matching $name.sha256"
signers=$here/release/release-signers
for f in "$name.sha256" "${name%-x86_64.iso}-upgrade.run"; do
	if [ ! -s "$dir/$f.sig" ] || [ ! -s "$signers" ]; then echo "note  $f is not signed. The website must say so (signature_url stays null)"
	elif ssh-keygen -Y verify -f "$signers" -I karasuos -n karasuos -s "$dir/$f.sig" < "$dir/$f" >/dev/null 2>&1; then ok "signature of $f is good"; else no "the signature of $f is wrong"; fi
done
[ -s "$dir/${name%-x86_64.iso}-upgrade.run" ] && ok "upgrade file exists" || no "no upgrade file for people who have an earlier version"
. "$here/branding.conf"
case $name in *-Private-*|*Prv-*) no "this is the private edition. It must never be published" ;; *-"${BRAND_CHANNEL^}"-x86_64.iso) ok "public edition" ;; *) no "the name does not say which edition this is" ;; esac
[ "$size" -lt 2147483648 ] && ok "small enough for a GitHub release" || no "2 GiB or more: too big for one file in a GitHub release"
grep -qs '^All checks passed' "$here/report/audit.txt" && ok "private data check passed" || no "report/audit.txt is missing or has failures"
[ -s "$here/report/sbom.spdx.json" ] && [ -s "$here/report/packages.tsv" ] && ok "package list and SBOM exist" || no "report/ has no package list"
[ -s "$here/report/release-build" ] && ok "built with --release" || no "not a public build: use ./build.sh --release"
if [ -s "$here/report/packages.tsv" ]; then
	hit=$(cut -f1 "$here/report/packages.tsv" | grep -xE 'firefox|ipw2[12]00-firmware' | tr '\n' ' ' || true)
	[ -z "$hit" ] && ok "nothing inside that may not be passed on" || no "must not be in a public image: $hit"
fi
for f in install-tested sources-ready licenses-settled; do
	[ -s "$here/release/signoff/$f" ] && ok "$f: $(head -n1 "$here/release/signoff/$f")" || no "$f (write who, when and how in release/signoff/$f)"
done
if [ "$write" = --write ]; then
	python3 - "$here/site/releases.json" "$name" "$size" "$sum" <<-'P'
		import json, sys
		path, name, size, digest = sys.argv[1:]
		data = json.load(open(path, encoding="utf-8"))
		for r in data["releases"]:
		    if r["file"] == name:
		        r["size_bytes"], r["sha256"] = int(size), digest
		        break
		else:
		    sys.exit(f"releases.json has no release with the file {name}")
		json.dump(data, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False); print("releases.json updated")
	P
fi
echo "size $size bytes, sha256 $sum"
[ $bad = 0 ] && echo "Ready to publish." || { echo "Not ready yet."; exit 1; }
