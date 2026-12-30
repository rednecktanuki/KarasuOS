#!/bin/bash
# Runs every test:  sudo tests/run.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -W ignore -m unittest tests/test_karasu.py tests/test_brain.py
tests/test_postsetup.sh
tests/test_build.sh
tests/test_release.sh
tests/test_firewall.sh
