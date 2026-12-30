#!/bin/bash
# Lists every package inside a system:  inventory.sh ROOT OUTPUT-FOLDER
# Makes packages.tsv, licenses.txt and sbom.spdx.json (SPDX 2.3).
set -euo pipefail
root=${1:?} out=${2:?}; mkdir -p "$out"
printf 'package\tversion\tlicense\thomepage\tsource\n' > "$out/packages.tsv"
xbps-query -r "$root" -l | awk '{print $2}' | while read -r pv; do
	name=$(xbps-uhelper getpkgname "$pv")
	get() { xbps-query -r "$root" -p "$1" "$name" | tr '\t\n' '  ' | sed 's/ *$//'; }
	printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$(xbps-uhelper getpkgversion "$pv")" "$(get license)" "$(get homepage)" "$(get source-revisions)"
done >> "$out/packages.tsv"
awk -F'\t' 'NR>1{n[$3]++} END{for(l in n) printf "%4d  %s\n", n[l], l}' "$out/packages.tsv" | sort -rn > "$out/licenses.txt"
awk -F'\t' -v now="$(date -u +%Y-%m-%dT%H:%M:%SZ)" '
function q(s){gsub(/\\/,"\\\\",s);gsub(/"/,"\\\"",s);return "\"" s "\""}
BEGIN{printf "{\"spdxVersion\":\"SPDX-2.3\",\"dataLicense\":\"CC0-1.0\",\"SPDXID\":\"SPDXRef-DOCUMENT\",\"name\":\"KarasuOS\",\"documentNamespace\":\"https://rednecktanuki.github.io/KarasuOS/sbom/%s\",\"creationInfo\":{\"created\":%s,\"creators\":[\"Tool: karasuos-inventory\"]},\"packages\":[",now,q(now)}
NR>1{id=$1;gsub(/[^A-Za-z0-9.-]/,"-",id);
printf "%s\n{\"SPDXID\":\"SPDXRef-%s\",\"name\":%s,\"versionInfo\":%s,\"downloadLocation\":\"NOASSERTION\",\"homepage\":%s,\"licenseConcluded\":\"NOASSERTION\",\"licenseDeclared\":\"NOASSERTION\",\"licenseComments\":%s,\"copyrightText\":\"NOASSERTION\",\"filesAnalyzed\":false}",(NR>2?",":""),id,q($1),q($2),($4==""?"\"NOASSERTION\"":q($4)),q("Void package license field: " $3)}
END{print "]}"}' "$out/packages.tsv" > "$out/sbom.spdx.json"
echo "Inventory: $(($(wc -l < "$out/packages.tsv")-1)) packages, $(wc -l < "$out/licenses.txt") different license lines"
