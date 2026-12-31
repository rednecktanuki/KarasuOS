# KarasuOS

Make computing personal again.

KarasuOS (カラスOS) is a light Linux desktop for older computers, built from
[Void Linux](https://voidlinux.org/) packages, with Karasu-chan, a companion who lives on the desktop
and helps without the internet. Website: https://rednecktanuki.github.io/KarasuOS/

**Status: alpha.** [Download 0.5.0](https://rednecktanuki.github.io/KarasuOS/download/), for spare computers and virtual machines. It is an independent project, not part of or endorsed by Void Linux.

## Build it

On 64-bit Void Linux (glibc), for example in a virtual machine, with 12 GB free:

    sudo ./build.sh --check      # confirm that every package exists
    sudo ./build.sh --release    # build the image

Building only creates files. It never installs over or partitions a disk. Installing from the finished
image erases the disk you choose.

## What is where

| Path | What it does |
| --- | --- |
| `branding.conf` | The project's names, used for the image, `/etc/os-release` and the installer |
| `packages/*.list`, `services.list` | Software in the image, and what starts on its own |
| `overlay/` | Files copied into the system as they are |
| `overlay/usr/bin/karasu*` | Karasu and the settings, sound, screenshot and update tools |
| `overlay/usr/share/karasuos/` | Her lines, pictures, help pages, lessons and commands |
| `boot/` | Boot menu, and our changes to Void's image builder and installer |
| `postsetup.sh` | Last changes during the build, then the package list and the private data check |
| `release/` | Release checks, signing and source code collection. Start with `RELEASING.md` |
| `site/` | The website's source. `site/build.py` writes it to `docs/` |
| `windows/` | Karasu AI for Windows (an installer for everyone) and helpers for testing in Hyper-V |
| `tests/run.sh` | Every test. Run with sudo |

`private/` and `build.local` are for your own settings. Git ignores them, and `--release` does too.

Firmware for AMD and Nvidia graphics and Broadcom Wi-Fi is left out to save space. To use KarasuOS on a
computer that needs it, remove the `-g` line from `build.sh`.

Code is MIT, art is not: see `LICENSES.md`. Security problems: see `SECURITY.md`.
