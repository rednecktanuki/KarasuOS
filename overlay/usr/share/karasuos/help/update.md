# Updating KarasuOS
  karasu-update

It shows what will change and asks first. Back up important files before a
large update, and restart if the kernel (linux) was updated.

A new KarasuOS, without reinstalling. Your files and settings stay:
  sudo bash KarasuOS-...-upgrade.run        from a file you downloaded
  karasu-update --file KarasuOS-...-upgrade.run    the same, and checks its signature
  sudo karasu-update --undo                 go back to the version before

Remove old kernels to free space:
  vkpurge list               show kernels that can go
  sudo vkpurge rm all        remove them (keeps the one in use)
