#!/bin/bash
# Runs every test:  sudo tests/run.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -W ignore -m unittest tests/test_karasu.py tests/test_brain.py
# The closed box is tested as an ordinary user, because root escapes some limits
if [ "$(id -u)" -eq 0 ]; then t=$(mktemp -d); cp -r tests overlay "$t/"; chmod -R a+rX "$t"; (cd "$t" && setpriv --reuid 65534 --regid 65534 --clear-groups python3 -W ignore -m unittest tests/test_tools.py); rm -rf "$t"
else python3 -W ignore -m unittest tests/test_tools.py; fi
tests/test_postsetup.sh
tests/test_build.sh
tests/test_release.sh
tests/test_upgrade.sh
tests/test_firewall.sh
