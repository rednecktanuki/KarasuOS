#!/bin/bash
# Signs a public release with your own key:  release/sign.sh FOLDER [KEY]
# KarasuOS Lab on Windows does the same with its "Sign public version" button. Make a key once with:
#   ssh-keygen -t ed25519 -f ~/.ssh/karasuos-release -C "KarasuOS release"
# The private key stays with you. release-signers holds the public half, and is meant to be shared.
set -euo pipefail
cd "${1:?give the folder with the public files}"; key=${2:-$HOME/.ssh/karasuos-release}; shopt -s nullglob
files=(KarasuOS-*.iso.sha256 KarasuOS-*-upgrade.run); [ ${#files[@]} -gt 0 ] || { echo "nothing to sign here"; exit 1; }
for f in "${files[@]}"; do case $f in *-Private-*) echo "$f is your personal edition. It is never published"; exit 1 ;; esac; done
for f in *.sha256; do sha256sum -c "$f"; done
echo "karasuos namespaces=\"karasuos\" $(cut -d' ' -f1,2 "$key.pub")" > release-signers
for f in "${files[@]}"; do
	rm -f -- "${f:?}.sig"; ssh-keygen -Y sign -n karasuos -f "$key" "$f"
	ssh-keygen -Y verify -f release-signers -I karasuos -n karasuos -s "$f.sig" < "$f"
done
echo "Made ${#files[@]} signatures. Publish the .sig files and release-signers."
