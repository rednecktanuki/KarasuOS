#!/bin/bash
# After ./build.sh --release: puts everything that belongs on the release page into public/.
# KarasuOS Lab runs this. If a source file could not be fetched, public/missing.txt says which.
set -euo pipefail
cd "$(dirname "$0")/.."; . ./branding.conf; iso=$BRAND_NAME-$(<VERSION)-${BRAND_CHANNEL^}-x86_64.iso; name=${iso%-x86_64.iso}; store=${1:-../karasuos-sources}
[ -s "$iso" ] && [ -s report/release-build ] || { echo "not a public build: use ./build.sh --release"; exit 1; }
rm -rf public; mkdir public
up=$name-upgrade.run; [ -s "$up" ] || { echo "no upgrade file"; exit 1; }
ln "$iso" "public/$iso"; cp "$up" "$up.sha256" "$iso.sha256" report/packages.tsv report/licenses.txt report/audit.txt report/sbom.spdx.json report/release-build public/
echo "Collecting source code. The first time takes a while."
if release/sources.sh report/packages.tsv "$store"; then release/bundle.sh "$store" public "$name"
else cp "$store/missing.txt" public/; echo "Some source files are missing. The list is in missing.txt."; fi
