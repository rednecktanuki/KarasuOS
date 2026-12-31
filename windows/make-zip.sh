#!/bin/bash
# Makes the public download: site/files/KarasuAI-Windows.zip. The same input always gives the same file.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p ../site/files
python3 - <<'P'
import zipfile
names = ["README.txt", "Install Karasu AI.cmd", "Karasu-AI.ps1", "karasu.ico", "loading.png", "problem.png", "ready.png", "stopped.png"]
with zipfile.ZipFile("../site/files/KarasuAI-Windows.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for n in names + ["LICENSE"]:
        i = zipfile.ZipInfo("Karasu AI/" + (n if n != "LICENSE" else "LICENSE.txt"), (2026, 12, 31, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; i.external_attr = 0o644 << 16
        z.writestr(i, open(n if n != "LICENSE" else "../LICENSE", "rb").read())
P
(cd ../site/files && sha256sum KarasuAI-Windows.zip > KarasuAI-Windows.zip.sha256 && cat KarasuAI-Windows.zip.sha256)
