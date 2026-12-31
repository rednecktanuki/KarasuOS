Karasu AI for Windows

Runs an AI model on your own Windows PC, so Karasu on your KarasuOS computers can have real conversations.
Nothing is sent to a company. KarasuOS works fine without it.

You need: Windows 10 or 11, about 5 GB of free memory, and about 6 GB of disk space.

1. Extract this zip file.
2. Open "Install Karasu AI.cmd". Windows may warn that it doesn't know the file. You can read it first: it's plain text.
3. Open Karasu AI on your desktop. The first start downloads the model.
4. Tick "Let my laptops use it (home network only)" and approve the Windows prompt.
5. When it says "She's awake", go to your KarasuOS computer, open a terminal and type:  karasu setup
   Enter the address and the key from the window. The key doesn't show while you type.

The port is opened for your home network only, and only while Windows calls that network Private.
Never forward it to the internet, and keep the key to yourself.

To remove it: untick the box from step 4, delete the desktop shortcut, and delete the folder .karasu in your user folder.
"winget uninstall ggml.llamacpp" removes llama.cpp.

KarasuOS: https://rednecktanuki.github.io/KarasuOS/      License: MIT for the code, CC BY-NC-ND 4.0 for Karasu's pictures.
The AI model has its own license, from its makers.
