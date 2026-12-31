# KarasuOS development log

## Checklist
Done and tested here (see Tests for what that means):
- [x] Boot menu, loading screen, shutdown and restart screen (UEFI; older BIOS PCs get a simpler menu)
- [x] Login screen and lock screen
- [x] Audio check
- [x] Desktop layout, icons, wallpaper cuts
- [x] Karasu: size, corner, twelve expressions, movement, click-through, full screen hiding, crash recovery
- [x] Speech bubble and conversation window
- [x] Offline commands, dialogue, moods, profiles, events
- [x] Status panel with three modes
- [x] KarasuOS Settings

Not started, planned for 0.4.0:
- [ ] Themes to switch between: Aero, Midnight, Classic, Lightweight. Accent colors, window glass
- [ ] Taskbar: window previews, recent programs, calendar pop-up
- [ ] Wallpapers that follow the time of day (needs morning, sunset and night pictures)
- [ ] Welcome tour, gadgets, achievements, screensavers
- [ ] Clipboard history, night light, battery saver, storage view, update center window, restore points

Partly done:
- Login sound yes. Logout and shutdown sounds no: the sound system stops at the same moment.
- "First compile" and "program installed" lines exist, but nothing reports those events yet. Any program can: karasu-desktop --event compiled
- Program crashes are not reported. Void has no crash collector to listen to.
- Emptying the trash plays its sound only when Karasu does it.
- Blinking and stretching need pictures that don't exist yet.

## Renaming
branding.conf feeds the image name, os-release, installer and login text. These still hold the id directly, because
programs look for fixed paths: /usr/share/karasuos, /etc/karasuos, the KarasuOS and KarasuOS-Cursor themes, the
Plymouth theme, the nftables table, and org.karasuos.* program ids. `git grep -il karasuos` finds them.

Kept from before, on purpose:
- CHANGES.md and one line on the website: history
- python/conf.py reads old ~/.config/ravenos settings once
- build.sh reuses /var/tmp/ravenos-build
- windows/lab: renames the old virtual machines, and still lists old ravenos-*.iso files
- void-installer keeps its name: it is a changed copy of Void's, and Void's handbook uses that name

## Tests
tests/run.sh: 41 checks of Karasu, plus rehearsals of the build, the setup step, the release checks, the installer's clean-up and the firewall.
Real Xfce 4.18 in a virtual display at 1024x768, 1280x720, 1366x768, 1600x900 and 1920x1080.
Boot: the real menu, loading screen, Void's own runit scripts, LightDM and shutdown, in an emulator with a
small Ubuntu-based system, because Void's servers can't be reached from the workspace. Checked: menu, start,
automatic login as karasuos, log out, log in with the password, shut down.
Not tested before a real build: Void's plymouth 22.02 (tested with 24.004), Hyper-V's display, Xfce 4.20,
sound on real speakers, real batteries and USB drives, the laptops, restart, installing to disk.

## Measurements (workspace, not the laptops)
Karasu and the status panel together: 0.4% of one processor when idle (0.2.x: about 0.1%, without breathing).
Private memory 27 MB at start, 31 MB after 80 clicks and still 31 MB after 160. 77 to 82 MB counting shared libraries.
Talking: not measured again since 0.2.0 (about 1.5% then).

## Audio finding
The Hyper-V window gives a virtual machine no sound card, so there is nothing for KarasuOS to play through.
Ask Karasu "why is there no sound" or open karasu-settings sounds: both check /proc/asound/cards and say so.
For real hardware: PipeWire, WirePlumber and the Intel sound firmware (sof-firmware) are installed and start with the desktop.

## Going back
Keep the last good karasuos-VERSION.tar.gz and .iso. To return, unpack that file and run ./build.sh, or boot its .iso.
A bad start screen: choose "Start and show startup messages", or press Esc while it loads.
No desktop: Ctrl+Alt+F2 gives a login prompt.
One setting gone wrong: karasu-settings, About, Restore defaults.

## Main files
boot/ menu theme and mklive.patch    overlay/usr/share/plymouth/ loading screen    overlay/etc/runit/ start and stop
overlay/usr/bin/karasu-desktop companion and panel    overlay/usr/share/karasuos/python/ her offline brain
overlay/usr/share/karasuos/{dialogue,packs,commands.json,sounds}    art/ scripts that draw and make everything

## Giving Karasu a new ability
Everything she can do is a function in `overlay/usr/share/karasuos/python/`:
| File | What it holds |
|---|---|
| `tools.py` | The rules, permissions, files, programs, controls, software, sums |
| `coding.py` | The closed box (bubblewrap) and projects |
| `web.py` | Weather, news, Wikipedia, reading pages |
| `tasks.py` | Running, stopping, history, undo, reminders |
| `wishes.py` | Understanding plain requests, and checking plans an AI makes |

1. Write a function with `@tool(group, title, ask=..., argument="what it is")`. Return a sentence only after checking the result. Raise `Trouble` when it failed and `Unavailable` when this computer can't.
2. Teach `wishes.one()` how people ask for it, and add an example to `tests/test_tools.py`.

Programs start from fixed argument lists through `job.run`. There is no shell, and the tests refuse one.
An AI can only pick tools from the list, its arguments are filtered, and its plans always ask first.

### What it costs
Measured on a test desktop (x86_64, 1366x768): about 66 MB of memory for her and the status panel, 85 MB after a conversation, and about 1% of one processor when idle.
Code in the box is limited to 10 seconds of processor time and 512 MB of memory unless you change it.
