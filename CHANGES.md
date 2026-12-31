# RavenOS became KarasuOS in 0.4.0. Older entries keep the old name.

## 0.6.0
- Karasu can do things now. Ask in plain words: folders, finding and sorting files, programs and windows, volume, brightness, Wi-Fi, reminders, updates, installing programs, sums and units. All of this works without an AI
- Every result is checked. She says plainly when something failed, was stopped, or isn't possible on this computer
- KarasuOS Settings has an Abilities page with a switch for everything she may do. Running code, going online and seeing the window in front are off until you allow them
- Installing, removing, sorting and throwing away always ask first, with the exact package or number of files. Passwords go to the system's own window
- A Tasks window with progress and history, undo for file changes, and an emergency stop: Super+Escape, or karasu-desktop --stop
- With an AI: she writes small programs in C, C++, Python and Bash, and simple websites, builds them, and repairs what doesn't build
- Programs run in a closed box without a network or your files, with limits on time, memory, file size and number of processes
- Weather, headlines, Wikipedia and web pages, with sources, once allowed
- An online AI service can be used with your own key: karasu setup --online. It is never the default
- Karasu AI for Windows has an installer for everyone
- Not in yet: speech, reading the screen or pictures of it, clicking inside other programs, and an AI model on the laptop itself (4 GB is too little for a useful one)

## 0.5.1
- Karasu has a new personality: warm, playful and caring, a little mischievous, and open about being an AI helper
- 364 new lines. Small talk is about people now, not computers, and nothing is repeated until the rest has been said
- Six new expressions: confused, facepalm, mischievous, relieved, affectionate and focused. 18 in all
- Her face follows what she says, sentence by sentence, with or without an AI
- Her AI names its own feelings, and is told which openings it used lately, so it repeats itself less
- The installer says that login names must be lowercase, instead of only "invalid"
- Personal images are called KarasuOS-...-Private, and can't be mistaken for a public one

## 0.5.0
- First version for everyone
- Fixed: a system installed in Hyper-V stopped at the logo. An old display driver blocked the one the desktop needs
- Two editions, public and private. publish-check.sh refuses the private one
- /etc/os-release says which edition it is

## 0.4.1 (never published, included in 0.5.0)
- Installed to a real disk for the first time: an HP Stream 11, with 0.4.0
- The installer no longer lists an eMMC drive's small boot areas as disks
- Public images come without Firefox, because of Mozilla's rules for its name. "Web Browser" in the menu gets it from Void
- Left out: firmware for two Intel Wi-Fi cards from 2003 to 2005, which has an agreement of its own
- Karasu AI for Windows can be shared with your laptops, on the home network only
- release/sources.sh collects the source code of everything in an image, and release/bundle.sh packs it for GitHub

## 0.4.0
- New name: KarasuOS. New logo, two panes of glass, inside the same orb
- New default wallpaper without ravens or radio dishes, plus a sea and a midnight one
- The live user is karasuos, password karasuos. root is locked, and neither can sign in remotely
- /etc/os-release says KarasuOS, based on Void Linux
- The installer asks for your own account and won't go on without it, refuses the public password, and removes the live login, keys and IDs
- Fixed: an installed system tried to sign in the removed live user by itself
- Fixed: every copy of the image shared one machine ID
- Fixed: the text login showed Void's old user name and password
- Readable colors in the installer
- Each build lists its packages and licenses, and stops if private data got in
- The live clock shows UTC in public builds
- Karasu's default personality is a friend. Your own version can go in private/personality.txt

## 0.3.2 (never built, included in 0.4.0)
- When her AI fails on the main PC, Karasu says why
- Karasu AI for Windows: uses less memory, tests a real answer before saying she is awake, and switches to the processor if the graphics chip runs out

## 0.3.1
- Karasu's voice rewritten: casual, dry, more like a close friend
- Laptop readings only reach the AI when the question is about the laptop, so small talk stays small talk
- About twenty new lines of her own in the same voice
- She and the status panel go back to their places if the desktop moves them while it loads

## 0.3.0
- New boot menu, loading screen, shutdown screen, login screen and lock screen, in midnight blue glass
- A new RavenOS logo: a glass orb
- The live user is geek, password ravenos
- Karasu is 22% smaller, stands in the bottom left corner, and has twelve expressions with their own movements
- Clicks pass through the see-through parts of her, and she never takes the keyboard
- A small speech bubble for quick lines, and a separate conversation window
- She understands plain questions with no AI: 65 commands, spelling mistakes included, answered from real readings
- 348 lines in editable text files, five personality profiles, and moods that fade
- She can mention the battery, network, drives, updates, memory and disk, with limits so she doesn't nag
- She hides during full screen programs, and comes back if she crashes
- Status panel: compact, standard and advanced, movable and resizable
- RavenOS Settings for all of this, with save, load and restore defaults
- Disk partitions no longer clutter the desktop, and icons stay off the wallpaper's Karasu
- The wallpaper is cut to fit 4:3, 16:10 and 16:9 screens
- 14 new sounds with volume and separate switches

## 0.2.1
- Finds nmap, which Void keeps in its separate nonfree folder

## 0.2.0
- Karasu lives on the desktop: click her to talk, drag her to move her, right-click for mood, sounds and hiding
- She bounces and moves her mouth while she talks, giggles, gets annoyed, and dozes off when ignored
- Status panel on the desktop: clock, date, battery, processor, memory, disk and network speed
- See-through taskbar that hides until the mouse touches the bottom edge
- Desktop icons, and a purple box when you drag to select
- Purple cursor, and three original sounds
- Karasu greets each new terminal (stop her with: touch ~/.hush-karasu)
- Print Screen works
- Geany, gcc, gdb, make, git and pip
- Small security toolbox with eight lessons: karasu learn

# 0.1.2
- Karasu's AI replies appear word by word.
- She no longer shows her planning.
- Follow-up questions are answered sooner.

# 0.1.1
- The desktop starts in Hyper-V without editing the boot menu.
- The menu button shows the raven. Karasu has her own taskbar button.
- Karasu understands plain questions and typos, chats offline, checks the
  laptop, remembers facts you give her, and has three moods.
- Her AI instructions are rewritten: better troubleshooting, stronger voice.
- New help pages: sound, look, files, security.
- RavenOS boot background, computer name and welcome text.
- The live image shows Pacific time instead of UTC.
- Smaller image: unused graphics drivers and firmware left out.

# 0.1.0
- First image.
