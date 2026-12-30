#!/bin/bash
# Signs a release's checksum file with your own GPG key:  release/sign.sh KarasuOS-....iso
# The private key stays in your keyring. Make one first with:  gpg --quick-generate-key "The Karasu Project" ed25519 sign 2y
set -euo pipefail
iso=${1:?give the .iso file}; cd "$(dirname "$iso")"; f=$(basename "$iso").sha256
[ -s "$f" ] || { echo "make the checksum first: sha256sum $(basename "$iso") > $f"; exit 1; }
sha256sum -c "$f"
gpg --armor --detach-sign --output "$f.asc" "$f"
gpg --armor --export --output karasuos-signing-key.asc "The Karasu Project"
grep -q "BEGIN PGP PUBLIC KEY" karasuos-signing-key.asc && ! grep -q "PRIVATE" karasuos-signing-key.asc
echo "Made $f.asc. karasuos-signing-key.asc is the public key, safe to publish."
