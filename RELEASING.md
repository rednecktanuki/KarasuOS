# Making a release

1. **Prepare.** Change `VERSION`, add the changes to `CHANGES.md`, and add a release at the top of
   `site/releases.json` with `"published": false`. Run `sudo tests/run.sh`.
2. **Build.** `sudo ./build.sh --release`. It stops if private data got in. Results are in `report/`.
   Public images are named `-Alpha-`. A build without `--release` is named `-Private-`, holds your own settings, and must never be published.
3. **Test.** Start the image in an empty virtual machine. Install it, start the installed system, and check
   that the live user is gone and the computer has its own `/etc/machine-id`. Write the result in
   `release/signoff/install-tested`.
4. **Sources.** `release/public.sh` collects and packs them. KarasuOS Lab's **Build the public version** does steps 2 and 4.
   Solve everything in `missing.txt`.
   Look at `report/licenses.txt` for anything new. Note both in `release/signoff/`.
5. **Sign.** Press **Sign public version** in KarasuOS Lab, or run `release/sign.sh FOLDER`. The first time, you make the key and its
   passphrase. The private key never leaves your computer. Before the next build, copy `release-signers` (the public half) to `release/`,
   so installed systems can check upgrades with it.
6. **Check.** `release/publish-check.sh KarasuOS-....iso --write` must end with "Ready to publish."
7. **Upload** to a new GitHub release: the image, `.sha256`, `upgrade.run`, both `.sig` files, `release-signers`, `packages.tsv`,
   `sbom.spdx.json` and the sources. Each file must be smaller than 2 GiB.
8. **Publish.** Fill in the date and addresses in `site/releases.json`, `upgrade_url`, `upgrade_sha256` and `signature_url`, set `"published": true`, run
   `python3 site/build.py`, commit and push. Tag the version and run `release/known.sh`, so the next upgrade knows these files. The website updates in a few minutes.
9. **Verify.** Download the image from the public address without signing in, compare its checksum, and start it.

**Undo a website change:** `git revert` the commit and push.
**Withdraw a release:** set `"published": false`, build the site and push first, then remove the file from the GitHub release.
Older releases stay in `releases.json`, and the Download page lists them.

## Adding things

- **Screenshots:** put PNGs in a folder and run `site/make_images.py ART SHOTS`, then use `{{shot NAME|what it shows}}` in a page.
- **Pages and news:** files in `site/pages/`, and a line in `NAV` or `FOOT` in `site/build.py`.
- **Karasu's website lines:** `site/assets/dialogue.json`. **In the system:** `overlay/usr/share/karasuos/dialogue/`.
- **Expressions:** `art/chibi.py` cuts sheets. Add them to a pack's `pack.json`.
- **Wallpapers:** `overlay/usr/share/backgrounds/karasuos/`. Names starting with `karasu-` are the default's screen shapes.
- **Design parts** are named at the top of `site/assets/style.css`.
